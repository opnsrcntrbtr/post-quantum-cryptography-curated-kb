# PQC-KB Desktop Control Center

Tauri v2 + React + TypeScript desktop control center for the Post-Quantum Cryptography Curated Knowledge Base.

## Prerequisites

- Node.js 20+ and `npm`
- Rust toolchain (`cargo`, `rustc`) for Tauri desktop builds
- `uv` with the repository Python environment synced (`uv sync`)

## Development

```bash
cd desktop
npm install
npm run dev          # Browser preview with deterministic mock IPC
npm run tauri dev    # Full Tauri desktop app with local Rust IPC
```

## Verification & Build

```bash
cd desktop
npm run typecheck    # Strict tsc --noEmit
npm test             # Vitest unit tests
npm run build        # Typecheck + Vite production bundle (dist/)
```

## Tabs

- **Control Center**: Trigger `watch`, `curate` (`--synthesize`, guarded `--publish`), `audit`, `index build`, `sync`, `validate`, and GitHub `workflow_dispatch` runs with live log output.
- **Ralph & Schedule**: Inspect `queue/ralph_state.json` and `queue/.ralph.lock`, and preview `launchd` weekly/monthly plists.
- **Config & Registry**: View and edit allowlisted YAML files (`config/credibility.yaml`, `config/retrieval.yaml`, `sources/registry.yaml`).
- **Keychain Secrets**: Check presence of macOS Keychain keys (`pqc-kb` service) without reading or displaying secret values.
