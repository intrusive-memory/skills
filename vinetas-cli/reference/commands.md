---
type: reference
---

# VinetasCLI command reference

Invoke through the wrapper (SKILL.md Rule 1) — it resolves the signed binary and
pins the GUI's shared model cache. Stage all file I/O under the CLI's I/O dir,
`"$V" info --print-io-dir`, or use `-o -` / `-r -` streams (Rule 2).

```bash
V=~/.claude/skills/vinetas-cli/bin/vinetas
"$V" <subcommand> …
```

Progress/log lines go to **stderr**; final output paths and `--json` payloads go
to **stdout**.

## Models

`"$V" list --json` is the source of truth; ids below are as of SwiftVinetas 0.29.0 (older Vinetas builds list fewer).

| Name | Kind | Key / notes |
|---|---|---|
| `klein4b` | on-device | FLUX.2 Klein 4B — default, all flags, LoRA, preview, character |
| `pixart-sigma` | on-device | PixArt-Sigma XL |
| `openai-gpt-image-2.6-flare` | cloud | `OPENAI_API_KEY` |
| `openai-gpt-image-2.6-sunburst` | cloud | `OPENAI_API_KEY` |
| `openai-gpt-image-2.5-flare` | cloud | `OPENAI_API_KEY` |
| `openai-gpt-image-2.5-sunburst` | cloud | `OPENAI_API_KEY` |
| `google-nano-banana-3` | cloud | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) — Google default |
| `google-nano-banana-2.1` | cloud | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) |
| `google-gemini-3.1-flash-image` | cloud | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) |
| `google-gemini-3.1-flash-lite-image` | cloud | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) |
| `google-gemini-3-pro-image` | cloud | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) |
| `bfl-flux-2-pro`, `bfl-flux-2-flex` | cloud | `BFL_API_KEY` |
| `stability-core`, `stability-ultra` | cloud | `STABILITY_API_KEY` |

`klein9b` is no longer offered by the CLI.

Aspect presets (for `--aspect`): `square`, `wide`, `ultrawide`, `portrait`,
`panel`, `strip`. Cloud models accept all but `strip`, except
`google-nano-banana-3`, `google-nano-banana-2.1` and
`google-gemini-3.1-flash-image`, which take the 4:1 strip too. An unsupported
ratio is refused before any request (exit 64). `info -m <id>` lists each
model's set.

Cloud models currently ignore `--steps`, `--guidance`, `--seed`, `--negative`
(`supports*: false` in `list --json`). Keys are read from the environment only —
no `--api-key` flag, and GUI-saved keys don't reach the CLI.

## generate — single panel

```
generate <prompt> [options]
```

| Flag | Default | Meaning |
|---|---|---|
| `<prompt>` | — | required text description |
| `-s, --style <s>` | — | style suffix for consistent look |
| `-o, --output <path>` | `panel.png` | **point into the I/O dir**, or `-` for PNG on stdout (metadata embedded, no sidecar) |
| `--model <name>` | `klein4b` | any id from `list` |
| `-r, --reference <path>` | — | conditioning image, or `-` for stdin; repeatable, 1–3 |
| `--lora <path>` | — | LoRA safetensors (local only; stage in the I/O dir) |
| `--lora-scale <f>` | `0.8` | 0.0–1.0 |
| `--seed <n>` | random | reproducibility (local only) |
| `--steps <n>` | model default | more = slower/more detail (local only) |
| `--guidance <f>` | model default | CFG scale (local only) |
| `--width <n>` / `--height <n>` | model default | overrides `--aspect` |
| `--aspect <preset>` | — | see presets above |
| `--negative <s>` | — | negative prompt (local only) |
| `--preview` | off | fast 4-step 512×512 Klein-4B draft |
| `--telemetry` | off | JSONL trace (path printed to stderr) |

Writes the PNG **and** a sibling `<output>.json` metadata sidecar
(prompt/model/seed/steps/guidance/dimensions/timestamp), unless `-o -`.

`--preview` is FLUX-only; combining it with a non-Klein-4B `--model` errors.

## batch — storyboard / panel sequence

```
batch <prompts.yaml> [options]
```

| Flag | Default | Meaning |
|---|---|---|
| `<prompts.yaml>` | — | YAML prompt file (schema → `storyboard-yaml.md`), staged in the I/O dir |
| `-o, --output-dir <dir>` | `./panels` | **point into the I/O dir** |
| `--model <name>` | `klein4b` | any id from `list` |
| `--aspect <preset>` | — | when YAML omits dimensions |
| `--preview` | off | reduced quality/resolution |
| `--telemetry` | off | JSONL trace |

Emits `panel-001.png`, `panel-002.png`, … one per `panels[]` entry.
Auto-downloads a local model on first use if absent.

## preview — fast draft

```
preview <prompt> [-o preview.png] [--telemetry]
```

Always local Klein 4B, 4 steps, 512×512. Output path must be in the I/O dir.

## list / info / download — catalog, cache, keys

```
list [--json]            # local cache status + every cloud model and whether its key resolves
info [-m <model>]        # local: repo, quantization, RAM, cache · cloud: vendor, supports, aspects, price, key source
info --print-io-dir      # sandbox-safe staging dir; prints only the path
download [-m <model>]    # fetch local weights into the shared group container (cloud id = no-op)
```

`list`/`info` only read and make no network calls, so they are safe, fast and
free — use `list --json` to check `isDownloaded` (local) or `configured`
(cloud) before a long generate/batch.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | success |
| `78` | cloud model, no API key — the message names the env var |
| `65` | vendor moderation rejected the prompt |
| `69` | vendor/service error (429/503 already retried) |

## character — consistent actors across panels (local only)

```
character create <name> [--source <photo>] [--description <text>]
character list
character info <slug>
character delete <slug> [-f|--force]
character reference <slug> [--views front,left,right,back] [--strength <f>] [--model klein4b]
character prepare <slug> [--include-source]
character train <slug> [--steps <n>] [--rank <8-64>] [--model klein4b]
character verify <slug> [--threshold <f, default 0.6>]
```

Typical pipeline for a recurring character:

1. `create "Detective Vale" --source "$IO/vale.jpg"` → assigns a slug.
2. `reference <slug>` — pencil-sketch reference sheets from the source photo.
3. `prepare <slug>` — assemble training data from the reference sheets.
4. `train <slug>` — train a LoRA adapter.
5. `verify <slug>` — DINOv2 similarity score vs the source (≥ threshold = consistent).

Then either pass the trained LoRA to `generate --lora`, or reference the slug per
panel in a **v2** storyboard YAML (`storyboard-yaml.md`). All `--source` photos
must be staged in the I/O dir (sandbox read rule). Cloud models can't use
LoRAs; for cloud consistency, try a reference sheet via `generate -r` (not
yet verified against every vendor) and check the result with `similarity`.

## classify / features / similarity — image analysis

```
classify <image> [--top <n>] [--json]      # ViT-B/16 ImageNet-1K top-N labels
features <image> [--json]                   # DINOv2-B/14 feature vector
similarity <imageA> <imageB> [--json]       # DINOv2 cosine similarity (0–1)
```

Useful for QA after a render — e.g. `similarity` a generated panel against a
character reference to confirm the actor stayed on-model. **All input images
must be in the I/O dir** or the command hits a sandbox read denial.
