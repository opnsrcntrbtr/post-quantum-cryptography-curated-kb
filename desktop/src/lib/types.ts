export const ALLOWLISTED_CONFIG_PATHS = [
  "config/credibility.yaml",
  "config/retrieval.yaml",
  "config/cbom_rules.yaml",
  "sources/registry.yaml",
] as const;

export type AllowlistedConfigPath = (typeof ALLOWLISTED_CONFIG_PATHS)[number];

export const COMPLIANCE_PROFILES = [
  "nist_ir_8547",
  "nsa_cnsa_2_0",
  "eu_bsi_hybrid",
  "in_rbi_readiness",
] as const;

export type ComplianceProfile = (typeof COMPLIANCE_PROFILES)[number];

export interface RepoStatus {
  repo_root: string;
  schema_version: string;
  last_run_at: string | null;
  last_mode: string | null;
  processed_count: number;
  rejected_count: number;
  active_lock: string | null;
  lock_present: boolean;
  lock_metadata: string | null;
}

export interface CommandOutput {
  exit_code: number;
  stdout: string;
  stderr: string;
  command: string;
}

export interface PqcLogEvent {
  stream: string;
  line: string;
}

export interface KeychainEntryStatus {
  key: string;
  present: boolean;
}

export type PqcAction =
  | "watch"
  | "curate"
  | "audit"
  | "index-build"
  | "sync"
  | "validate"
  | "info"
  | "cbom-analyze"
  | "manifest-verify";

export interface RunArgsInput {
  action: PqcAction;
  sourceId?: string;
  url?: string;
  domain?: string;
  entryId?: string;
  maxItems?: number;
  dryRun?: boolean;
  synthesize?: boolean;
  publish?: boolean;
  noEmbeddings?: boolean;
  dest?: string;
  repo?: string;
  cbomPath?: string;
  profile?: ComplianceProfile;
}

export type WorkflowName = "daily-watch.yml" | "release-and-backup.yml";

export type LaunchdCadence = "weekly" | "monthly";
