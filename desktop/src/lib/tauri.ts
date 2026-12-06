import { invoke } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import {
  ALLOWLISTED_CONFIG_PATHS,
  type AllowlistedConfigPath,
  type CommandOutput,
  type KeychainEntryStatus,
  type LaunchdCadence,
  type PqcLogEvent,
  type RepoStatus,
  type RunArgsInput,
  type WorkflowName,
} from "./types";

export function isTauriRuntime(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

export function isAllowlistedConfigPath(
  relPath: string,
): relPath is AllowlistedConfigPath {
  return (ALLOWLISTED_CONFIG_PATHS as readonly string[]).includes(relPath);
}

export function buildPqcCommandArgs(input: RunArgsInput): string[] {
  switch (input.action) {
    case "validate":
      return ["validate"];
    case "info":
      return ["info"];
    case "cbom-analyze": {
      const args = ["cbom", "analyze"];
      const cbomPath = input.cbomPath?.trim();
      if (cbomPath) {
        args.push(cbomPath);
      }
      if (input.profile) {
        args.push("--profile", input.profile);
      }
      return args;
    }
    case "manifest-verify":
      return ["manifest", "verify"];
    case "index-build": {
      const args = ["index", "build"];
      if (input.noEmbeddings) {
        args.push("--no-embeddings");
      }
      return args;
    }
    case "sync": {
      const args = ["sync"];
      const dest = input.dest?.trim();
      const repo = input.repo?.trim();
      if (dest) {
        args.push("--dest", dest);
      }
      if (repo) {
        args.push("--repo", repo);
      }
      return args;
    }
    case "watch":
    case "curate":
    case "audit": {
      const args = ["run", input.action];
      const sourceId = input.sourceId?.trim();
      const url = input.url?.trim();
      const domain = input.domain?.trim();
      const entryId = input.entryId?.trim();

      if (sourceId) {
        args.push("--source", sourceId);
      }
      if (url) {
        args.push("--url", url);
      }
      if (domain) {
        args.push("--domain", domain);
      }
      if (entryId) {
        args.push("--entry", entryId);
      }
      if (
        typeof input.maxItems === "number" &&
        Number.isFinite(input.maxItems) &&
        input.maxItems > 0
      ) {
        args.push("--max-items", String(Math.floor(input.maxItems)));
      }
      if (input.dryRun) {
        args.push("--dry-run");
      }
      if (input.action === "curate") {
        if (input.synthesize) {
          args.push("--synthesize");
        }
        if (input.publish) {
          args.push("--publish");
        }
      }
      return args;
    }
  }
}

const mockConfigStore: Record<AllowlistedConfigPath, string> = {
  "config/credibility.yaml": `as_of: "2026-12-01"
source: "PQC-KB Governance Policy"
min_publish_score: 70
tiers:
  T1: 90
  T2: 75
  T3: 55
  T4: 35
`,
  "config/retrieval.yaml": `as_of: "2026-12-01"
source: "PQC-KB Retrieval Config"
rrf_k: 60
abstain_threshold: 0.25
tier_weights:
  T1: 1.4
  T2: 1.15
  T3: 0.9
  T4: 0.65
`,
  "config/cbom_rules.yaml": `as_of: "2026-12-01"
source: "PQC-KB CBOM Compliance Rules"
profiles:
  nist_ir_8547:
    disallow_classical_asymmetric_after: 2035
  nsa_cnsa_2_0:
    required_kem: ML-KEM-1024
    required_sig: ML-DSA-87
  eu_bsi_hybrid:
    require_hybrid_transition: true
  in_rbi_readiness:
    require_crypto_agility_inventory: true
`,
  "sources/registry.yaml": `as_of: "2026-12-01"
source: "Authoritative PQC Source Registry"
sources:
  - id: nist-csrc-pqc
    tier: T1
    url: https://csrc.nist.gov/projects/post-quantum-cryptography
  - id: nsa-cnsa-2-0
    tier: T1
    url: https://media.defense.gov/2022/Sep/07/2003071834/-1/-1/0/CSA_CNSA_2.0_ALGORITHMS_.PDF
`,
};

const KEYCHAIN_KEYS = [
  "R2_ACCOUNT_ID",
  "R2_ACCESS_KEY_ID",
  "R2_SECRET_ACCESS_KEY",
  "HF_TOKEN",
  "GEMINI_API_KEY",
  "GROQ_API_KEY",
] as const;

export async function getRepoStatus(repoRoot: string): Promise<RepoStatus> {
  if (isTauriRuntime()) {
    return invoke<RepoStatus>("get_repo_status", { repoRoot });
  }
  return {
    repo_root: repoRoot,
    schema_version: "1.0",
    last_run_at: null,
    last_mode: null,
    processed_count: 0,
    rejected_count: 0,
    active_lock: null,
    lock_present: false,
    lock_metadata: null,
  };
}

export async function runPqcCommand(
  repoRoot: string,
  args: string[],
): Promise<CommandOutput> {
  if (isTauriRuntime()) {
    return invoke<CommandOutput>("run_pqc_command", { repoRoot, args });
  }
  const command = `uv run pqc-kb ${args.join(" ")}`;
  let detail = "Validation/execution completed cleanly.";
  if (args[0] === "cbom" && args[1] === "analyze") {
    detail = "CBOM analysis completed cleanly (0 critical findings).";
  } else if (args[0] === "manifest" && args[1] === "verify") {
    detail = "Manifest verification passed cleanly.";
  } else if (args[0] === "scan") {
    detail = "CBOM scan completed cleanly (score=100/100, findings=0).";
  } else if (args[0] === "ask") {
    detail = "Grounded Q&A completed cleanly.";
  }
  return {
    exit_code: 0,
    stdout: `[mock] ${command} (repo=${repoRoot})\n${detail}`,
    stderr: "",
    command,
  };
}

export async function readConfigFile(
  repoRoot: string,
  relPath: string,
): Promise<string> {
  if (!isAllowlistedConfigPath(relPath)) {
    throw new Error(`Path not allowlisted: ${relPath}`);
  }
  if (isTauriRuntime()) {
    return invoke<string>("read_config_file", { repoRoot, relPath });
  }
  return mockConfigStore[relPath];
}

export async function writeConfigFile(
  repoRoot: string,
  relPath: string,
  content: string,
): Promise<void> {
  if (!isAllowlistedConfigPath(relPath)) {
    throw new Error(`Path not allowlisted: ${relPath}`);
  }
  if (isTauriRuntime()) {
    await invoke<void>("write_config_file", { repoRoot, relPath, content });
    return;
  }
  mockConfigStore[relPath] = content;
}

export async function triggerGhWorkflow(
  repoRoot: string,
  workflow: WorkflowName,
  inputs: Record<string, string>,
): Promise<CommandOutput> {
  if (isTauriRuntime()) {
    return invoke<CommandOutput>("trigger_gh_workflow", {
      repoRoot,
      workflow,
      inputs,
    });
  }
  const inputFlags = Object.entries(inputs)
    .filter(([, value]) => value.trim().length > 0)
    .map(([key, value]) => `-f ${key}=${value}`)
    .join(" ");
  const command = `gh workflow run ${workflow} ${inputFlags}`.trim();
  return {
    exit_code: 0,
    stdout: `[mock] ${command}`,
    stderr: "",
    command,
  };
}

export async function generateLaunchdPlist(
  repoRoot: string,
  cadence: LaunchdCadence,
): Promise<string> {
  if (isTauriRuntime()) {
    return invoke<string>("generate_launchd_plist", { repoRoot, cadence });
  }
  const calendarBlock =
    cadence === "weekly"
      ? `  <key>StartCalendarInterval</key>
  <dict>
    <key>Weekday</key>
    <integer>0</integer>
    <key>Hour</key>
    <integer>3</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>`
      : `  <key>StartCalendarInterval</key>
  <dict>
    <key>Day</key>
    <integer>1</integer>
    <key>Weekday</key>
    <integer>0</integer>
    <key>Hour</key>
    <integer>4</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>`;

  return `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>dev.pqckb.ralph.${cadence}</string>
  <key>ProgramArguments</key>
  <array>
    <string>uv</string>
    <string>run</string>
    <string>pqc-kb</string>
    <string>run</string>
    <string>curate</string>
    <string>--synthesize</string>
  </array>
  <key>WorkingDirectory</key>
  <string>${repoRoot}</string>
${calendarBlock}
</dict>
</plist>`;
}

export async function keychainStatus(): Promise<KeychainEntryStatus[]> {
  if (isTauriRuntime()) {
    return invoke<KeychainEntryStatus[]>("keychain_status");
  }
  return KEYCHAIN_KEYS.map((key) => ({
    key,
    present: key === "R2_ACCOUNT_ID" || key === "GEMINI_API_KEY",
  }));
}

export async function listenPqcLogs(
  onLine: (line: string) => void,
): Promise<UnlistenFn> {
  if (!isTauriRuntime()) {
    return () => {};
  }
  return listen<PqcLogEvent>("pqc-log", (event) => {
    const { stream, line } = event.payload;
    onLine(stream === "stderr" ? `[stderr] ${line}` : line);
  });
}
