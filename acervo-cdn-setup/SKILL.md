---
name: acervo-cdn-setup
type: skill
description: |
  DEPRECATED — DO NOT USE. This skill generated GitHub Actions `ensure-model-cdn.yml` workflows that auto-mirrored HuggingFace models to the Cloudflare R2 CDN on push. Those workflows were removed from all repos on 2026-06-30 because they targeted the retired r2.dev public endpoint and duplicated the real upload path. Model uploads are now done exclusively via `acervo ship` (see the acervo-download-ship / acervo-ship-queue skills). Do NOT invoke this skill or generate ensure-model-cdn.yml workflows. If a user explicitly asks to set up CI model uploads, stop and tell them the supported path is `acervo ship`.
compatibility: |
  - Tools: Bash (git, grep, find), ability to read/write files
  - Environment: macOS (uses Homebrew references), git repository access
  - Dependencies: Target repo must be a git clone with development branch
---

> # ⚠️ DEPRECATED — DO NOT USE (retired 2026-06-30)
>
> This skill generated `ensure-model-cdn.yml` GitHub Actions workflows that auto-mirrored
> HuggingFace models to the Cloudflare R2 CDN on push. **Those workflows were deleted from
> every repo** (Vinetas, SwiftBruja, SwiftProyecto, SwiftTuberia, SwiftVoxAlta, glosa-av,
> mlx-collection's `sync-models.yml`) because they targeted the **retired `r2.dev` public
> endpoint** (now disabled) and duplicated the real upload path.
>
> **Model uploads are now done exclusively via `acervo ship`** — see the `acervo-download-ship`
> and `acervo-ship-queue` skills. The serving CDN is `cdn.intrusive-memory.productions`
> (org GitHub variable `CDN_BASE_URL`).
>
> **If invoked: STOP.** Do not regenerate these workflows. Tell the user the supported path is
> `acervo ship`. The content below is retained only as historical reference.

## Overview

This skill automates the setup and migration of model CDN uploads to the standardized ACERVO pattern. It:

1. **Audits** existing workflows for legacy R2 upload patterns
2. **Detects** SwiftAcervo model dependencies by scanning code for ComponentDescriptor usage
3. **Generates** standardized `ensure-model-cdn.yml` CI workflows
4. **Removes** old upload patterns
5. **Commits** changes to the `development` branch

The skill treats each repository independently, allowing batch operations over multiple repos.

---

## How It Works

### Step 1: Scan for SwiftAcervo Usage

The skill searches the repo for:
- `SwiftAcervo` imports and framework usage
- `ComponentDescriptor` definitions with model IDs and HuggingFace slugs
- Environment variable patterns (`MODEL_ID`, `MODEL_REPO`, `MODEL_SLUG`)
- Existing hardcoded model configurations in tests, CLI arguments, or ModelManager files

**Example detection patterns**:
```swift
// Looks for these patterns:
let descriptor = ComponentDescriptor(
    id: "phi-3",
    modelRepo: "mlx-community/phi-3-mini",
    ...
)
```

### Step 2: Audit Existing Workflows

Scans `.github/workflows/` for:
- Files containing `R2_`, `CDN`, or `model.*upload` (case-insensitive)
- Hardcoded upload credentials or bucket references
- Manifest-checking patterns (even partial implementations)

Produces a report showing:
- ✅ Compliant (already follows ensure-model-cdn.yml pattern)
- ⚠️ Partial (has CDN logic but needs standardization)
- ❌ Legacy (old R2 upload pattern, needs replacement)
- ⭕ Missing (no workflow, needs creation)

### Step 3: Generate Standardized Workflow

For each detected model, the skill creates `.github/workflows/ensure-model-cdn.yml` with:

```yaml
name: Ensure Model on CDN (Midnight)

on:
  schedule:
    - cron: '0 0 * * *'  # Midnight UTC
  workflow_dispatch:

jobs:
  ensure-model-cdn:
    name: Upload Model to CDN
    runs-on: macos-26
    timeout-minutes: 240
    
    env:
      MODEL_ID: "detected-model-id"
      MODEL_REPO: "mlx-community/model-name"
      MODEL_SLUG: "mlx-community_model-name"
      HF_TOKEN: ${{ secrets.HF_TOKEN }}
      R2_BUCKET: ${{ secrets.R2_BUCKET }}
      R2_ACCESS_KEY_ID: ${{ secrets.R2_ACCESS_KEY_ID }}
      R2_SECRET_ACCESS_KEY: ${{ secrets.R2_SECRET_ACCESS_KEY }}
      R2_ENDPOINT: https://${{ secrets.R2_ACCOUNT_ID }}.r2.cloudflarestorage.com
      R2_PUBLIC_URL: ${{ secrets.CDN_BASE_URL }}

    steps:
      # Install acervo homebrew binary
      # Check manifest exists on CDN (idempotency)
      # acervo ship $MODEL_REPO  (download + manifest + upload + verify)
```

> **Note (intrusive-memory org)**: all six secrets above — `HF_TOKEN`,
> `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
> `R2_ACCOUNT_ID`, `CDN_BASE_URL` — are pre-provisioned at the org level
> and inherited by every repo automatically. Reference them with
> `${{ secrets.* }}` and do not prompt the user to create them. Only flag
> missing secrets for repos outside the `intrusive-memory` org.

**Multi-model handling**: If a repo uses multiple models (like SwiftBruja with sharded Qwen3), the skill uses a matrix to run parallel uploads:
```yaml
strategy:
  matrix:
    model: 
      - {id: model-1, repo: org/model-1, slug: org_model-1}
      - {id: model-2, repo: org/model-2, slug: org_model-2}
```

### Step 4: Remove Legacy Patterns

Deletes or archives old workflow files that match:
- `*upload*.yml`, `*cdn*.yml` (excluding ensure-model-cdn.yml)
- Files with hardcoded R2 bucket/account IDs
- Files with inline credential patterns

### Step 5: Commit to Development Branch

- Creates a single commit on the `development` branch with:
  - New/updated `ensure-model-cdn.yml`
  - Audit report (as comments in commit message or separate file)
  - Removal of legacy workflows
- Commit message format:
  ```
  ci(acervo): standardize model CDN upload workflow
  
  Detected models: [list detected model IDs]
  Removed workflows: [list removed files]
  
  Uses ACERVO pattern with Homebrew binary and organization secrets.
  References: https://github.com/intrusive-memory/SwiftAcervo
  ```

---

## Usage Patterns

### Single Repository

```
Scan ~/Projects/SwiftVoxAlta for SwiftAcervo usage, 
generate the CDN workflow, and commit to development branch.
```

The skill will:
1. Clone/navigate to the repo
2. Detect Qwen3-TTS, Kokoro, Piper models
3. Create `ensure-model-cdn.yml` with all 7 TTS models in matrix
4. Remove any existing upload workflows
5. Commit and push to development

### Batch Operation

```
Update these repos with ACERVO CDN workflows: 
- SwiftVoxAlta
- SwiftEchada
- SwiftVinetas
```

The skill processes each independently:
1. SwiftVoxAlta → detect TTS models → generate workflow → commit
2. SwiftEchada → detect delegated TTS usage → generate workflow → commit
3. SwiftVinetas → detect Flux2, PixArt models → generate workflow → commit

---

## Edge Cases & Defaults

| Scenario | Behavior |
|----------|----------|
| **No SwiftAcervo usage detected** | Report "no models found" and skip workflow generation. Do not commit. |
| **Repo already has compliant ensure-model-cdn.yml** | Audit reports ✅ compliant. Offer to review/update if changes detected. |
| **Multiple model variants (sharded, LoRA, etc.)** | Generate matrix strategy with one row per variant. Example: Qwen3 with shard-1 through shard-9 as separate matrix entries. |
| **Development branch doesn't exist** | Create it from main if needed, or error if repo is in detached state. |
| **Organization secrets not configured** | For any repo under the `intrusive-memory` GitHub org the full secret set (`HF_TOKEN`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_ACCOUNT_ID`, `CDN_BASE_URL`) is **already configured at the org level and inherited automatically** — generate the workflow with `${{ secrets.* }}` references and do not prompt the user to add them. For repos outside the `intrusive-memory` org, fall back to the "secrets must be set at org level" message. |
| **User wants dry-run before commit** | Generate and show the workflow YAML + removal list. Ask for confirmation before committing. |

---

## Detection Heuristics

### Model ID & Slug Detection

Scans for:
1. **ComponentDescriptor** definitions (primary source):
   ```swift
   ComponentDescriptor(id: "model-id", modelRepo: "org/name", ...)
   ```

2. **Environment variables** in tests/CLI:
   ```swift
   let modelId = ProcessInfo.processInfo.environment["MODEL_ID"] ?? "default"
   ```

3. **Hardcoded project.yml or PROJECT.md** configurations

4. **Naming conventions** in file/function names:
   - `ModelManager.swift` sections named after models
   - Test fixtures with model names (e.g., `qwen3_download_test.swift`)

### Legacy Workflow Detection

Matches patterns:
- `R2_BUCKET=`, `R2_ACCOUNT_ID=` in YAML
- `upload.*to.*cdn` or `cdn.*upload` (case-insensitive)
- Direct HuggingFace API tokens (security issue)
- Missing `workflow_dispatch` or scheduled cron (incomplete implementations)

---

## Output & Reporting

After processing, the skill provides:

1. **Audit Report** (console + optional markdown file)
   ```
   Repository: SwiftVoxAlta
   Status: ⚠️ PARTIAL

   Detected Models:
     ✓ qwen3-tts (mlx-community/qwen3-tts)
     ✓ kokoro (thewass/kokoro)
     ✓ piper (rhasspy/piper)

   Workflows:
     ❌ Legacy: .github/workflows/upload-tts-model.yml → REMOVING
     🔄 Replacing with: .github/workflows/ensure-model-cdn.yml

   Secrets: inherited from intrusive-memory org (HF_TOKEN, R2_*,
            CDN_BASE_URL) — no user action required.
   ```

2. **Commit** to development branch with full workflow

3. **Post-commit verification** (optional):
   - Show the diff
   - Confirm push succeeded

---

## Requirements for User

- Repository must be a git clone with development branch available
- Repo should have SwiftAcervo imported (skip gracefully if not)
- User has commit access to the repository
- Organization-level GitHub secrets: already configured for every repo under the `intrusive-memory` GitHub org (`HF_TOKEN`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_ACCOUNT_ID`, `CDN_BASE_URL`) — no setup step needed. For repos outside that org, document the requirement in the audit report.

---

## What NOT to Do

- Do not commit to `main` branch (always `development`)
- Do not push without user confirmation (offer dry-run first)
- Do not delete workflows without showing what's being removed
- Do not hardcode secrets in the generated workflow
- Do not assume all models use the same CDN bucket (use org secrets)

---

## References

- **ACERVO Pattern**: See `~/Projects/ACERVO_CDN_UPLOAD_PATTERN.md`
- **SwiftAcervo**: https://github.com/intrusive-memory/SwiftAcervo
- **ComponentDescriptor**: Check repo's ModelManager.swift or model-related config files
