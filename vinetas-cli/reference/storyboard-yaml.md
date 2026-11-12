---
type: reference
---

# Storyboard YAML schema (`batch` prompts file)

`VinetasCLI batch <file.yaml>` renders one panel per entry in `panels`, in
order, to `panel-001.png`, `panel-002.png`, … Each panel also gets the project
style unless it overrides specific fields.

Write the file into your work dir under `"$V" info --print-io-dir` (sandbox rule).

## v1 — project + style + panels (most common)

```yaml
version: 1
project:
  title: "YNTSWYD Chapter 1 - Bernard's Descent"
  style:
    prompt: "Black and white gritty noir line art, heavy shadows, high contrast, crime noir"
    negative: "color, photorealistic, blurry, low quality, watermark"
    steps: 20
    guidance: 3.5
    width: 1536
    height: 640
panels:
  - prompt: "Close-up on a man's face in thick steam, eyebrows raised, mouth open in disbelief."
    seed: 1001
  - prompt: "A man before a full-length mirror in tiny running shorts, pinching his belly, scowling."
    seed: 1002
  - prompt: "Over-the-shoulder shot: a woman as a dark silhouette dominating the frame, a man small by contrast."
    seed: 1003
```

### Fields

| Key | Where | Type | Notes |
|---|---|---|---|
| `version` | top level | int | **required.** `1` or `2`. |
| `project.title` | project | string | **required.** |
| `project.style.prompt` | project | string | Style suffix applied to every panel. |
| `project.style.negative` | project | string | Negative prompt. |
| `project.style.steps` | project | int | Inference steps (higher = slower, more detail). |
| `project.style.guidance` | project | float | CFG scale. |
| `project.style.width` / `height` | project | int | Default panel dimensions. |
| `panels` | top level | array | **required, non-empty.** |
| `panels[].prompt` | panel | string | **required.** |
| `panels[].seed` | panel | int | Optional; set it for reproducible re-runs. |
| `panels[].width` / `height` | panel | int | Optional per-panel size override. |
| `panels[].character` | panel | string | v2 only — character slug (see below). |

Resolution precedence for size: per-panel `width/height` → project
`style.width/height` → built-in default. `--aspect <preset>` on the command line
applies when the YAML doesn't specify dimensions.

## v2 — consistent characters across panels

Declare characters at the project level (by slug, created/trained beforehand via
the `character` subcommands), then reference a slug per panel so the same actor
renders consistently:

```yaml
version: 2
project:
  title: "Detective Vale - Cold Open"
  characters:
    - slug: detective-vale
    - slug: the-informant
  style:
    prompt: "noir comic, ink wash, dramatic rim light"
    steps: 24
    guidance: 3.5
    width: 1536
    height: 640
panels:
  - prompt: "tight close-up, lighting a cigarette under a flickering sign"
    character: detective-vale
    seed: 2001
  - prompt: "leaning across a diner booth, sliding a photo forward"
    character: the-informant
    seed: 2002
```

Build the characters first (see `commands.md` → `character`): `create` →
`reference` → `prepare` → `train`, then `verify` to score consistency.

## Tips

- Keep `seed` values fixed while iterating on wording so only the change you make
  moves the image.
- One coherent `project.style.prompt` is what holds a storyboard's look together
  — put the medium/lighting/linework there, put the *content* in each panel prompt.
- `--preview` (or the `preview` subcommand) is a fast 512×512 draft to check
  composition before committing to a full-resolution batch.
