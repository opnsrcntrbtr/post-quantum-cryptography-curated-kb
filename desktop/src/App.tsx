import { useEffect, useMemo, useState } from "react";
import {
  buildPqcCommandArgs,
  generateLaunchdPlist,
  getRepoStatus,
  isTauriRuntime,
  keychainStatus,
  listenPqcLogs,
  readConfigFile,
  runPqcCommand,
  triggerGhWorkflow,
  writeConfigFile,
} from "./lib/tauri";
import {
  ALLOWLISTED_CONFIG_PATHS,
  COMPLIANCE_PROFILES,
  type AllowlistedConfigPath,
  type ComplianceProfile,
  type KeychainEntryStatus,
  type LaunchdCadence,
  type PqcAction,
  type RepoStatus,
  type WorkflowName,
} from "./lib/types";

type TabId = "control" | "ralph" | "config" | "keychain";

const TABS: ReadonlyArray<{ id: TabId; label: string }> = [
  { id: "control", label: "Control Center" },
  { id: "ralph", label: "Ralph & Schedule" },
  { id: "config", label: "Config & Registry" },
  { id: "keychain", label: "Keychain Secrets" },
];

const DOMAINS = [
  "",
  "standards",
  "algorithms",
  "implementations",
  "vulnerabilities",
  "compliance",
  "migration",
] as const;

export function App() {
  const [activeTab, setActiveTab] = useState<TabId>("control");
  const [repoRoot, setRepoRoot] = useState<string>(".");

  // Control Center state
  const [action, setAction] = useState<PqcAction>("watch");
  const [sourceId, setSourceId] = useState<string>("");
  const [url, setUrl] = useState<string>("");
  const [domain, setDomain] = useState<string>("");
  const [entryId, setEntryId] = useState<string>("");
  const [maxItems, setMaxItems] = useState<number>(10);
  const [dryRun, setDryRun] = useState<boolean>(true);
  const [synthesize, setSynthesize] = useState<boolean>(false);
  const [publish, setPublish] = useState<boolean>(false);
  const [publishConfirmed, setPublishConfirmed] = useState<boolean>(false);
  const [noEmbeddings, setNoEmbeddings] = useState<boolean>(false);
  const [syncDest, setSyncDest] = useState<string>(".cache/index");
  const [syncRepo, setSyncRepo] = useState<string>(
    "opnsrcntrbtr/post-quantum-cryptography-curated-kb",
  );
  const [cbomPath, setCbomPath] = useState<string>("cbom.json");
  const [cbomProfile, setCbomProfile] =
    useState<ComplianceProfile>("nist_ir_8547");
  const [running, setRunning] = useState<boolean>(false);
  const [logs, setLogs] = useState<string[]>([]);

  // Ralph & Schedule state
  const [repoStatus, setRepoStatus] = useState<RepoStatus | null>(null);
  const [cadence, setCadence] = useState<LaunchdCadence>("weekly");
  const [plistPreview, setPlistPreview] = useState<string>("");

  // Config & Registry state
  const [selectedConfig, setSelectedConfig] = useState<AllowlistedConfigPath>(
    "config/credibility.yaml",
  );
  const [configContent, setConfigContent] = useState<string>("");
  const [configStatus, setConfigStatus] = useState<string>("");
  const [configError, setConfigError] = useState<string>("");

  // Keychain state
  const [keychainEntries, setKeychainEntries] = useState<KeychainEntryStatus[]>(
    [],
  );

  const commandArgs = useMemo(
    () =>
      buildPqcCommandArgs({
        action,
        sourceId,
        url,
        domain,
        entryId,
        maxItems,
        dryRun,
        synthesize,
        publish: publish && publishConfirmed,
        noEmbeddings,
        dest: syncDest,
        repo: syncRepo,
      }),
    [
      action,
      sourceId,
      url,
      domain,
      entryId,
      maxItems,
      dryRun,
      synthesize,
      publish,
      publishConfirmed,
      noEmbeddings,
      syncDest,
      syncRepo,
    ],
  );

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    void listenPqcLogs((line) => {
      setLogs((prev) => [...prev, line]);
    }).then((fn) => {
      unlisten = fn;
    });
    return () => {
      if (unlisten) {
        unlisten();
      }
    };
  }, []);

  async function refreshRepoStatus() {
    try {
      const status = await getRepoStatus(repoRoot);
      setRepoStatus(status);
    } catch (err) {
      appendLog(
        `[error] get_repo_status: ${err instanceof Error ? err.message : String(err)}`,
      );
    }
  }

  async function loadSelectedConfig(path: AllowlistedConfigPath) {
    setConfigError("");
    setConfigStatus("");
    try {
      const content = await readConfigFile(repoRoot, path);
      setConfigContent(content);
      setConfigStatus(`Loaded ${path}`);
    } catch (err) {
      setConfigError(err instanceof Error ? err.message : String(err));
    }
  }

  async function refreshKeychain() {
    try {
      const entries = await keychainStatus();
      setKeychainEntries(entries);
    } catch (err) {
      appendLog(
        `[error] keychain_status: ${err instanceof Error ? err.message : String(err)}`,
      );
    }
  }

  useEffect(() => {
    void refreshRepoStatus();
    void loadSelectedConfig(selectedConfig);
    void refreshKeychain();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function appendLog(line: string) {
    setLogs((prev) => [...prev, line]);
  }

  async function executePqcArgs(args: string[]) {
    setRunning(true);
    appendLog(`$ uv run pqc-kb ${args.join(" ")}`);
    try {
      const result = await runPqcCommand(repoRoot, args);
      if (result.stdout.trim()) {
        appendLog(result.stdout.trim());
      }
      if (result.stderr.trim()) {
        appendLog(`[stderr] ${result.stderr.trim()}`);
      }
      appendLog(`[exit ${result.exit_code}]`);
    } catch (err) {
      appendLog(
        `[error] ${err instanceof Error ? err.message : String(err)}`,
      );
    } finally {
      setRunning(false);
    }
  }

  async function handleRunCommand() {
    if (action === "curate" && publish && !publishConfirmed) {
      appendLog(
        "[blocked] Direct --publish requires checking the publish confirmation toggle.",
      );
      return;
    }
    await executePqcArgs(commandArgs);
  }

  async function handleAnalyzeCbom() {
    const trimmed = cbomPath.trim();
    if (!trimmed) {
      appendLog("[blocked] CBOM JSON path is required.");
      return;
    }
    const args = buildPqcCommandArgs({
      action: "cbom-analyze",
      cbomPath: trimmed,
      profile: cbomProfile,
    });
    await executePqcArgs(args);
  }

  async function handleVerifyManifest() {
    const args = buildPqcCommandArgs({ action: "manifest-verify" });
    await executePqcArgs(args);
  }

  async function handleScanRepo() {
    await executePqcArgs(["scan", "repo", "."]);
  }

  async function handleGenerateRoadmap() {
    await executePqcArgs(["roadmap", "."]);
  }

  async function handleTriggerWorkflow(workflow: WorkflowName) {
    setRunning(true);
    const inputs: Record<string, string> =
      workflow === "daily-watch.yml"
        ? {
            source_id: sourceId.trim(),
            url: url.trim(),
            domain: domain.trim(),
            max_items: String(maxItems),
          }
        : {};
    appendLog(`$ gh workflow run ${workflow}`);
    try {
      const result = await triggerGhWorkflow(repoRoot, workflow, inputs);
      if (result.stdout.trim()) {
        appendLog(result.stdout.trim());
      }
      if (result.stderr.trim()) {
        appendLog(`[stderr] ${result.stderr.trim()}`);
      }
      appendLog(`[exit ${result.exit_code}]`);
    } catch (err) {
      appendLog(
        `[error] ${err instanceof Error ? err.message : String(err)}`,
      );
    } finally {
      setRunning(false);
    }
  }

  async function handleGeneratePlist() {
    try {
      const xml = await generateLaunchdPlist(repoRoot, cadence);
      setPlistPreview(xml);
    } catch (err) {
      setPlistPreview(
        `Error generating plist: ${err instanceof Error ? err.message : String(err)}`,
      );
    }
  }

  async function handleSaveConfig() {
    setConfigError("");
    setConfigStatus("");
    try {
      await writeConfigFile(repoRoot, selectedConfig, configContent);
      setConfigStatus(`Saved ${selectedConfig}`);
    } catch (err) {
      setConfigError(err instanceof Error ? err.message : String(err));
    }
  }

  const isRunMode =
    action === "watch" || action === "curate" || action === "audit";

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1>PQC-KB Control Center</h1>
          <p className="subtitle">
            Runtime:{" "}
            {isTauriRuntime() ? "Tauri Desktop IPC" : "Browser Preview / Mock"}
          </p>
        </div>
        <div className="repo-root-control">
          <label htmlFor="repo-root-input">Repo Root</label>
          <input
            id="repo-root-input"
            type="text"
            value={repoRoot}
            onChange={(e) => setRepoRoot(e.target.value)}
          />
        </div>
      </header>

      <nav className="tab-bar" role="tablist" aria-label="Control Center Tabs">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            className="tab-btn"
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {activeTab === "control" && (
        <section role="tabpanel" aria-label="Control Center">
          <div className="panel">
            <h2>On-Demand CLI &amp; Pipeline Triggers</h2>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="action-select">Command</label>
                <select
                  id="action-select"
                  value={action}
                  onChange={(e) => setAction(e.target.value as PqcAction)}
                >
                  <option value="watch">watch</option>
                  <option value="curate">curate</option>
                  <option value="audit">audit</option>
                  <option value="index-build">index build</option>
                  <option value="sync">sync</option>
                  <option value="validate">validate</option>
                  <option value="info">info</option>
                </select>
              </div>

              {isRunMode && (
                <>
                  <div className="field">
                    <label htmlFor="source-input">Source ID (--source)</label>
                    <input
                      id="source-input"
                      type="text"
                      placeholder="e.g. nist-csrc-pqc"
                      value={sourceId}
                      onChange={(e) => setSourceId(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="url-input">Direct URL (--url)</label>
                    <input
                      id="url-input"
                      type="text"
                      placeholder="https://..."
                      value={url}
                      onChange={(e) => setUrl(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="domain-select">Domain (--domain)</label>
                    <select
                      id="domain-select"
                      value={domain}
                      onChange={(e) => setDomain(e.target.value)}
                    >
                      {DOMAINS.map((d) => (
                        <option key={d || "all"} value={d}>
                          {d || "(any domain)"}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="entry-input">Entry ID (--entry)</label>
                    <input
                      id="entry-input"
                      type="text"
                      placeholder="e.g. nist-fips-203-ml-kem"
                      value={entryId}
                      onChange={(e) => setEntryId(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="max-items-input">
                      Max Items (--max-items)
                    </label>
                    <input
                      id="max-items-input"
                      type="number"
                      min={1}
                      max={100}
                      value={maxItems}
                      onChange={(e) =>
                        setMaxItems(Number.parseInt(e.target.value, 10) || 1)
                      }
                    />
                  </div>
                </>
              )}

              {action === "sync" && (
                <>
                  <div className="field">
                    <label htmlFor="sync-dest-input">Destination (--dest)</label>
                    <input
                      id="sync-dest-input"
                      type="text"
                      value={syncDest}
                      onChange={(e) => setSyncDest(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="sync-repo-input">GitHub Repo (--repo)</label>
                    <input
                      id="sync-repo-input"
                      type="text"
                      value={syncRepo}
                      onChange={(e) => setSyncRepo(e.target.value)}
                    />
                  </div>
                </>
              )}
            </div>

            {isRunMode && (
              <div className="checkbox-row">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={dryRun}
                    onChange={(e) => setDryRun(e.target.checked)}
                  />
                  Dry Run (--dry-run)
                </label>

                {action === "curate" && (
                  <>
                    <label className="checkbox-label">
                      <input
                        type="checkbox"
                        checked={synthesize}
                        onChange={(e) => setSynthesize(e.target.checked)}
                      />
                      LLM Synthesis (--synthesize)
                    </label>
                    <label className="checkbox-label">
                      <input
                        type="checkbox"
                        checked={publish}
                        onChange={(e) => {
                          setPublish(e.target.checked);
                          if (!e.target.checked) {
                            setPublishConfirmed(false);
                          }
                        }}
                      />
                      Direct Publish (--publish)
                    </label>
                    {publish && (
                      <label className="checkbox-label">
                        <input
                          type="checkbox"
                          checked={publishConfirmed}
                          onChange={(e) =>
                            setPublishConfirmed(e.target.checked)
                          }
                        />
                        Confirm direct publish (bypass branch/PR)
                      </label>
                    )}
                  </>
                )}
              </div>
            )}

            {action === "index-build" && (
              <div className="checkbox-row">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={noEmbeddings}
                    onChange={(e) => setNoEmbeddings(e.target.checked)}
                  />
                  Skip Embeddings (--no-embeddings)
                </label>
              </div>
            )}

            <div className="cmd-preview" aria-label="Command Preview">
              uv run pqc-kb {commandArgs.join(" ")}
            </div>

            <div className="btn-row">
              <button
                type="button"
                className="btn"
                disabled={running}
                onClick={() => void handleRunCommand()}
              >
                {running ? "Running..." : "Run Command"}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={running}
                onClick={() => void handleTriggerWorkflow("daily-watch.yml")}
              >
                Dispatch daily-watch.yml
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={running}
                onClick={() =>
                  void handleTriggerWorkflow("release-and-backup.yml")
                }
              >
                Dispatch release-and-backup.yml
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={running}
                onClick={() => void handleVerifyManifest()}
              >
                Verify Manifest
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={running}
                onClick={() => void handleScanRepo()}
              >
                {"Scan Repo -> CBOM"}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={running}
                onClick={() => void handleGenerateRoadmap()}
              >
                Generate Roadmap
              </button>
            </div>
          </div>

          <div className="panel">
            <h2>CBOM Analyzer</h2>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="cbom-path-input">CBOM JSON Path</label>
                <input
                  id="cbom-path-input"
                  type="text"
                  placeholder="e.g. cbom.json"
                  value={cbomPath}
                  onChange={(e) => setCbomPath(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="cbom-profile-select">Compliance Profile</label>
                <select
                  id="cbom-profile-select"
                  value={cbomProfile}
                  onChange={(e) =>
                    setCbomProfile(e.target.value as ComplianceProfile)
                  }
                >
                  {COMPLIANCE_PROFILES.map((profile) => (
                    <option key={profile} value={profile}>
                      {profile}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="btn-row">
              <button
                type="button"
                className="btn"
                disabled={running}
                onClick={() => void handleAnalyzeCbom()}
              >
                Analyze CBOM
              </button>
            </div>
          </div>

          <div className="panel">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: "8px",
              }}
            >
              <h3 style={{ margin: 0 }}>Live Output Log</h3>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setLogs([])}
              >
                Clear Log
              </button>
            </div>
            <pre className="log-box" aria-label="Execution Log">
              {logs.length > 0
                ? logs.join("\n")
                : "No commands executed yet."}
            </pre>
          </div>
        </section>
      )}

      {activeTab === "ralph" && (
        <section role="tabpanel" aria-label="Ralph & Schedule">
          <div className="grid-2">
            <div className="panel">
              <h2>Ralph State &amp; Lock Monitor</h2>
              {repoStatus ? (
                <div className="kv-grid">
                  <span className="kv-key">lock_present</span>
                  <span>
                    <span
                      className={`badge ${
                        repoStatus.lock_present ? "badge-warn" : "badge-ok"
                      }`}
                    >
                      {repoStatus.lock_present ? "LOCKED" : "IDLE"}
                    </span>
                  </span>
                  <span className="kv-key">schema_version</span>
                  <span>{repoStatus.schema_version}</span>
                  <span className="kv-key">last_run_at</span>
                  <span>{repoStatus.last_run_at ?? "never"}</span>
                  <span className="kv-key">last_mode</span>
                  <span>{repoStatus.last_mode ?? "none"}</span>
                  <span className="kv-key">processed_count</span>
                  <span>{repoStatus.processed_count}</span>
                  <span className="kv-key">rejected_count</span>
                  <span>{repoStatus.rejected_count}</span>
                </div>
              ) : (
                <p className="notice">Loading repository status...</p>
              )}
              <div className="btn-row">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => void refreshRepoStatus()}
                >
                  Refresh Status
                </button>
              </div>
            </div>

            <div className="panel">
              <h2>macOS launchd Plist Generator</h2>
              <div className="field">
                <label htmlFor="cadence-select">Cadence</label>
                <select
                  id="cadence-select"
                  value={cadence}
                  onChange={(e) =>
                    setCadence(e.target.value as LaunchdCadence)
                  }
                >
                  <option value="weekly">Weekly (Sunday 03:00)</option>
                  <option value="monthly">Monthly (1st Sunday 04:00)</option>
                </select>
              </div>
              <div className="btn-row">
                <button
                  type="button"
                  className="btn"
                  onClick={() => void handleGeneratePlist()}
                >
                  Generate Plist
                </button>
              </div>
              <p className="notice">
                Preview only — does not write to ~/Library/LaunchAgents.
              </p>
              {plistPreview && (
                <pre
                  className="cmd-preview"
                  style={{ marginTop: "12px" }}
                  aria-label="Launchd Plist Preview"
                >
                  {plistPreview}
                </pre>
              )}
            </div>
          </div>
        </section>
      )}

      {activeTab === "config" && (
        <section role="tabpanel" aria-label="Config & Registry">
          <div className="panel">
            <h2>Allowlisted YAML Config &amp; Registry Editor</h2>
            <div className="field" style={{ maxWidth: "360px" }}>
              <label htmlFor="config-file-select">Allowlisted File</label>
              <select
                id="config-file-select"
                value={selectedConfig}
                onChange={(e) => {
                  const next = e.target.value as AllowlistedConfigPath;
                  setSelectedConfig(next);
                  void loadSelectedConfig(next);
                }}
              >
                {ALLOWLISTED_CONFIG_PATHS.map((path) => (
                  <option key={path} value={path}>
                    {path}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ marginTop: "12px" }}>
              <label htmlFor="config-editor">YAML Content</label>
              <textarea
                id="config-editor"
                className="yaml-editor"
                value={configContent}
                onChange={(e) => setConfigContent(e.target.value)}
              />
            </div>

            <div className="btn-row">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => void loadSelectedConfig(selectedConfig)}
              >
                Reload
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => void handleSaveConfig()}
              >
                Save Config
              </button>
            </div>

            {configStatus && <p className="notice">{configStatus}</p>}
            {configError && <p className="error-text">{configError}</p>}
          </div>
        </section>
      )}

      {activeTab === "keychain" && (
        <section role="tabpanel" aria-label="Keychain Secrets">
          <div className="panel">
            <h2>macOS Keychain Secret Presence</h2>
            <p className="notice" style={{ marginBottom: "12px" }}>
              Checks presence via <code>security find-generic-password -s pqc-kb</code>{" "}
              only. Secret values are never read or displayed.
            </p>
            <ul className="status-list">
              {keychainEntries.map((entry) => (
                <li key={entry.key} className="status-item">
                  <code>{entry.key}</code>
                  <span
                    className={`badge ${
                      entry.present ? "badge-ok" : "badge-missing"
                    }`}
                  >
                    {entry.present ? "Present" : "Missing"}
                  </span>
                </li>
              ))}
            </ul>
            <div className="btn-row">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => void refreshKeychain()}
              >
                Refresh Keychain Status
              </button>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
export default App;
