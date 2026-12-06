import type { QubitMood } from "../components/QubitMascot";

export type DesktopTabId = "control" | "ralph" | "config" | "keychain";

export interface TourStep {
  id: string;
  tab: DesktopTabId;
  targetId: string;
  title: string;
  highlightLabel: string;
  description: string;
  mood: QubitMood;
}

export const TOUR_STORAGE_KEY = "pqc_kb_desktop_tour_seen_v1";
export const THEME_STORAGE_KEY = "pqc_kb_desktop_theme_v1";

export const DESKTOP_TOUR_STEPS: readonly TourStep[] = [
  {
    id: "welcome",
    tab: "control",
    targetId: "header",
    title: "Welcome to PQC-KB Control Center",
    highlightLabel: "Desktop Command & Governance",
    description:
      "Meet Qubit, your Lattice Owl guide. Set your Repo Root, toggle Dark/Light theme, or press '?' anytime to replay this tour.",
    mood: "curious",
  },
  {
    id: "control-center",
    tab: "control",
    targetId: "control-panel",
    title: "Control Center & CBOM Analyzer",
    highlightLabel: "Tab 1 · CLI & CBOM",
    description:
      "Trigger watch, curate, audit, manifest verification, repo CBOM scanning, and compliance profile analysis with live log streaming.",
    mood: "curious",
  },
  {
    id: "ralph-schedule",
    tab: "ralph",
    targetId: "ralph-panel",
    title: "Ralph Loop & launchd Schedule",
    highlightLabel: "Tab 2 · State & Cadence",
    description:
      "Inspect queue/.ralph.lock concurrency state and preview weekly or monthly macOS launchd plists without touching ~/Library/LaunchAgents.",
    mood: "verified",
  },
  {
    id: "config-registry",
    tab: "config",
    targetId: "config-panel",
    title: "Allowlisted Config & Registry",
    highlightLabel: "Tab 3 · Safe YAML Editor",
    description:
      "Edit only the 4 allowlisted governance files (credibility, retrieval, cbom_rules, and source registry) with fail-closed path validation.",
    mood: "curious",
  },
  {
    id: "keychain-secrets",
    tab: "keychain",
    targetId: "keychain-panel",
    title: "macOS Keychain Secret Presence",
    highlightLabel: "Tab 4 · Zero-Leakage Audit",
    description:
      "Verify that R2, Hugging Face, Gemini, and Groq credentials exist in macOS Keychain—secret values are never read or displayed.",
    mood: "celebrating",
  },
];

export function getTourSeen(): boolean {
  try {
    if (typeof window === "undefined" || !window.localStorage) {
      return false;
    }
    return window.localStorage.getItem(TOUR_STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

export function setTourSeen(seen: boolean): void {
  try {
    if (typeof window === "undefined" || !window.localStorage) {
      return;
    }
    if (seen) {
      window.localStorage.setItem(TOUR_STORAGE_KEY, "true");
    } else {
      window.localStorage.removeItem(TOUR_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted WebView/jsdom environments
  }
}

export type ThemeMode = "dark" | "light";

export function getSavedTheme(): ThemeMode {
  try {
    if (typeof window === "undefined" || !window.localStorage) {
      return "dark";
    }
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    return saved === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}

export function saveTheme(theme: ThemeMode): void {
  try {
    if (typeof window === "undefined" || !window.localStorage) {
      return;
    }
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Ignore storage errors in restricted WebView/jsdom environments
  }
}
