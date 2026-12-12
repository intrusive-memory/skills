---
type: skill
name: vinetas-cli
description: >-
  Generate comic/storyboard panels and run image analysis with the SIGNED
  VinetasCLI — on-device (FLUX.2 Klein 4B / PixArt-Sigma from the shared
  `group.intrusive-memory.models` App Group cache) or in the cloud with the
  user's own OpenAI (GPT Image 2.6 / 2.5), Google (Nano Banana 3 / Gemini image), Black
  Forest Labs or Stability key — without driving the GUI. Use whenever an
  agent needs to: generate a storyboard or sequence of comic panels from
  prompts or from a screenplay's native GLOSA `<shot>` directives; render a
  single panel or fast preview; pick between local and cloud image models;
  create or train a character LoRA for consistent actors across panels; or
  classify / extract features / compare image similarity. Triggers on
  "generate a storyboard", "make comic panels", "render a panel", "vinetas",
  "storyboard from this script", "use gpt-image / nano banana / gemini for the
  panels", "cloud model", "consistent character across panels", "classify this
  image", or any request to produce comic/storyboard art headlessly on Apple
  Silicon.
---

# vinetas-cli

Drive the **code-signed** `VinetasCLI` to generate storyboard/comic panels and
do image analysis — headless, no GUI automation. One CLI, two kinds of model:

- **On-device** (`klein4b`, `pixart-sigma`) — runs on this Mac's GPU from the
  shared model cache the macOS/iOS apps populate. That cache lives in the
  `group.intrusive-memory.models` App Group container, so only the signed,
  entitled binary can read it.
- **Cloud** (`openai-*`, `google-*`, `bfl-*`, `stability-*`) — runs on the
  vendor's servers with the **user's own API key**, billed by the vendor.
  Never Pro-gated. See "Cloud models" below.

## The two rules that make this bulletproof

**Rule 1 — Always invoke through the wrapper. Never call a raw binary path and
never use `../SwiftVinetas/bin/vinetas`.**

```bash
V=~/.claude/skills/vinetas-cli/bin/vinetas      # the wrapper
"$V" list --json
```

The `vinetas` wrapper does two guaranteeing things on every call:

1. **Resolves a signed, entitled binary** (via `find-vinetas-cli.sh`): installed
   `/Applications/Vinetas.app` preferred, else the canonical DerivedData build —
   *never* an agent worktree build (those omit the CLI target), and *never* the
   unsigned `bin/vinetas`.
2. **Pins the cache to the GUI's shared App Group directory** so the CLI reads
   the exact `…/SharedModels` the macOS/iOS apps populate and can **never
   re-download into a private folder**. It `unset`s `ACERVO_MODELS_DIR` and
   pins `ACERVO_APP_GROUP_ID=group.intrusive-memory.models`.

Diagnostics (don't launch generation):

```bash
"$V" --print-shared-dir   # exact model dir the signed CLI reads (the GUI's cache)
"$V" --print-binary       # the resolved signed binary
"$V" info --print-io-dir  # the sandbox-safe I/O staging dir (Rule 2)
```

**Rule 2 — The CLI runs in the App Sandbox. Stage ALL file inputs and outputs
in its I/O dir (`info --print-io-dir`), or use streams.**

The CLI's entitlements are sandbox + App Group + network client +
user-selected files. It has **no Downloads entitlement** and, being a CLI, no
powerbox — so it cannot read or write `~/Downloads`, project dirs, or `/tmp`.
The one place it can always read and write is its App Group container, and the
CLI exposes a staging dir there:

```bash
V=~/.claude/skills/vinetas-cli/bin/vinetas
IO="$("$V" info --print-io-dir)"   # …/Group Containers/group.intrusive-memory.models/vinetas-io
WORK="$IO/$(date +%s)"; mkdir -p "$WORK"
# copy any INPUT files (reference images, YAML, source photos) into $WORK first
"$V" generate "a rain-soaked alley, noir" -o "$WORK/panel.png" --model klein4b
# then YOU (unsandboxed) move results wherever the user wants:
mv "$WORK/panel.png" "$WORK/panel.png.json" ./storyboard/
```

**Streams avoid staging entirely** for single-panel work: `generate -o -`
writes the PNG (metadata embedded, no sidecar) to stdout, and `-r -` reads one
reference image from stdin:

```bash
"$V" generate "same alley, at dawn" -r - -o - < ./ref.png > ./storyboard/panel-02.png
```

Clean up `$WORK` when done — the container is not user-visible, so leftovers
are easy to forget.

Models are auto-resolved — **never pass a model path**, only a model *name*
from `"$V" list`.

## Choosing a model

Run `"$V" list --json` first; it is fast, read-only, and is the source of truth
for ids (don't hard-code from memory — the cloud catalog changes with releases).

| Model | Where | Notes |
|---|---|---|
| `klein4b` | on-device | FLUX.2 Klein 4B — default; honors every flag; required for `preview`, LoRAs and `character` |
| `pixart-sigma` | on-device | PixArt-Sigma XL |
| `openai-gpt-image-2.6-flare` / `-sunburst` | cloud · `OPENAI_API_KEY` | $30/1M image output tokens |
| `openai-gpt-image-2.5-flare` / `-sunburst` | cloud · `OPENAI_API_KEY` | ~$0.03–0.25/image |
| `google-nano-banana-3` | cloud · `GEMINI_API_KEY` | ~$0.03–0.11/image · Google default; 4:1 strip |
| `google-nano-banana-2.1` | cloud · `GEMINI_API_KEY` | ~$0.03–0.11/image · 4:1 strip |
| `google-gemini-3.1-flash-image` | cloud · `GEMINI_API_KEY` | ~$0.07–0.15/image · 4:1 strip |
| `google-gemini-3.1-flash-lite-image` | cloud · `GEMINI_API_KEY` | ~$0.034/image (1K) |
| `google-gemini-3-pro-image` | cloud · `GEMINI_API_KEY` | ~$0.13–0.24/image |
| `bfl-flux-2-pro` / `-flex` | cloud · `BFL_API_KEY` | |
| `stability-core` / `-ultra` | cloud · `STABILITY_API_KEY` | |

Default to `klein4b` unless the user asks for a cloud model, no local model is
downloaded, or they want a particular vendor's look. Prices are the CLI's own
hints (`pricingHint` in `list --json`) — quote them before a big cloud batch.

## Cloud models

**Keys come from the environment only.** Resolution is `OPENAI_API_KEY`;
`GEMINI_API_KEY` (alias `GOOGLE_API_KEY`); `BFL_API_KEY`; `STABILITY_API_KEY`.
There is deliberately **no `--api-key` flag**.

- The error text and `--help` say a key saved in *Vinetas → Settings → Cloud
  Engines* also works. **For the shipped CLI it does not** — the CLI can't hold
  the keychain-sharing entitlement, so it never sees GUI-saved keys. If the
  user says "I already added it in Settings", they still need to export it.
- Check readiness without spending money: `"$V" list --json` → each cloud entry
  has `"configured": true|false`; `"$V" info -m <id>` shows the key source
  (`configured — environment (GEMINI_API_KEY)`).
- **Never print, echo, or log the key**, and never write it to a file. If it's
  missing, ask the user to export it in their shell (or run
  `! export OPENAI_API_KEY=…` themselves) — don't ask them to paste it to you.

**Cloud models ignore most tuning flags.** Every current cloud model reports
`supportsSteps/Guidance/Seed/NegativePrompt: false` — `--steps`, `--guidance`,
`--seed` and `--negative` are not applied (`generate` prints a `warning: …
ignored` line for each; the `Steps:`/`Dimensions:` log lines that follow
show the request, not what the vendor did). So:

- No seed means **no reproducibility**; re-rendering a panel gives a new image.
- Put anything you'd have put in `--negative` into the prompt as positive
  phrasing ("clean background, no text") instead.
- The OpenAI and Google models accept `square, wide, ultrawide, portrait,
  panel`. `strip` (4:1) works only on `google-nano-banana-3`,
  `google-nano-banana-2.1` and `google-gemini-3.1-flash-image`; any other
  model refuses it before a request is sent (exit 64). Check `info -m <id>`
  for a model's list.
- LoRAs, `preview`, and `character` are on-device only.

**Exit codes to branch on** (cloud runs): `78` no API key (message names the
env var — verified), `65` the vendor moderated the prompt, `69` vendor/service
error (429/503 are already retried inside the CLI). On 65, rephrase; on 69,
retry later or fall back to `klein4b`.

**Cost discipline:** a 40-panel storyboard on a cloud model is a real bill.
Before a multi-panel cloud batch, tell the user the panel count × price hint
and get a go-ahead. Draft locally (`preview` / `klein4b`) and send only the
keepers to the cloud.

## GLOSA-AV `<shot>` — the native storyboard input

When the source is a **screenplay** (Granville et al.), the panels are already
authored in it as GLOSA `<shot .../>` directives (Fountain `[[ … ]]` notes / FDX
`<glosa:shot/>`). **GLOSA-AV is the native language for a Vinetas storyboard —
render from the `<shot>` directives, don't hand-copy prompts into a side file
that drifts.** Each `<shot>` attribute maps 1:1 to a `generate` flag; a
promptless `<shot>` sets inherited defaults for the shots after it. `model=`
may be any id from `list`, cloud included — but a cloud model drops the shot's
`negative`/`steps`/`seed`/`guidance` (see above). Full spec, attribute table,
and folding rules → `reference/glosa-av.md`.

Two ways to render, **probe first**:

```bash
V=~/.claude/skills/vinetas-cli/bin/vinetas
"$V" --help 2>&1 | grep -q '^  storyboard' && echo NATIVE || echo CONVERT
```

- **NATIVE** — the binary has a `storyboard` subcommand that ingests the
  screenplay directly (folds defaults, maps `aspect`, honors per-shot attrs):
  `"$V" storyboard <ep>_storyboards.fountain --output-dir <dir> --model klein4b --continue-on-error [--dry-run]`.
- **CONVERT** (the signed `/Applications/Vinetas.app` 1.2.0 today) — convert
  `<shot>` → **one `generate` per panel**, folding defaults with the helper.
  Copy the screenplay into the I/O dir first only if a tool other than
  `glosa-shots.py` needs to read it (the helper runs unsandboxed):

  ```bash
  GS=~/.claude/skills/vinetas-cli/bin/glosa-shots.py
  OUT="$("$V" info --print-io-dir)/<ep>"; mkdir -p "$OUT"
  python3 "$GS" <ep>_storyboards.fountain --dry-run          # inspect resolved shots first
  python3 "$GS" <ep>_storyboards.fountain --jsonl | while IFS= read -r s; do
    id=$(printf '%s' "$s" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"] or "panel")')
    python3 "$GS" --to-generate-args "$s" --output "$OUT/<ep>_${id}.png" | xargs -0 "$V"
  done
  ```

  To force every shot onto one model (e.g. a cloud re-render), append
  `--model <id>` after the helper's argv — the last `--model` wins.

**Do not** funnel a GLOSA storyboard through `batch` YAML unless every shot
shares one style/negative/steps: that YAML holds `negative`/`style`/`steps` only
at `project.style`, so divergent per-shot negatives are silently lost. Details in
`reference/glosa-av.md`.

## Quick start — a storyboard (the primary use case)

1. Set `V=~/.claude/skills/vinetas-cli/bin/vinetas` and make `$WORK` under the
   I/O dir (Rule 2).
2. Confirm the model is usable so you fail fast, not 30s in:
   ```bash
   "$V" list --json   # local: "isDownloaded": true · cloud: "configured": true
   ```
   Local and absent → `"$V" download -m klein4b` (or let `batch` auto-download).
   Cloud and unconfigured → ask the user to export the key (Cloud models).
3. Write a storyboard YAML (schema → `reference/storyboard-yaml.md`) into `$WORK`.
4. Run the batch:
   ```bash
   "$V" batch "$WORK/storyboard.yaml" -o "$WORK/panels" --model klein4b
   ```
   Outputs `panel-001.png`, `panel-002.png`, … in `$WORK/panels`.
5. Move the panels out of the I/O dir to wherever they belong.

Local generation is slow (tens of seconds per panel on Apple Silicon; first run
of an uncached model also downloads multi-GB weights). Cloud panels are
network-bound (seconds to tens of seconds). **Give every generate/batch call a
generous timeout** (600000 ms+ for multi-panel batches) and expect progress on
**stderr** while final paths/JSON come on **stdout**.

## Full command surface

See `reference/commands.md` for every subcommand and flag. Summary:

- **GLOSA `<shot>`** — the native storyboard input from a screenplay; render via
  a native `storyboard` subcommand or convert to per-shot `generate`
  (`reference/glosa-av.md`, helper `bin/glosa-shots.py`).
- **generate** `<prompt>` — one panel (+ a `.json` sidecar, or PNG-to-stdout
  with `-o -`). `-r/--reference` takes 1–3 conditioning images.
- **batch** `<prompts.yaml>` — a panel sequence sharing one project style. Lossy
  for GLOSA: per-shot `negative`/`style`/`steps` can't be expressed per panel.
- **preview** `<prompt>` — fast 512×512 4-step draft (always local Klein 4B).
- **list / info / download** — model catalog, cache and cloud-key status.
- **character** `create|list|info|delete|reference|prepare|train|verify` —
  build a character LoRA (local Klein 4B) so the same actor renders
  consistently, then pass it via `generate --lora` or reference its slug in a
  v2 storyboard YAML (`reference/storyboard-yaml.md`).
- **classify / features / similarity** — ViT classification, DINOv2 feature
  vectors, and cosine similarity between two images (great for verifying
  character consistency after a render — including cloud renders).

## Failure triage

- **`fatalError: no App Group identifier configured`** — you ran an unsigned
  binary. Use the wrapper (Rule 1).
- **Read/write fails or "permission" on any path outside the I/O dir**
  (`~/Downloads`, project, `/tmp`) — sandbox denial. Stage under
  `"$V" info --print-io-dir`, or use `-o -` / `-r -` (Rule 2).
- **Exit 78, "No OpenAI API key found…"** (or Google/BFL/Stability) — the env
  var isn't set in the shell running the CLI. GUI Settings keys don't count.
- **Exit 65** — vendor moderation rejected the prompt; rephrase.
- **Exit 69** — vendor/service error after retries; retry later or go local.
- **Locator exits 1** — no signed build exists; install/build Vinetas.app or set
  `VINETAS_CLI` (the error message lists the exact fixes).
- **Model "Not downloaded"** (local) — `download -m <model>` first, or accept
  the auto-download delay on first generate/batch.
