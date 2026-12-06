# Cloud Storage Wiring Guide (Cloudflare R2 + Hugging Face Datasets)

This guide covers the `$0`-until-scale external storage wiring for `opnsrcntrbtr/post-quantum-cryptography-curated-kb`.

## 1. Pre-Configured Non-Secret Wiring

| Target | Key | Value |
| :--- | :--- | :--- |
| **GitHub Actions Variable** | `R2_BUCKET_NAME` | `pqc-kb-artifacts` |
| **GitHub Actions Variable** | `HF_DATASET_REPO` | `opnsrcntrbtrian/pqc-curated-kb` |
| **GitHub Actions Secret** | `R2_ACCOUNT_ID` | `12cd92537c33dd613132b6d87c731978` |
| **Hugging Face Dataset** | Public Dataset Repo | `https://huggingface.co/datasets/opnsrcntrbtrian/pqc-curated-kb` |

## 2. Enable Cloudflare R2 & Create S3 API Credentials

1. Open the Cloudflare R2 Dashboard for account `12cd92537c33dd613132b6d87c731978`:
   - `https://dash.cloudflare.com/12cd92537c33dd613132b6d87c731978/r2/overview`
2. Complete one-time R2 activation (10 GB/month free tier, `$0` egress).
3. Create bucket `pqc-kb-artifacts` (matching `R2_BUCKET_NAME`).
4. Under **R2 → Manage R2 API Tokens**, create an **Object Read & Write** token scoped to `pqc-kb-artifacts` and copy:
   - `R2_ACCESS_KEY_ID`
   - `R2_SECRET_ACCESS_KEY`

## 3. Create a Hugging Face Write Token

1. Visit `https://huggingface.co/settings/tokens` (signed in as `opnsrcntrbtrian`).
2. Create a fine-grained token with **Write access to contents/settings of selected repos** (`opnsrcntrbtrian/pqc-curated-kb`).

## 4. Zero-Exposure Secret Wiring

Never paste secret tokens into chat or commit them to `.env`. Run the interactive helper locally:

```bash
./scripts/setup_cloud_storage.sh
```

It reads each secret silently (`read -r -s`) and writes it directly to GitHub Actions Secrets (`gh secret set`) and macOS Keychain (`service=pqc-kb`).

Verify presence (names only, never values) with:

```bash
./scripts/setup_cloud_storage.sh --check
```

## 5. Triggering Cloud Workflows

- **Daily Watch + R2 Archival**: `gh workflow run daily-watch.yml --repo opnsrcntrbtr/post-quantum-cryptography-curated-kb`
- **Release + Hugging Face Parquet Backup**: `gh workflow run release-and-backup.yml --repo opnsrcntrbtr/post-quantum-cryptography-curated-kb`
