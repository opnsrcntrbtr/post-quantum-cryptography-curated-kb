#!/usr/bin/env bash
set -euo pipefail

REPO="${GITHUB_REPO:-opnsrcntrbtr/post-quantum-cryptography-curated-kb}"
KEYCHAIN_SERVICE="${KEYCHAIN_SERVICE:-pqc-kb}"

usage() {
  cat <<'EOF'
Usage: ./scripts/setup_cloud_storage.sh [--check | --help]

Zero-exposure setup helper for Cloudflare R2, Hugging Face Datasets, and NVD API secrets.
Prompts locally using `read -r -s` (no echo) and stores values directly into:
  1. GitHub Actions repository secrets (`gh secret set`)
  2. macOS Keychain (`security add-generic-password -s pqc-kb -a <KEY>`)

Options:
  --check   Display GitHub Actions Vars/Secrets names and macOS Keychain presence (never values)
  --help    Show this help message
EOF
}

check_status() {
  echo "=== GitHub Actions Variables ($REPO) ==="
  if command -v gh >/dev/null 2>&1; then
    gh variable list --repo "$REPO" || true
    echo ""
    echo "=== GitHub Actions Secrets ($REPO) ==="
    gh secret list --repo "$REPO" || true
  else
    echo "gh CLI not found on PATH"
  fi

  echo ""
  echo "=== macOS Keychain ($KEYCHAIN_SERVICE) ==="
  if command -v security >/dev/null 2>&1; then
    for key in R2_ACCOUNT_ID R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY HF_TOKEN NVD_API_KEY; do
      if security find-generic-password -s "$KEYCHAIN_SERVICE" -a "$key" >/dev/null 2>&1; then
        echo "  [present] $key"
      else
        echo "  [missing] $key"
      fi
    done
  else
    echo "macOS security CLI not available"
  fi
}

store_secret() {
  local key="$1"
  local prompt="$2"
  local val=""
  read -r -s -p "$prompt (leave blank to skip): " val
  echo ""
  if [[ -z "$val" ]]; then
    echo "  -> Skipped $key"
    return 0
  fi

  if command -v gh >/dev/null 2>&1; then
    printf '%s' "$val" | gh secret set "$key" --repo "$REPO"
    echo "  -> Set GitHub secret $key"
  else
    echo "  -> WARNING: gh CLI not found; skipped GitHub secret $key"
  fi

  if command -v security >/dev/null 2>&1; then
    security add-generic-password -U -s "$KEYCHAIN_SERVICE" -a "$key" -w "$val" >/dev/null
    echo "  -> Stored $key in macOS Keychain (service=$KEYCHAIN_SERVICE)"
  fi
}

case "${1:-}" in
  --help|-h)
    usage
    exit 0
    ;;
  --check)
    check_status
    exit 0
    ;;
  "")
    ;;
  *)
    echo "Unknown option: $1" >&2
    usage >&2
    exit 2
    ;;
esac

echo "Zero-exposure cloud storage secret setup for $REPO"
echo "Secrets are read silently and never printed or written to plaintext .env files."
echo ""

store_secret "R2_ACCESS_KEY_ID" "Enter Cloudflare R2 Access Key ID"
store_secret "R2_SECRET_ACCESS_KEY" "Enter Cloudflare R2 Secret Access Key"
store_secret "HF_TOKEN" "Enter Hugging Face write-scoped token"
store_secret "NVD_API_KEY" "Enter NVD API key (optional)"

if command -v security >/dev/null 2>&1; then
  security add-generic-password -U -s "$KEYCHAIN_SERVICE" -a "R2_ACCOUNT_ID" -w "12cd92537c33dd613132b6d87c731978" >/dev/null
  echo "  -> Stored non-secret R2_ACCOUNT_ID in macOS Keychain (service=$KEYCHAIN_SERVICE)"
fi

echo ""
echo "Done. Run './scripts/setup_cloud_storage.sh --check' to verify presence."
