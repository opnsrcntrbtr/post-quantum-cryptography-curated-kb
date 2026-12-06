import { QubitMascot, type QubitMood } from "./QubitMascot";
import type { DesktopTabId } from "../lib/tourSteps";

export interface GuideAction {
  id: string;
  label: string;
  onTrigger: () => void;
}

export interface MascotGuideDockProps {
  activeTab: DesktopTabId;
  mood: QubitMood;
  statusMessage: string;
  expanded: boolean;
  running: boolean;
  onToggleExpanded: () => void;
  onTryDryRunWatch: () => void;
  onVerifyManifest: () => void;
  onScanRepo: () => void;
  onRefreshStatus: () => void;
  onPreviewWeeklyPlist: () => void;
  onInspectCbomRules: () => void;
  onCheckKeychain: () => void;
}

const TAB_TIPS: Record<DesktopTabId, { title: string; tip: string }> = {
  control: {
    title: "Control Center",
    tip: "Start with a dry-run watch or verify the cryptographic KB manifest before publishing.",
  },
  ralph: {
    title: "Ralph & Schedule",
    tip: "Check queue/.ralph.lock before automated runs and preview launchd plists safely.",
  },
  config: {
    title: "Config & Registry",
    tip: "Only the 4 allowlisted governance YAML files can be loaded or saved here.",
  },
  keychain: {
    title: "Keychain Secrets",
    tip: "Audits macOS Keychain presence only—secret values are never read or exposed.",
  },
};

const MOOD_BADGE_LABEL: Record<QubitMood, string> = {
  curious: "Scanning",
  verified: "Verified",
  alert: "Alert",
  celebrating: "Ready",
};

export function MascotGuideDock({
  activeTab,
  mood,
  statusMessage,
  expanded,
  running,
  onToggleExpanded,
  onTryDryRunWatch,
  onVerifyManifest,
  onScanRepo,
  onRefreshStatus,
  onPreviewWeeklyPlist,
  onInspectCbomRules,
  onCheckKeychain,
}: MascotGuideDockProps) {
  const tabInfo = TAB_TIPS[activeTab];

  const actionsByTab: Record<DesktopTabId, GuideAction[]> = {
    control: [
      {
        id: "dry-run-watch",
        label: "Run Dry-Run Watch",
        onTrigger: onTryDryRunWatch,
      },
      {
        id: "verify-manifest",
        label: "Verify KB Manifest",
        onTrigger: onVerifyManifest,
      },
      {
        id: "scan-repo",
        label: "Scan Repo -> CBOM",
        onTrigger: onScanRepo,
      },
    ],
    ralph: [
      {
        id: "refresh-status",
        label: "Refresh Status",
        onTrigger: onRefreshStatus,
      },
      {
        id: "preview-weekly-plist",
        label: "Preview Weekly launchd Plist",
        onTrigger: onPreviewWeeklyPlist,
      },
    ],
    config: [
      {
        id: "inspect-cbom-rules",
        label: "Inspect cbom_rules.yaml",
        onTrigger: onInspectCbomRules,
      },
    ],
    keychain: [
      {
        id: "check-keychain",
        label: "Check Keychain Presence",
        onTrigger: onCheckKeychain,
      },
    ],
  };

  const actions = actionsByTab[activeTab];

  return (
    <aside
      className={`mascot-guide-dock ${expanded ? "is-expanded" : "is-collapsed"}`}
      aria-label="Qubit Guide Dock"
    >
      <button
        type="button"
        className="guide-dock-toggle"
        aria-expanded={expanded}
        aria-label={expanded ? "Collapse Qubit Guide" : "Expand Qubit Guide"}
        onClick={onToggleExpanded}
      >
        <QubitMascot
          mood={mood}
          size={34}
          ariaLabel={`Qubit Guide (${mood})`}
        />
        <span className="guide-dock-toggle-text">
          <strong>Qubit Guide</strong>
          <span className={`guide-mood-pill mood-${mood}`}>
            {MOOD_BADGE_LABEL[mood]}
          </span>
        </span>
        <span className="guide-chevron" aria-hidden="true">
          {expanded ? "▾" : "▴"}
        </span>
      </button>

      {expanded && (
        <div className="guide-dock-body">
          <div className="guide-dock-meta">
            <span className="guide-tab-label">{tabInfo.title}</span>
            <p className="guide-tip-text">{tabInfo.tip}</p>
            {statusMessage && (
              <p className="guide-status-text" role="status">
                {statusMessage}
              </p>
            )}
          </div>

          <div className="guide-actions">
            <span className="guide-actions-label">Try Action</span>
            <div className="guide-actions-list">
              {actions.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className="btn btn-secondary btn-sm guide-action-btn"
                  disabled={running}
                  onClick={item.onTrigger}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}
