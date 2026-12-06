import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { App } from "../App";
import {
  buildPqcCommandArgs,
  isAllowlistedConfigPath,
  readConfigFile,
  writeConfigFile,
} from "../lib/tauri";

afterEach(() => {
  cleanup();
  try {
    window.localStorage.clear();
  } catch {
    // ignore
  }
  document.documentElement.removeAttribute("data-theme");
});

describe("buildPqcCommandArgs", () => {
  it("builds watch args with targeting filters and dry-run", () => {
    expect(
      buildPqcCommandArgs({
        action: "watch",
        sourceId: "nist-csrc-pqc",
        domain: "standards",
        maxItems: 5,
        dryRun: true,
      }),
    ).toEqual([
      "run",
      "watch",
      "--source",
      "nist-csrc-pqc",
      "--domain",
      "standards",
      "--max-items",
      "5",
      "--dry-run",
    ]);
  });

  it("builds curate args with synthesize and publish flags", () => {
    expect(
      buildPqcCommandArgs({
        action: "curate",
        synthesize: true,
        publish: true,
        dryRun: false,
      }),
    ).toEqual(["run", "curate", "--synthesize", "--publish"]);
  });

  it("builds index-build, sync, and validate args", () => {
    expect(
      buildPqcCommandArgs({ action: "index-build", noEmbeddings: true }),
    ).toEqual(["index", "build", "--no-embeddings"]);

    expect(
      buildPqcCommandArgs({
        action: "sync",
        dest: ".cache/index",
        repo: "owner/repo",
      }),
    ).toEqual(["sync", "--dest", ".cache/index", "--repo", "owner/repo"]);

    expect(buildPqcCommandArgs({ action: "validate" })).toEqual(["validate"]);

    expect(
      buildPqcCommandArgs({
        action: "cbom-analyze",
        cbomPath: "samples/cbom.json",
        profile: "nsa_cnsa_2_0",
      }),
    ).toEqual([
      "cbom",
      "analyze",
      "samples/cbom.json",
      "--profile",
      "nsa_cnsa_2_0",
    ]);

    expect(buildPqcCommandArgs({ action: "manifest-verify" })).toEqual([
      "manifest",
      "verify",
    ]);
  });
});

describe("allowlist validation", () => {
  it("allows only the four approved YAML paths", () => {
    expect(isAllowlistedConfigPath("config/credibility.yaml")).toBe(true);
    expect(isAllowlistedConfigPath("config/retrieval.yaml")).toBe(true);
    expect(isAllowlistedConfigPath("config/cbom_rules.yaml")).toBe(true);
    expect(isAllowlistedConfigPath("sources/registry.yaml")).toBe(true);
    expect(isAllowlistedConfigPath(".env")).toBe(false);
    expect(isAllowlistedConfigPath("../secrets.yaml")).toBe(false);
  });

  it("loads mock config for config/cbom_rules.yaml", async () => {
    const content = await readConfigFile(".", "config/cbom_rules.yaml");
    expect(content).toContain("nist_ir_8547");
  });

  it("rejects non-allowlisted paths in readConfigFile and writeConfigFile", async () => {
    await expect(readConfigFile(".", ".env")).rejects.toThrow(
      "Path not allowlisted",
    );
    await expect(writeConfigFile(".", ".env", "KEY=val")).rejects.toThrow(
      "Path not allowlisted",
    );
  });
});

describe("App UI", () => {
  it("switches across all 4 tabs", async () => {
    render(<App />);

    expect(
      screen.getByRole("tabpanel", { name: "Control Center" }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Ralph & Schedule" }));
    await waitFor(() => {
      expect(
        screen.getByRole("tabpanel", { name: "Ralph & Schedule" }),
      ).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: "Config & Registry" }));
    await waitFor(() => {
      expect(
        screen.getByRole("tabpanel", { name: "Config & Registry" }),
      ).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: "Keychain Secrets" }));
    await waitFor(() => {
      expect(
        screen.getByRole("tabpanel", { name: "Keychain Secrets" }),
      ).toBeInTheDocument();
    });
  });

  it("executes mock command and logs output", async () => {
    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: "Run Command" }));

    await waitFor(() => {
      const logBox = screen.getByLabelText("Execution Log");
      expect(logBox.textContent).toContain("[mock] uv run pqc-kb run watch");
      expect(logBox.textContent).toContain("[exit 0]");
    });
  });

  it("generates launchd plist preview", async () => {
    render(<App />);

    fireEvent.click(screen.getByRole("tab", { name: "Ralph & Schedule" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate Plist" }));

    await waitFor(() => {
      const preview = screen.getByLabelText("Launchd Plist Preview");
      expect(preview.textContent).toContain("dev.pqckb.ralph.weekly");
      expect(preview.textContent).toContain("<key>StartCalendarInterval</key>");
    });
  });

  it("runs CBOM Analyzer and Verify Manifest quick action", async () => {
    render(<App />);

    fireEvent.change(screen.getByLabelText("CBOM JSON Path"), {
      target: { value: "examples/app-cbom.json" },
    });
    fireEvent.change(screen.getByLabelText("Compliance Profile"), {
      target: { value: "in_rbi_readiness" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Analyze CBOM" }));

    await waitFor(() => {
      const logBox = screen.getByLabelText("Execution Log");
      expect(logBox.textContent).toContain(
        "[mock] uv run pqc-kb cbom analyze examples/app-cbom.json --profile in_rbi_readiness",
      );
      expect(logBox.textContent).toContain("[exit 0]");
    });

    fireEvent.click(screen.getByRole("button", { name: "Verify Manifest" }));

    await waitFor(() => {
      const logBox = screen.getByLabelText("Execution Log");
      expect(logBox.textContent).toContain(
        "[mock] uv run pqc-kb manifest verify",
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "Scan Repo -> CBOM" }));

    await waitFor(() => {
      const logBox = screen.getByLabelText("Execution Log");
      expect(logBox.textContent).toContain(
        "[mock] uv run pqc-kb scan repo .",
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "Generate Roadmap" }));

    await waitFor(() => {
      const logBox = screen.getByLabelText("Execution Log");
      expect(logBox.textContent).toContain(
        "[mock] uv run pqc-kb roadmap .",
      );
    });
  });

  it("includes config/cbom_rules.yaml in Config & Registry selector", async () => {
    render(<App />);

    fireEvent.click(screen.getByRole("tab", { name: "Config & Registry" }));
    const select = screen.getByLabelText("Allowlisted File");
    expect(select).toHaveTextContent("config/cbom_rules.yaml");

    fireEvent.change(select, {
      target: { value: "config/cbom_rules.yaml" },
    });

    await waitFor(() => {
      const textarea = screen.getByLabelText(
        "YAML Content",
      ) as HTMLTextAreaElement;
      expect(textarea.value).toContain("nist_ir_8547");
    });
  });

  it("renders Qubit mascot SVG in header and Guide Dock", () => {
    render(<App />);

    const mascots = document.querySelectorAll('[data-mascot="qubit"]');
    expect(mascots.length).toBeGreaterThanOrEqual(2);
    expect(
      screen.getByRole("img", { name: "Qubit the Lattice Owl" }),
    ).toBeInTheDocument();
  });

  it("supports Spotlight Tour Next, Back, Skip, Finish, Replay, and keyboard shortcuts", async () => {
    render(<App />);

    // Auto-opens on first visit
    expect(
      screen.getByRole("dialog", { name: "Qubit Interactive Tour" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Tour step counter")).toHaveTextContent(
      "1 / 5",
    );

    // Step 1 -> 2 (Control Center)
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByLabelText("Tour step counter")).toHaveTextContent(
      "2 / 5",
    );

    // Step 2 -> 3 (auto-switches to Ralph & Schedule)
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByLabelText("Tour step counter")).toHaveTextContent(
      "3 / 5",
    );
    await waitFor(() => {
      expect(
        screen.getByRole("tabpanel", { name: "Ralph & Schedule" }),
      ).toBeInTheDocument();
    });

    // Back returns to step 2 (Control Center)
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(screen.getByLabelText("Tour step counter")).toHaveTextContent(
      "2 / 5",
    );

    // Skip Tour closes and persists seen flag
    fireEvent.click(screen.getByRole("button", { name: "Skip Tour" }));
    expect(
      screen.queryByRole("dialog", { name: "Qubit Interactive Tour" }),
    ).not.toBeInTheDocument();
    expect(window.localStorage.getItem("pqc_kb_desktop_tour_seen_v1")).toBe(
      "true",
    );

    // Replay Tour button reopens at step 1
    fireEvent.click(screen.getByRole("button", { name: "Replay Tour" }));
    expect(
      screen.getByRole("dialog", { name: "Qubit Interactive Tour" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Tour step counter")).toHaveTextContent(
      "1 / 5",
    );

    // Esc closes tour
    fireEvent.keyDown(window, { key: "Escape" });
    expect(
      screen.queryByRole("dialog", { name: "Qubit Interactive Tour" }),
    ).not.toBeInTheDocument();

    // '?' reopens tour
    fireEvent.keyDown(window, { key: "?" });
    expect(
      screen.getByRole("dialog", { name: "Qubit Interactive Tour" }),
    ).toBeInTheDocument();

    // Advance to final step and click Finish
    fireEvent.click(
      screen.getByRole("button", {
        name: /Go to step 5:/,
      }),
    );
    expect(screen.getByLabelText("Tour step counter")).toHaveTextContent(
      "5 / 5",
    );
    fireEvent.click(screen.getByRole("button", { name: "Finish" }));
    expect(
      screen.queryByRole("dialog", { name: "Qubit Interactive Tour" }),
    ).not.toBeInTheDocument();
  });

  it("expands Guide Dock, shows contextual tips, and runs Try Action triggers", async () => {
    window.localStorage.setItem("pqc_kb_desktop_tour_seen_v1", "true");
    render(<App />);

    const dockToggle = screen.getByRole("button", {
      name: "Expand Qubit Guide",
    });
    fireEvent.click(dockToggle);

    expect(
      screen.getByText(/Start with a dry-run watch/i),
    ).toBeInTheDocument();

    // Trigger "Run Dry-Run Watch" from Guide Dock
    fireEvent.click(screen.getByRole("button", { name: "Run Dry-Run Watch" }));
    await waitFor(() => {
      const logBox = screen.getByLabelText("Execution Log");
      expect(logBox.textContent).toContain("[mock] uv run pqc-kb run watch");
    });

    // Switch to Config & Registry and trigger "Inspect cbom_rules.yaml"
    fireEvent.click(screen.getByRole("tab", { name: "Config & Registry" }));
    expect(
      screen.getByText(/allowlisted governance YAML files/i),
    ).toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: "Inspect cbom_rules.yaml" }),
    );
    await waitFor(() => {
      const textarea = screen.getByLabelText(
        "YAML Content",
      ) as HTMLTextAreaElement;
      expect(textarea.value).toContain("nist_ir_8547");
    });
  });

  it("toggles Dark/Light theme and persists preference", () => {
    render(<App />);

    const shell = document.querySelector(".app-shell");
    expect(shell).toHaveAttribute("data-theme", "dark");
    expect(document.documentElement).toHaveAttribute("data-theme", "dark");

    fireEvent.click(screen.getByRole("button", { name: "Toggle theme" }));
    expect(shell).toHaveAttribute("data-theme", "light");
    expect(document.documentElement).toHaveAttribute("data-theme", "light");
    expect(window.localStorage.getItem("pqc_kb_desktop_theme_v1")).toBe(
      "light",
    );

    fireEvent.click(screen.getByRole("button", { name: "Toggle theme" }));
    expect(shell).toHaveAttribute("data-theme", "dark");
    expect(window.localStorage.getItem("pqc_kb_desktop_theme_v1")).toBe("dark");
  });
});
