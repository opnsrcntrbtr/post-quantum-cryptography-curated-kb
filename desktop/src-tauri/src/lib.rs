use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::fs;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::thread;
use tauri::Emitter;

const ALLOWED_SUBCOMMANDS: &[&str] = &[
    "validate", "info", "run", "index", "query", "verify", "lineage", "sync", "cbom", "manifest",
    "scan", "ask", "roadmap",
];

const ALLOWED_CONFIG_PATHS: &[&str] = &[
    "config/credibility.yaml",
    "config/retrieval.yaml",
    "config/cbom_rules.yaml",
    "sources/registry.yaml",
];

const ALLOWED_WORKFLOWS: &[&str] = &["daily-watch.yml", "release-and-backup.yml"];

const KEYCHAIN_KEYS: &[&str] = &[
    "R2_ACCOUNT_ID",
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "HF_TOKEN",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
];

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
struct RalphStateFile {
    #[serde(default)]
    schema_version: String,
    #[serde(default)]
    last_run_at: Option<String>,
    #[serde(default)]
    last_mode: Option<String>,
    #[serde(default)]
    processed_count: u64,
    #[serde(default)]
    rejected_count: u64,
    #[serde(default)]
    active_lock: Option<serde_json::Value>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RepoStatus {
    pub repo_root: String,
    pub schema_version: String,
    pub last_run_at: Option<String>,
    pub last_mode: Option<String>,
    pub processed_count: u64,
    pub rejected_count: u64,
    pub active_lock: Option<serde_json::Value>,
    pub lock_present: bool,
    pub lock_metadata: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CommandOutput {
    pub exit_code: i32,
    pub stdout: String,
    pub stderr: String,
    pub command: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct PqcLogEvent {
    pub stream: String,
    pub line: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct KeychainEntryStatus {
    pub key: String,
    pub present: bool,
}

fn validate_repo_root(repo_root: &str) -> Result<PathBuf, String> {
    let trimmed = repo_root.trim();
    if trimmed.is_empty() {
        return Err("repo_root must not be empty".to_string());
    }
    let path = PathBuf::from(trimmed);
    if !path.is_dir() {
        return Err(format!("repo_root is not an existing directory: {trimmed}"));
    }
    Ok(path)
}

fn validate_config_rel_path(rel_path: &str) -> Result<&'static str, String> {
    ALLOWED_CONFIG_PATHS
        .iter()
        .copied()
        .find(|allowed| *allowed == rel_path)
        .ok_or_else(|| {
            format!(
                "Path '{rel_path}' is not allowlisted. Allowed: {}",
                ALLOWED_CONFIG_PATHS.join(", ")
            )
        })
}

fn xml_escape(input: &str) -> String {
    input
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&apos;")
}

pub mod commands {
    use super::*;

    #[tauri::command]
    pub fn get_repo_status(repo_root: String) -> Result<RepoStatus, String> {
    let root = validate_repo_root(&repo_root)?;
    let state_path = root.join("queue").join("ralph_state.json");
    let lock_path = root.join("queue").join(".ralph.lock");

    let state: RalphStateFile = if state_path.exists() {
        let raw = fs::read_to_string(&state_path)
            .map_err(|e| format!("Failed to read {}: {e}", state_path.display()))?;
        serde_json::from_str(&raw)
            .map_err(|e| format!("Failed to parse {}: {e}", state_path.display()))?
    } else {
        RalphStateFile {
            schema_version: "1.0".to_string(),
            ..Default::default()
        }
    };

    let lock_present = lock_path.exists();
    let lock_metadata = if lock_present {
        fs::read_to_string(&lock_path)
            .ok()
            .map(|s| s.trim().to_string())
    } else {
        None
    };

    Ok(RepoStatus {
        repo_root,
        schema_version: state.schema_version,
        last_run_at: state.last_run_at,
        last_mode: state.last_mode,
        processed_count: state.processed_count,
        rejected_count: state.rejected_count,
        active_lock: state.active_lock,
        lock_present,
        lock_metadata,
    })
}

#[tauri::command]
pub fn run_pqc_command(
    app: tauri::AppHandle,
    repo_root: String,
    args: Vec<String>,
) -> Result<CommandOutput, String> {
    let root = validate_repo_root(&repo_root)?;
    let subcommand = args
        .first()
        .map(|s| s.as_str())
        .ok_or_else(|| "Command args must not be empty".to_string())?;

    if !ALLOWED_SUBCOMMANDS.contains(&subcommand) {
        return Err(format!(
            "Subcommand '{subcommand}' is not allowlisted. Allowed: {}",
            ALLOWED_SUBCOMMANDS.join(", ")
        ));
    }

    let command_str = format!("uv run pqc-kb {}", args.join(" "));
    let mut child = Command::new("uv")
        .arg("run")
        .arg("pqc-kb")
        .args(&args)
        .current_dir(&root)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Failed to spawn `{command_str}`: {e}"))?;

    let stdout_pipe = child
        .stdout
        .take()
        .ok_or_else(|| "Failed to capture stdout".to_string())?;
    let stderr_pipe = child
        .stderr
        .take()
        .ok_or_else(|| "Failed to capture stderr".to_string())?;

    let app_out = app.clone();
    let stdout_handle = thread::spawn(move || {
        let mut collected = String::new();
        let reader = BufReader::new(stdout_pipe);
        for line_res in reader.lines() {
            if let Ok(line) = line_res {
                let _ = app_out.emit(
                    "pqc-log",
                    PqcLogEvent {
                        stream: "stdout".to_string(),
                        line: line.clone(),
                    },
                );
                collected.push_str(&line);
                collected.push('\n');
            }
        }
        collected
    });

    let app_err = app.clone();
    let stderr_handle = thread::spawn(move || {
        let mut collected = String::new();
        let reader = BufReader::new(stderr_pipe);
        for line_res in reader.lines() {
            if let Ok(line) = line_res {
                let _ = app_err.emit(
                    "pqc-log",
                    PqcLogEvent {
                        stream: "stderr".to_string(),
                        line: line.clone(),
                    },
                );
                collected.push_str(&line);
                collected.push('\n');
            }
        }
        collected
    });

    let status = child
        .wait()
        .map_err(|e| format!("Failed waiting for `{command_str}`: {e}"))?;
    let stdout = stdout_handle
        .join()
        .map_err(|_| "stdout reader thread panicked".to_string())?;
    let stderr = stderr_handle
        .join()
        .map_err(|_| "stderr reader thread panicked".to_string())?;

    Ok(CommandOutput {
        exit_code: status.code().unwrap_or(-1),
        stdout,
        stderr,
        command: command_str,
    })
}

#[tauri::command]
pub fn read_config_file(repo_root: String, rel_path: String) -> Result<String, String> {
    let root = validate_repo_root(&repo_root)?;
    let safe_rel = validate_config_rel_path(&rel_path)?;
    let target = root.join(safe_rel);
    fs::read_to_string(&target).map_err(|e| format!("Failed to read {}: {e}", target.display()))
}

#[tauri::command]
pub fn write_config_file(
    repo_root: String,
    rel_path: String,
    content: String,
) -> Result<(), String> {
    let root = validate_repo_root(&repo_root)?;
    let safe_rel = validate_config_rel_path(&rel_path)?;
    let target = root.join(safe_rel);
    fs::write(&target, content).map_err(|e| format!("Failed to write {}: {e}", target.display()))
}

#[tauri::command]
pub fn trigger_gh_workflow(
    repo_root: String,
    workflow: String,
    inputs: HashMap<String, String>,
) -> Result<CommandOutput, String> {
    let root = validate_repo_root(&repo_root)?;
    if !ALLOWED_WORKFLOWS.contains(&workflow.as_str()) {
        return Err(format!(
            "Workflow '{workflow}' is not allowlisted. Allowed: {}",
            ALLOWED_WORKFLOWS.join(", ")
        ));
    }

    let mut cmd = Command::new("gh");
    cmd.arg("workflow").arg("run").arg(&workflow);

    let mut sorted_keys: Vec<&String> = inputs.keys().collect();
    sorted_keys.sort();
    for key in sorted_keys {
        if key.is_empty()
            || !key
                .chars()
                .all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-')
        {
            return Err(format!("Invalid workflow input key: '{key}'"));
        }
        if let Some(val) = inputs.get(key) {
            cmd.arg("-f").arg(format!("{key}={val}"));
        }
    }

    let command_str = format!("gh workflow run {workflow}");
    let output = cmd
        .current_dir(&root)
        .output()
        .map_err(|e| format!("Failed to execute `{command_str}`: {e}"))?;

    Ok(CommandOutput {
        exit_code: output.status.code().unwrap_or(-1),
        stdout: String::from_utf8_lossy(&output.stdout).into_owned(),
        stderr: String::from_utf8_lossy(&output.stderr).into_owned(),
        command: command_str,
    })
}

#[tauri::command]
pub fn generate_launchd_plist(repo_root: String, cadence: String) -> Result<String, String> {
    let trimmed_root = repo_root.trim();
    if trimmed_root.is_empty() {
        return Err("repo_root must not be empty".to_string());
    }
    let escaped_root = xml_escape(Path::new(trimmed_root).to_string_lossy().as_ref());

    let (label, subcommand, calendar_block) = match cadence.as_str() {
        "weekly" => (
            "dev.pqckb.ralph.weekly",
            "curate",
            "        <key>Weekday</key>\n        <integer>0</integer>\n        <key>Hour</key>\n        <integer>3</integer>\n        <key>Minute</key>\n        <integer>0</integer>",
        ),
        "monthly" => (
            "dev.pqckb.ralph.monthly",
            "audit",
            "        <key>Weekday</key>\n        <integer>0</integer>\n        <key>Day</key>\n        <integer>1</integer>\n        <key>Hour</key>\n        <integer>4</integer>\n        <key>Minute</key>\n        <integer>0</integer>",
        ),
        other => {
            return Err(format!(
                "Invalid cadence '{other}'. Expected 'weekly' or 'monthly'."
            ))
        }
    };

    Ok(format!(
        r#"<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/env</string>
        <string>uv</string>
        <string>run</string>
        <string>pqc-kb</string>
        <string>run</string>
        <string>{subcommand}</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{escaped_root}</string>
    <key>StartCalendarInterval</key>
    <dict>
{calendar_block}
    </dict>
    <key>StandardOutPath</key>
    <string>{escaped_root}/queue/launchd-{subcommand}.out.log</string>
    <key>StandardErrorPath</key>
    <string>{escaped_root}/queue/launchd-{subcommand}.err.log</string>
    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
"#
    ))
}

#[tauri::command]
pub fn keychain_status() -> Result<Vec<KeychainEntryStatus>, String> {
    let mut results = Vec::with_capacity(KEYCHAIN_KEYS.len());
    for &key in KEYCHAIN_KEYS {
        // Check presence/absence only — never pass `-w` or read/return secret values.
        let output = Command::new("security")
            .args(["find-generic-password", "-s", "pqc-kb", "-a", key])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .map_err(|e| format!("Failed to invoke macOS security CLI: {e}"))?;

        results.push(KeychainEntryStatus {
            key: key.to_string(),
            present: output.success(),
        });
    }
        Ok(results)
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            commands::get_repo_status,
            commands::run_pqc_command,
            commands::read_config_file,
            commands::write_config_file,
            commands::trigger_gh_workflow,
            commands::generate_launchd_plist,
            commands::keychain_status,
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn config_allowlist_accepts_only_approved_yaml_files() {
        assert!(validate_config_rel_path("config/credibility.yaml").is_ok());
        assert!(validate_config_rel_path("config/retrieval.yaml").is_ok());
        assert!(validate_config_rel_path("config/cbom_rules.yaml").is_ok());
        assert!(validate_config_rel_path("sources/registry.yaml").is_ok());
        assert!(validate_config_rel_path(".env").is_err());
        assert!(validate_config_rel_path("../.env").is_err());
        assert!(validate_config_rel_path("kb/claims.jsonl").is_err());
    }

    #[test]
    fn subcommand_allowlist_includes_cbom_and_manifest() {
        assert!(ALLOWED_SUBCOMMANDS.contains(&"cbom"));
        assert!(ALLOWED_SUBCOMMANDS.contains(&"manifest"));
        assert!(ALLOWED_SUBCOMMANDS.contains(&"scan"));
        assert!(ALLOWED_SUBCOMMANDS.contains(&"ask"));
        assert!(ALLOWED_SUBCOMMANDS.contains(&"roadmap"));
        assert!(!ALLOWED_SUBCOMMANDS.contains(&"rm"));
    }

    #[test]
    fn launchd_plist_generates_weekly_and_monthly_xml() {
        let weekly = commands::generate_launchd_plist("/tmp/pqc-kb".to_string(), "weekly".to_string())
            .expect("weekly plist");
        assert!(weekly.contains("dev.pqckb.ralph.weekly"));
        assert!(weekly.contains("<string>curate</string>"));
        assert!(weekly.contains("<key>Weekday</key>"));

        let monthly =
            commands::generate_launchd_plist("/tmp/pqc-kb".to_string(), "monthly".to_string())
                .expect("monthly plist");
        assert!(monthly.contains("dev.pqckb.ralph.monthly"));
        assert!(monthly.contains("<string>audit</string>"));
        assert!(monthly.contains("<key>Day</key>"));

        assert!(commands::generate_launchd_plist("/tmp/pqc-kb".to_string(), "daily".to_string()).is_err());
    }

    #[test]
    fn repo_status_reads_ralph_state() {
        let repo_root = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .and_then(|p| p.parent())
            .expect("repo root")
            .to_string_lossy()
            .into_owned();
        let status = commands::get_repo_status(repo_root).expect("get_repo_status");
        assert_eq!(status.schema_version, "1.0");
        assert!(!status.lock_present);
    }
}
