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
  });
});

describe("allowlist validation", () => {
  it("allows only the three approved YAML paths", () => {
    expect(isAllowlistedConfigPath("config/credibility.yaml")).toBe(true);
    expect(isAllowlistedConfigPath("config/retrieval.yaml")).toBe(true);
    expect(isAllowlistedConfigPath("sources/registry.yaml")).toBe(true);
    expect(isAllowlistedConfigPath(".env")).toBe(false);
    expect(isAllowlistedConfigPath("../secrets.yaml")).toBe(false);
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
});
