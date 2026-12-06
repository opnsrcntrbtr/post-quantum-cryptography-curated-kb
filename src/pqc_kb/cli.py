"""Typer CLI for `pqc-kb`."""

import json
from pathlib import Path
from typing import Annotated, cast, get_args

import typer
from pydantic import ValidationError

from pqc_kb.cbom import (
    CBOMAnalysisReport,
    ComplianceProfile,
    analyze_cbom_dict,
    analyze_cbom_file,
    generate_migration_roadmap,
)
from pqc_kb.index.build import build_index
from pqc_kb.index.hf_sync import sync_to_huggingface
from pqc_kb.loader import load_ralph_state, load_source_registry, validate_repo
from pqc_kb.locking import LockAcquisitionError
from pqc_kb.ralph.audit import run_audit
from pqc_kb.ralph.curate import run_curate
from pqc_kb.retrieval.engine import RetrievalEngine, sync_from_github_release
from pqc_kb.retrieval.qa import answer_grounded_question
from pqc_kb.scan import (
    FailOnLevel,
    cbom_report_to_sarif,
    scan_repo_to_cbom,
    scan_tls_to_cbom,
    should_fail_gate,
)
from pqc_kb.schemas import CredibilityTier, EntryDomain, OnDemandRunConfig, RunMode
from pqc_kb.verify.manifest import verify_kb_manifest, write_kb_manifest
from pqc_kb.watch.runner import run_watch

app = typer.Typer(
    name="pqc-kb",
    help="Post-Quantum Cryptography Curated Knowledge Base CLI.",
    no_args_is_help=True,
)
index_app = typer.Typer(
    name="index",
    help="Build and sync SQLite, Parquet, and Hugging Face Datasets indexes.",
    no_args_is_help=True,
)
app.add_typer(index_app, name="index")

cbom_app = typer.Typer(
    name="cbom",
    help="Analyze CycloneDX 1.6+ CBOMs for PQC readiness.",
    no_args_is_help=True,
)
app.add_typer(cbom_app, name="cbom")

manifest_app = typer.Typer(
    name="manifest",
    help="Build and verify cryptographic KB integrity manifest.",
    no_args_is_help=True,
)
app.add_typer(manifest_app, name="manifest")

scan_app = typer.Typer(
    name="scan",
    help="Scan repos or TLS endpoints into CycloneDX 1.6 CBOMs.",
    no_args_is_help=True,
)
app.add_typer(scan_app, name="scan")

_VALID_CBOM_PROFILES: tuple[str, ...] = get_args(ComplianceProfile)
_VALID_DOMAINS: tuple[str, ...] = get_args(EntryDomain)
_VALID_TIERS: tuple[str, ...] = get_args(CredibilityTier)
_VALID_FAIL_ON_LEVELS: tuple[str, ...] = get_args(FailOnLevel)


@app.command()
def validate(
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory to validate."),
    ] = Path("."),
) -> None:
    """Validate configs, source registry, KB entries, claims, and graph cross-references."""
    report = validate_repo(root)
    typer.echo(
        f"Validation {'PASSED' if report.ok else 'FAILED'}: "
        f"entries={report.entries_count}, claims={report.claims_count}, "
        f"edges={report.edges_count}, sources={report.sources_count}"
    )
    for warning in report.warnings:
        typer.echo(f"WARNING: {warning}")
    for error in report.errors:
        typer.echo(f"ERROR: {error}", err=True)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def info(
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory to inspect."),
    ] = Path("."),
) -> None:
    """Display knowledge base summary, source registry count, and Ralph loop state."""
    report = validate_repo(root)
    registry_path = root / "sources" / "registry.yaml"
    enabled_sources = 0
    if registry_path.exists():
        try:
            registry = load_source_registry(registry_path)
            enabled_sources = sum(1 for item in registry.sources if item.enabled)
        except Exception:
            enabled_sources = 0

    state_summary = "missing"
    state_path = root / "queue" / "ralph_state.json"
    if state_path.exists():
        try:
            state = load_ralph_state(state_path)
            state_summary = (
                f"schema={state.schema_version}, processed={state.processed_count}, "
                f"rejected={state.rejected_count}, lock={state.active_lock or 'none'}"
            )
        except Exception as exc:
            state_summary = f"invalid ({exc})"

    typer.echo("PQC-KB Repository Info")
    typer.echo(f"  root: {root.resolve()}")
    typer.echo(f"  status: {'valid' if report.ok else 'invalid'}")
    typer.echo(f"  entries: {report.entries_count}")
    typer.echo(f"  claims: {report.claims_count}")
    typer.echo(f"  graph_edges: {report.edges_count}")
    typer.echo(f"  sources: {report.sources_count} (enabled={enabled_sources})")
    typer.echo(f"  ralph_state: {state_summary}")


@app.command()
def run(
    mode: Annotated[
        str,
        typer.Argument(help="Execution mode: watch, curate, or audit."),
    ],
    source: Annotated[
        str | None,
        typer.Option("--source", help="Target a specific source ID from sources/registry.yaml."),
    ] = None,
    url: Annotated[
        str | None,
        typer.Option("--url", help="Target a direct URL for on-demand ingestion."),
    ] = None,
    domain: Annotated[
        str | None,
        typer.Option("--domain", help="Filter by PQC KB domain."),
    ] = None,
    entry: Annotated[
        str | None,
        typer.Option("--entry", help="Target a specific KB entry ID (e.g. for audit)."),
    ] = None,
    max_items: Annotated[
        int,
        typer.Option("--max-items", help="Maximum items to process (1-100)."),
    ] = 10,
    publish: Annotated[
        bool,
        typer.Option("--publish/--no-publish", help="Publish directly instead of branch/PR."),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run/--no-dry-run", help="Preview execution plan without mutations."),
    ] = False,
    synthesize: Annotated[
        bool,
        typer.Option(
            "--synthesize/--no-synthesize",
            help="Use LLM synthesis during curate runs (requires configured LLM env).",
        ),
    ] = False,
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
    json_out: Annotated[
        Path | None,
        typer.Option("--json-out", help="Optional path to write structured JSON run report."),
    ] = None,
) -> None:
    """Execute or preview an on-demand watch, curate, or audit run."""
    try:
        config = OnDemandRunConfig(
            mode=cast(RunMode, mode),
            source_id=source,
            url=url,
            domain=cast(EntryDomain | None, domain),
            entry_id=entry,
            max_items=max_items,
            publish=publish,
            dry_run=dry_run,
        )
    except ValidationError as exc:
        typer.echo(f"Invalid run configuration: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    target_parts: list[str] = []
    if config.source_id is not None:
        target_parts.append(f"source={config.source_id}")
    if config.url is not None:
        target_parts.append(f"url={config.url}")
    if config.domain is not None:
        target_parts.append(f"domain={config.domain}")
    if config.entry_id is not None:
        target_parts.append(f"entry={config.entry_id}")
    target_desc = ", ".join(target_parts) if target_parts else "full-sweep"

    typer.echo(f"On-demand plan: mode={config.mode} ({target_desc})")
    typer.echo(f"  max_items: {config.max_items}")
    typer.echo(f"  publish: {config.publish}")
    typer.echo(f"  dry_run: {config.dry_run}")

    if config.mode == "watch":
        try:
            report = run_watch(root, config)
        except LockAcquisitionError as exc:
            typer.echo(f"Lock error: {exc}", err=True)
            raise typer.Exit(code=3) from exc

        typer.echo(
            f"Watch complete: sources_polled={report.sources_polled}, "
            f"candidates_found={report.candidates_found}, "
            f"new_items={len(report.new_items)}, "
            f"urgent_items={len(report.urgent_items)}, "
            f"skipped_duplicates={report.skipped_duplicates}, "
            f"errors={len(report.errors)}"
        )
        for err in report.errors:
            typer.echo(f"WARNING: {err}", err=True)
        if json_out is not None:
            json_out.parent.mkdir(parents=True, exist_ok=True)
            json_out.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return

    if config.mode == "curate":
        try:
            llm_client = None
            if synthesize:
                from pqc_kb.llm.client import build_llm_client_from_env

                llm_client = build_llm_client_from_env()
            curate_report = run_curate(root, config, synthesize=synthesize, llm=llm_client)
        except LockAcquisitionError as exc:
            typer.echo(f"Lock error: {exc}", err=True)
            raise typer.Exit(code=3) from exc

        typer.echo(
            f"Curate complete: processed={curate_report.processed}, "
            f"qualified={len(curate_report.qualified)}, "
            f"rejected={len(curate_report.rejected)}, "
            f"skipped={curate_report.skipped}, "
            f"branch_mode={curate_report.branch_mode}, "
            f"errors={len(curate_report.errors)}"
        )
        for err in curate_report.errors:
            typer.echo(f"WARNING: {err}", err=True)
        if json_out is not None:
            json_out.parent.mkdir(parents=True, exist_ok=True)
            json_out.write_text(curate_report.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return

    try:
        audit_report = run_audit(root, config)
    except LockAcquisitionError as exc:
        typer.echo(f"Lock error: {exc}", err=True)
        raise typer.Exit(code=3) from exc

    typer.echo(
        f"Audit complete: entries_checked={audit_report.entries_checked}, "
        f"stale={len(audit_report.stale_entries)}, "
        f"contradictions={len(audit_report.contradictions)}, "
        f"divergences={len(audit_report.divergences)}, "
        f"unverified_claims={len(audit_report.unverified_claim_ids)}"
    )
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(audit_report.model_dump_json(indent=2) + "\n", encoding="utf-8")


@index_app.command("build")
def index_build(
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
    out: Annotated[
        Path,
        typer.Option("--out", help="Output directory for SQLite and Parquet artifacts."),
    ] = Path("dist/index"),
    no_embeddings: Annotated[
        bool,
        typer.Option("--no-embeddings", help="Skip vector embeddings (FTS5 + Parquet only)."),
    ] = False,
) -> None:
    """Build SQLite (FTS5 + sqlite-vec) and Parquet indexes from the curated KB."""
    report = build_index(root, out, enable_embeddings=not no_embeddings)
    typer.echo(
        f"Index built: sqlite={report.sqlite_path}, parquet={report.parquet_dir}, "
        f"entries={report.entries_indexed}, claims={report.claims_indexed}, "
        f"edges={report.edges_indexed}, vec_enabled={report.vec_enabled}, "
        f"dim={report.embedding_dim}"
    )


@index_app.command("sync-hf")
def index_sync_hf(
    parquet_dir: Annotated[
        Path,
        typer.Option("--parquet-dir", help="Directory containing Parquet export files."),
    ] = Path("dist/index/parquet"),
    kb_dir: Annotated[
        Path,
        typer.Option("--kb-dir", help="Path to curated kb/ directory."),
    ] = Path("kb"),
    repo: Annotated[
        str | None,
        typer.Option("--repo", help="Hugging Face dataset repo ID (or set HF_DATASET_REPO)."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run/--no-dry-run", help="Preview files without uploading."),
    ] = False,
) -> None:
    """Sync Parquet exports and KB artifacts to a Hugging Face Dataset repository."""
    try:
        result = sync_to_huggingface(parquet_dir, kb_dir, repo_id=repo, dry_run=dry_run)
    except ValueError as exc:
        typer.echo(f"Sync error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    typer.echo(
        f"HF sync {'preview' if result.dry_run else 'complete'}: "
        f"repo={result.repo_id}, files={len(result.files_uploaded)}, "
        f"commit_url={result.commit_url or 'none'}"
    )


@app.command()
def query(
    text: Annotated[
        str,
        typer.Argument(help="Search query text."),
    ],
    domain: Annotated[
        str | None,
        typer.Option("--domain", help="Filter results by PQC KB domain."),
    ] = None,
    min_tier: Annotated[
        str | None,
        typer.Option("--min-tier", help="Minimum credibility tier (T1, T2, T3, T4)."),
    ] = None,
    include_superseded: Annotated[
        bool,
        typer.Option(
            "--include-superseded/--no-include-superseded",
            help="Include superseded entries in search results.",
        ),
    ] = False,
    limit: Annotated[
        int,
        typer.Option("--limit", help="Maximum number of results to return."),
    ] = 10,
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Query the curated PQC knowledge base with grounded retrieval."""
    engine = RetrievalEngine(root)
    response = engine.search(
        text,
        domain=cast(EntryDomain | None, domain),
        min_tier=cast(CredibilityTier | None, min_tier),
        include_superseded=include_superseded,
        limit=limit,
    )
    typer.echo(f"Query: {response.query}")
    if response.abstain:
        typer.echo(f"Abstained: {response.abstain_reason or 'below threshold'}")
    for warning in response.supersession_warnings:
        typer.echo(f"WARNING: {warning}")
    if not response.results:
        typer.echo("No results found.")
        return
    for idx, hit in enumerate(response.results, start=1):
        verified_tag = "verified" if hit.quote_verified else "unverified"
        typer.echo(
            f"{idx}. [{hit.credibility_tier}] {hit.entry_id} ({hit.kind}, "
            f"score={hit.score:.3f}, {verified_tag}) - {hit.title}"
        )
        typer.echo(f"   {hit.snippet}")


@app.command()
def verify(
    claim_text: Annotated[
        str,
        typer.Argument(help="Claim text to verify against active KB claims."),
    ],
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Verify a PQC claim against grounded claims in the knowledge base."""
    engine = RetrievalEngine(root)
    result = engine.verify_claim(claim_text)
    typer.echo(f"Verdict: {result.verdict}")
    typer.echo(f"Summary: {result.summary}")
    if result.supporting_claims:
        typer.echo(f"Supporting claims ({len(result.supporting_claims)}):")
        for claim in result.supporting_claims:
            typer.echo(f"  - [{claim.claim_id}] {claim.claim_text}")
    if result.contradicting_claims:
        typer.echo(f"Contradicting claims ({len(result.contradicting_claims)}):")
        for claim in result.contradicting_claims:
            typer.echo(f"  - [{claim.claim_id}] {claim.claim_text}")
    if result.divergent_claims:
        typer.echo(f"Divergent claims ({len(result.divergent_claims)}):")
        for claim in result.divergent_claims:
            typer.echo(f"  - [{claim.claim_id}] {claim.claim_text}")


@app.command()
def lineage(
    entity: Annotated[
        str,
        typer.Argument(help="Entity or entry ID to trace in the lineage graph."),
    ],
    depth: Annotated[
        int,
        typer.Option("--depth", help="Maximum BFS traversal depth."),
    ] = 3,
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Trace lineage and dependency edges for an entity in `kb/graph.json`."""
    engine = RetrievalEngine(root)
    result = engine.trace_lineage(entity, max_depth=depth)
    typer.echo(f"Lineage for {result.entity} (depth={result.depth}):")
    typer.echo(f"  nodes ({len(result.nodes)}): {', '.join(result.nodes) or 'none'}")
    typer.echo(f"  edges ({len(result.edges)}):")
    for edge in result.edges:
        typer.echo(f"    - {edge.source} --[{edge.relation}]--> {edge.target}")


@app.command()
def sync(
    dest: Annotated[
        Path,
        typer.Option("--dest", help="Destination directory for the SQLite index."),
    ] = Path(".cache/index"),
    repo: Annotated[
        str,
        typer.Option("--repo", help="GitHub repository (owner/name) hosting release indexes."),
    ] = "opnsrcntrbtr/post-quantum-cryptography-curated-kb",
) -> None:
    """Sync the latest prebuilt SQLite index from GitHub Releases."""
    result = sync_from_github_release(dest, repo=repo)
    typer.echo(
        f"Sync {'downloaded' if result.downloaded else 'skipped'}: "
        f"repo={result.repo}, tag={result.tag}, dest={result.dest_path}, "
        f"message={result.message}"
    )


@cbom_app.command("analyze")
def cbom_analyze(
    path: Annotated[
        Path,
        typer.Argument(help="Path to CycloneDX 1.6+ CBOM JSON file."),
    ],
    profile: Annotated[
        str,
        typer.Option(
            "--profile",
            help=(
                "Compliance profile: nist_ir_8547, nsa_cnsa_2_0, eu_bsi_hybrid, in_rbi_readiness."
            ),
        ),
    ] = "nist_ir_8547",
    json_out: Annotated[
        Path | None,
        typer.Option("--json-out", help="Optional path to write structured JSON CBOM report."),
    ] = None,
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Analyze a CycloneDX 1.6+ CBOM JSON file for PQC readiness."""
    if profile not in _VALID_CBOM_PROFILES:
        typer.echo(
            f"Invalid profile '{profile}'. Expected one of: {', '.join(_VALID_CBOM_PROFILES)}",
            err=True,
        )
        raise typer.Exit(code=2)

    try:
        report = analyze_cbom_file(
            path,
            root=root,
            profile=cast(ComplianceProfile, profile),
        )
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        typer.echo(f"CBOM analysis error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    typer.echo(
        f"CBOM Readiness ({report.profile}): score={report.readiness_score}/100, "
        f"assets={report.total_crypto_assets}, quantum_safe={report.quantum_safe_count}, "
        f"vulnerable={report.vulnerable_count}"
    )
    for finding in report.findings:
        status_tag = "COMPLIANT" if finding.compliant else "NON-COMPLIANT"
        deadline_suffix = f" [deadline: {finding.deadline}]" if finding.deadline else ""
        typer.echo(
            f"  - [{status_tag}] {finding.asset_name} ({finding.algorithm}, "
            f"risk={finding.quantum_risk}){deadline_suffix} -> {finding.migration_target}"
        )

    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")


@manifest_app.command("build")
def manifest_build(
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Build and write `kb/manifest.json` with deterministic SHA-256 hashes."""
    manifest = write_kb_manifest(root)
    typer.echo(
        f"Manifest written: path={root / 'kb' / 'manifest.json'}, "
        f"files={manifest.file_count}, root_sha256={manifest.root_sha256}"
    )


@manifest_app.command("verify")
def manifest_verify(
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Verify repository KB, config, and source registry files against `kb/manifest.json`."""
    result = verify_kb_manifest(root)
    typer.echo(
        f"Manifest verification {'PASSED' if result.ok else 'FAILED'}: "
        f"expected={result.expected_root_sha256 or 'none'}, "
        f"actual={result.actual_root_sha256}"
    )
    if result.mismatched_files:
        typer.echo(f"MISMATCHED: {', '.join(result.mismatched_files)}", err=True)
    if result.missing_files:
        typer.echo(f"MISSING: {', '.join(result.missing_files)}", err=True)
    if result.extra_files:
        typer.echo(f"EXTRA: {', '.join(result.extra_files)}", err=True)
    if not result.ok:
        raise typer.Exit(code=1)


def _echo_scan_report(
    cbom_dict: dict[str, object],
    *,
    profile: str,
    cbom_out: Path | None,
    root: Path,
) -> CBOMAnalysisReport:
    """Analyze a scanned CBOM dictionary, print readiness summary, and optionally write JSON."""
    if profile not in _VALID_CBOM_PROFILES:
        typer.echo(
            f"Invalid profile '{profile}'. Expected one of: {', '.join(_VALID_CBOM_PROFILES)}",
            err=True,
        )
        raise typer.Exit(code=2)

    report = analyze_cbom_dict(
        cbom_dict,
        root=root,
        profile=cast(ComplianceProfile, profile),
    )
    typer.echo(
        f"CBOM Readiness ({report.profile}): score={report.readiness_score}/100, "
        f"assets={report.total_crypto_assets}, findings={len(report.findings)}, "
        f"quantum_safe={report.quantum_safe_count}, vulnerable={report.vulnerable_count}"
    )
    for finding in report.findings:
        status_tag = "COMPLIANT" if finding.compliant else "NON-COMPLIANT"
        deadline_suffix = f" [deadline: {finding.deadline}]" if finding.deadline else ""
        typer.echo(
            f"  - [{status_tag}] {finding.asset_name} ({finding.algorithm}, "
            f"risk={finding.quantum_risk}){deadline_suffix} -> {finding.migration_target}"
        )

    if cbom_out is not None:
        cbom_out.parent.mkdir(parents=True, exist_ok=True)
        cbom_out.write_text(json.dumps(cbom_dict, indent=2) + "\n", encoding="utf-8")

    return report


@scan_app.command("repo")
def scan_repo(
    path: Annotated[
        Path,
        typer.Argument(help="Repository directory path to scan."),
    ],
    profile: Annotated[
        str,
        typer.Option(
            "--profile",
            help=(
                "Compliance profile: nist_ir_8547, nsa_cnsa_2_0, eu_bsi_hybrid, in_rbi_readiness."
            ),
        ),
    ] = "nist_ir_8547",
    cbom_out: Annotated[
        Path | None,
        typer.Option("--cbom-out", help="Optional path to write CycloneDX 1.6 CBOM JSON."),
    ] = None,
    sarif_out: Annotated[
        Path | None,
        typer.Option("--sarif-out", help="Optional path to write SARIF 2.1.0 JSON."),
    ] = None,
    fail_on: Annotated[
        str,
        typer.Option(
            "--fail-on",
            help=(
                "Exit with code 1 if non-compliant findings meet threshold: "
                "none, critical, high, medium."
            ),
        ),
    ] = "none",
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Scan a repository directory into a CycloneDX 1.6 CBOM and analyze PQC readiness."""
    if profile not in _VALID_CBOM_PROFILES:
        typer.echo(
            f"Invalid profile '{profile}'. Expected one of: {', '.join(_VALID_CBOM_PROFILES)}",
            err=True,
        )
        raise typer.Exit(code=2)
    if fail_on not in _VALID_FAIL_ON_LEVELS:
        typer.echo(
            f"Invalid fail-on '{fail_on}'. Expected one of: {', '.join(_VALID_FAIL_ON_LEVELS)}",
            err=True,
        )
        raise typer.Exit(code=2)

    try:
        cbom_dict = scan_repo_to_cbom(path)
    except (FileNotFoundError, NotADirectoryError, ValueError, OSError) as exc:
        typer.echo(f"Scan repo error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    report = _echo_scan_report(cbom_dict, profile=profile, cbom_out=cbom_out, root=root)

    if sarif_out is not None:
        sarif_doc = cbom_report_to_sarif(report, cbom_dict)
        sarif_out.parent.mkdir(parents=True, exist_ok=True)
        sarif_out.write_text(json.dumps(sarif_doc, indent=2) + "\n", encoding="utf-8")

    if should_fail_gate(report, cast(FailOnLevel, fail_on)):
        typer.echo(
            f"CI gate failed: non-compliant findings meet or exceed fail-on={fail_on}.",
            err=True,
        )
        raise typer.Exit(code=1)


@scan_app.command("tls")
def scan_tls(
    host: Annotated[
        str,
        typer.Argument(help="TLS hostname to probe."),
    ],
    port: Annotated[
        int,
        typer.Option("--port", help="TLS port to connect to."),
    ] = 443,
    profile: Annotated[
        str,
        typer.Option(
            "--profile",
            help=(
                "Compliance profile: nist_ir_8547, nsa_cnsa_2_0, eu_bsi_hybrid, in_rbi_readiness."
            ),
        ),
    ] = "nist_ir_8547",
    cbom_out: Annotated[
        Path | None,
        typer.Option("--cbom-out", help="Optional path to write CycloneDX 1.6 CBOM JSON."),
    ] = None,
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Probe a TLS endpoint into a CycloneDX 1.6 CBOM and analyze PQC readiness."""
    if profile not in _VALID_CBOM_PROFILES:
        typer.echo(
            f"Invalid profile '{profile}'. Expected one of: {', '.join(_VALID_CBOM_PROFILES)}",
            err=True,
        )
        raise typer.Exit(code=2)

    try:
        cbom_dict = scan_tls_to_cbom(host, port)
    except (OSError, ValueError) as exc:
        typer.echo(f"Scan TLS error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    _echo_scan_report(cbom_dict, profile=profile, cbom_out=cbom_out, root=root)


@app.command()
def ask(
    question: Annotated[
        str,
        typer.Argument(help="Natural-language PQC question to answer from grounded KB claims."),
    ],
    domain: Annotated[
        str | None,
        typer.Option("--domain", help="Optional domain filter."),
    ] = None,
    min_tier: Annotated[
        str | None,
        typer.Option("--min-tier", help="Optional minimum credibility tier (T1, T4, T3, T2)."),
    ] = None,
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Answer a PQC question grounded in verified KB claims with inline citations."""
    if domain is not None and domain not in _VALID_DOMAINS:
        typer.echo(
            f"Invalid domain '{domain}'. Expected one of: {', '.join(_VALID_DOMAINS)}",
            err=True,
        )
        raise typer.Exit(code=2)
    if min_tier is not None and min_tier not in _VALID_TIERS:
        typer.echo(
            f"Invalid min_tier '{min_tier}'. Expected one of: {', '.join(_VALID_TIERS)}",
            err=True,
        )
        raise typer.Exit(code=2)

    result = answer_grounded_question(
        question,
        root=root,
        domain=cast(EntryDomain | None, domain),
        min_tier=cast(CredibilityTier | None, min_tier),
    )
    if result.abstain:
        typer.echo(f"Abstained: {result.abstain_reason or 'No matching grounded claims found.'}")
        return

    typer.echo(result.answer)
    if result.divergences_noted:
        typer.echo(f"Divergences ({len(result.divergences_noted)}):")
        for msg in result.divergences_noted:
            typer.echo(f"  - {msg}")
    if result.citations:
        typer.echo(f"Citations ({len(result.citations)}):")
        for claim in result.citations:
            typer.echo(f"  - [{claim.claim_id}] ({claim.credibility_tier}) {claim.claim_text}")


@app.command()
def roadmap(
    path: Annotated[
        Path,
        typer.Argument(help="CycloneDX 1.6+ CBOM JSON file OR repository directory to scan."),
    ],
    profile: Annotated[
        str,
        typer.Option(
            "--profile",
            help=(
                "Compliance profile: nist_ir_8547, nsa_cnsa_2_0, eu_bsi_hybrid, in_rbi_readiness."
            ),
        ),
    ] = "nist_ir_8547",
    md_out: Annotated[
        Path | None,
        typer.Option("--md-out", help="Optional path to write the Markdown migration roadmap."),
    ] = None,
    root: Annotated[
        Path,
        typer.Option("--root", help="Repository root directory."),
    ] = Path("."),
) -> None:
    """Generate a phased 2026-2035 PQC migration roadmap from a CBOM JSON file or repository."""
    if profile not in _VALID_CBOM_PROFILES:
        typer.echo(
            f"Invalid profile '{profile}'. Expected one of: {', '.join(_VALID_CBOM_PROFILES)}",
            err=True,
        )
        raise typer.Exit(code=2)

    parsed_profile = cast(ComplianceProfile, profile)
    try:
        if path.is_dir():
            cbom_dict = scan_repo_to_cbom(path)
            report = analyze_cbom_dict(cbom_dict, root=root, profile=parsed_profile)
        elif path.is_file():
            report = analyze_cbom_file(path, root=root, profile=parsed_profile)
        else:
            typer.echo(f"Path not found: {path}", err=True)
            raise typer.Exit(code=2)
    except (FileNotFoundError, NotADirectoryError, ValueError, OSError) as exc:
        typer.echo(f"Roadmap error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    migration_roadmap = generate_migration_roadmap(report)
    typer.echo(migration_roadmap.markdown)
    if md_out is not None:
        md_out.parent.mkdir(parents=True, exist_ok=True)
        content = migration_roadmap.markdown
        if not content.endswith("\n"):
            content += "\n"
        md_out.write_text(content, encoding="utf-8")
