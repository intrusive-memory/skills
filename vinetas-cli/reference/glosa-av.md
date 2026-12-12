---
type: reference
---

# GLOSA-AV `<shot>` — the native storyboard input language

A screenplay annotated with GLOSA (`glosa-av`, source:
`~/Projects/package-collection/pkg/glosa-av`, lib `GlosaCore`) is the **native**
way to describe a storyboard for Vinetas. Panels are authored as `<shot .../>`
directives living invisibly inside the screenplay — Fountain `[[ … ]]` notes or
`<glosa:shot/>` FDX elements — so the script stays readable and valid without
them. **Treat the screenplay's `<shot>` directives as the source of truth for a
storyboard; do not hand-transcribe prompts into a separate file that then drifts.**

Granville convention: shots live in `episodes/<ep>_storyboards.fountain`, split
out from the audio script; rendered panels go to `storyboards/`.

## `<shot>` attributes — a 1:1 mirror of `generate`

`GlosaCore.Shot` (`Sources/GlosaCore/Shot.swift`) is documented as mirroring the
`vinetas generate` command exactly. Every attribute maps to one `generate` flag:

| `<shot>` attribute | `generate` flag | Notes |
|---|---|---|
| `prompt` | `<prompt>` arg | the panel description. **Empty `prompt` = a defaults setter, renders nothing** (see below). |
| `style` | `--style` | style suffix for a consistent look |
| `model` | `--model` | any id from `vinetas list` — `klein4b`, `pixart-sigma`, or a cloud id like `google-nano-banana-3` (raw string; validator only warns). Cloud ids drop `steps`/`guidance`/`seed`/`negative`; `aspect="strip"` works only on `google-nano-banana-3`, `google-nano-banana-2.1` and `google-gemini-3.1-flash-image`, and other cloud ids refuse it. |
| `aspect` | `--aspect` | `square`/`wide`/`ultrawide`/`portrait`/`panel`/`strip` (raw string) |
| `width` / `height` | `--width` / `--height` | pixel overrides; win over `aspect` |
| `steps` | `--steps` | inference steps |
| `guidance` | `--guidance` | CFG scale |
| `seed` | `--seed` | reproducibility |
| `negative` | `--negative` | negative prompt |
| `lora` | `--lora` | LoRA safetensors path |
| `loraScale` | `--lora-scale` | 0.0–1.0 |
| `output` | `--output` | output path |
| `preview` | `--preview` | flag |
| `telemetry` | `--telemetry` | flag |

`id="…"` is **not** a `GlosaCore.Shot` field — GlosaCore ignores it. It is a
convenience label for downstream orchestrators (i.e. this skill) to name output
files (`ep1_sc1_<id>.png`). Read it off the raw tag yourself when naming panels.

`aspect="wide"` resolves to 16:9 and is memory-clamped to **2144×1200** at
generation time on this cache — so pass `--aspect wide`, don't hardcode
width/height, and let the engine clamp.

## The defaults-folding convention (critical)

A `<shot>` **with no `prompt`** renders nothing. Instead its other attributes
become the **active defaults** for every subsequent `<shot>` in document order:

- A later `<shot>` **with** a `prompt` renders a panel, inheriting each active
  default it does not set itself. **The shot's own attribute wins per-attribute**
  (wholesale replacement of that one attribute — a shot that sets `negative`
  replaces the default negative entirely, it does not append).
- A later no-`prompt` `<shot>` **updates** the active defaults going forward
  (each attribute it names replaces that entry).

GlosaCore is *parse-and-carry*: it emits every `<shot>` (defaults ones included,
recognizable by empty `prompt`) in `documentIndex` order and does **not** fold.
**Folding the defaults into each rendered shot is the orchestrator's job** — i.e.
this skill's. The typical file opens with one promptless
`<shot style="…" aspect="wide" steps="8" negative="…"/>` that sets the fleet
look, then each real panel supplies only its `prompt` (+ a tailored `negative`).

## Rendering GLOSA shots — two paths

### Path A — native ingestion, if the binary supports it (preferred)

Some builds expose a `storyboard` subcommand that parses `<shot>` directly:

```bash
V=~/.claude/skills/vinetas-cli/bin/vinetas
"$V" storyboard <screenplay.fountain> --output-dir <dir> --model klein4b --continue-on-error [--dry-run]
```

**Probe first** — the signed `/Applications/Vinetas.app` (as of this writing)
does **not** have it; `help` lists only generate/batch/preview/… :

```bash
"$V" --help 2>&1 | grep -q '^  storyboard' && echo NATIVE || echo CONVERT
```

If `NATIVE`, use Path A (it folds defaults, maps `aspect`, and honors per-shot
attributes itself). Set steps via the markup (`steps="8"` on the defaults shot);
the subcommand has no `--steps` flag.

### Path B — convert `<shot>` → `generate`, one call per panel (the fallback)

When there is no native subcommand, **render one `generate` per prompt-bearing
shot, folding the active defaults yourself.** This is fully faithful: `generate`
accepts every `<shot>` attribute (they mirror it 1:1), so per-shot `negative`,
`style`, `steps`, `seed`, etc. are all preserved.

Use the helper to do the parsing + folding deterministically:

```bash
V=~/.claude/skills/vinetas-cli/bin/vinetas
GS=~/.claude/skills/vinetas-cli/bin/glosa-shots.py
SHARED="$("$V" --print-shared-dir 2>/dev/null)"
OUT="$(dirname "$SHARED")/vinetas-out"; mkdir -p "$OUT"   # writable output (see SKILL.md Rule 2)

# Emit one folded, resolved shot per line as JSON (id, prompt, style, aspect, steps, negative, …):
python3 "$GS" episodes/ep1_sc1_storyboards.fountain --jsonl | while IFS= read -r shot; do
  id=$(printf '%s' "$shot" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
  # build flags from the JSON and call generate:
  python3 "$GS" --to-generate-args "$shot" --output "$OUT/ep1_sc1_${id}.png" | \
    xargs -0 "$V" generate
done
```

`glosa-shots.py` (in `bin/`) parses `<shot>` tags, applies the defaults-folding
rules above, and prints each renderable shot as resolved JSON — or, with
`--to-generate-args`, as a NUL-delimited `generate` argument vector. Run it with
`--dry-run` to inspect resolved prompts before committing to a long batch.

### Why not `batch` YAML for GLOSA?

The `batch` YAML (`PromptFile`, see `storyboard-yaml.md`) is **structurally
lossy** for GLOSA: `negative`, `style`, `steps`, and `guidance` exist **only at
`project.style`** (shared by all panels); per-panel keys are limited to `prompt`,
`seed`, `width`, `height`, `character`. A storyboard whose shots each carry a
**different** `negative` (the normal case) **cannot** be represented — the batch
would silently apply one shared negative to every panel.

So: use `batch` YAML **only** when every shot shares the same style/negative/
steps (fold those into `project.style`, list per-panel `prompt`+`seed`). It loads
the model once and is faster. The moment negatives diverge, fall back to Path B
(per-shot `generate`). Never quietly collapse divergent negatives into one.
