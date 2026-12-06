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
});
