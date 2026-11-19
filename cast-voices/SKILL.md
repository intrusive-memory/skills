---
type: skill
name: cast-voices
description: Create multi-model .vox voice identities from the voice prompts in a podcast project's CAST.md (legacy PROJECT.md cast: on older echada binaries) using the signed echada CLI. Use this skill whenever the user asks to "create voices", "cast the voices", "generate the cast", "make the .vox files", "design a voice from a prompt", "regenerate a character's voice", "make voice samples", "render dossier samples", "longer samples", or any variation of turning the voicePrompt/voiceDescription fields in the cast roster into voxalta .vox files. Generates BOTH the 1.7b and 0.6b Qwen3-TTS embeddings into each character's single .vox. Also renders playable dossier samples with `echada sample` (VoxAlta, and ElevenLabs on >= 3.2.0) and explains the long reading-passage auditions (>= 2.0.0, `--audition-variant`). Also covers the ElevenLabs path: when a character has `provider: elevenlabs` in CAST.md, or the user asks for "ElevenLabs voices", design candidate voices with `echada voices design`, let the person listen, then save their choice with `--pick` (or `echada voices assign` for premade voices). Works across all intrusive-memory.productions podcasts/* projects (confessions, mr-mr-charles, meditations, etc.).
---

Designs neural voices from the `voicePrompt`/`voiceDescription` text in a
project's cast roster — **`CAST.md`** (owned by SwiftReparto, sitting beside
`PROJECT.md`) on a CAST.md-capable `echada` (≥ 1.0.0), or the legacy `cast:`
block in `PROJECT.md` on older binaries — and writes one multi-model `.vox`
per character. **Where** that `.vox` lives is echada's call, and the
member's `voices.voxalta` pointer in the roster is the authority (relative
to the roster's directory):

| echada | `.vox` location |
|--------|-----------------|
| ≥ 3.0.0 | beside the member's `manifest:` (`<bundle>/voice/<NAME>.vox`), else the existing `voices.voxalta` path (regenerated in place), else `characters/<NAME>.dossier/voice/<NAME>.vox`. The name is the exact canonical name, spaces kept: `THE PRACTITIONER.vox` |
| ≤ 2.x | `<project>/voices/<NAME>.vox` (spaces → underscores) |

Old `voices/X.vox` pointers keep resolving on 3.0, so unmigrated projects
still work; `echada migrate voices` moves them into the character records.
Driven by `~/.claude/skills/cast-voices/generate-cast-voices.sh`, which
wraps the **signed** `echada` CLI and does the whole job: precondition
guards → two-pass generation → reads the pointers back → verification.

Run it from anywhere, pointing at a project directory:

```bash
~/.claude/skills/cast-voices/generate-cast-voices.sh ~/Projects/podcasts/confessions
# → resolves cast, generates 1.7b + 0.6b into each member's .vox, verifies both slugs
```

## Cast source: CAST.md, with a probed PROJECT.md fallback

The cast roster moved out of `PROJECT.md`'s `cast:` front matter into a
standalone **`CAST.md`** (`type: cast` front matter, owned by SwiftReparto)
that always sits in the project directory beside `PROJECT.md`. `PROJECT.md`
still owns project config (`title`, `episodesDir`, `filePattern`, `tts.model`)
and is still required. Older `echada` binaries (≤ 0.17.0 — the Homebrew one,
and the signed binary embedded in shipped `Produciesta.app` bundles) predate
CAST.md and still read/write `PROJECT.md`'s `cast:`.

**Never assume which one you have — probe the binary at runtime** by its
major version, falling back to the verbs in the `SUBCOMMANDS:` section of
`echada --help`: `migrate` and `sample` mean 3.0. Don't probe for the
`verify` verb; only 1.x had it (2.0.0 removed it), so it says nothing about
2.x or 3.x. And don't probe with `echada migrate --help`: ArgumentParser
prints root help and exits 0 for any `--help`, even for verbs the binary
lacks.

```bash
E=echada
MAJOR="$("$E" --version 2>/dev/null | head -n1 | grep -oE '^[0-9]+' || echo 0)"
VERBS="$("$E" --help 2>/dev/null | awk '/^SUBCOMMANDS:/{f=1;next} f&&/^[^[:space:]]/{f=0} f&&NF{print $1}')"
V3=0; { [ "$MAJOR" -ge 3 ] || grep -qxE 'migrate|sample' <<<"$VERBS"; } && V3=1
# V3=1: .vox files go in character records (EC-23); `migrate voices`, `sample` exist.
if [ "$MAJOR" -ge 1 ] || [ "$V3" -eq 1 ]; then
  # CAST.md-capable (echada >= 1.0.0): cast lives in CAST.md.
  # 1.x seeds CAST.md from a legacy PROJECT.md cast: block and leaves
  # PROJECT.md alone. 2.0.0+ MIGRATES it: roster -> CAST.md, original ->
  # PROJECT.md.bak, cast: block removed. A Produciesta that still reads cast
  # from PROJECT.md then shows every character unassigned.
  # `--cast <filename>` overrides the roster FILENAME (no path separators).
  CAST_FILE="CAST.md"
else
  # Legacy fallback (echada < 1.0.0): cast lives in
  # PROJECT.md's cast: front matter; there is no CAST.md surface.
  # Read/write prompts there.
  CAST_FILE="PROJECT.md"
fi
```

The driver script does exactly this probe and prints which roster and which
voice layout it chose. echada 1.x also had `echada verify cast` (report-only
divergence check) and `echada prune cast` (removes the legacy block after
verify passes). 2.0.0 removed both because migration is automatic; restore
`PROJECT.md.bak` to undo.

**echada 3.0 doesn't discover characters.** `echada generate cast` is gone,
and `echada cast` no longer builds the roster: CAST.md comes from
`personaje cast-discover` (SwiftPersonaje), or by hand. On an empty roster
`echada cast` stops with that advice, and the driver stops too (exit 2).
3.0 also requires **canonical names** (the exact `CAST.md` spelling); a
member whose name isn't canonical fails, and `reparto canonicalize` fixes
CAST.md.

## How it actually works (read before running)

- **A `.vox` holds MULTIPLE model embeddings.** Per `~/Projects/vox-format`,
  a `.vox` is a ZIP whose engine embeddings are namespaced by model slug:
  `embeddings/qwen3-tts/1.7b/clone-prompt.bin` and `.../0.6b/clone-prompt.bin`
  live in the **same file**. Each slug is a separate Acervo
  StoredModelReference. We want both present so downstream rendering can use
  either model size.
- **So generation is TWO passes into the same files.** `echada cast` writes
  the slug for whichever `--tts-model` it ran with. Run it with `1.7b`, then
  again with `0.6b`; both passes resolve each member to the same `.vox`
  (its `voices.voxalta` path, or the EC-23 location on 3.0). The second pass
  **opens the existing `.vox` and appends** its slug — it does not overwrite.
  `PROJECT.md`'s `tts.model` (or any Acervo StoredModelReference it specs) is
  advisory; we override per pass and always produce **both**. (`tts.model`
  stays in `PROJECT.md` in both modes — it is project config, not cast.)
- **Per-variant idempotency.** If a `.vox` already has the requested slug,
  that character is skipped (`Generated: 0`). If it has only 1.7b (older
  files — e.g. confessions' `voices/*.vox`, which predate the 0.6b standard),
  the 0.6b pass just adds the missing slug to the existing file.
- **NEVER use `--force-regenerate` to add a model.** It **discards** the
  existing `.vox`, destroying the slug from the first pass. The driver never
  passes it. Use it only to rebuild a voice from scratch (both passes).
- **Must use the SIGNED echada.** Only the App-Group-entitled binary
  (`group.intrusive-memory.models`) reuses StoredModelReferences already
  downloaded into the shared container. The Homebrew `echada` is **unsigned**
  and will fail to find / re-download the models. The driver resolves the
  signed one (`~/Projects/package-collection/pkg/SwiftEchada/bin/echada`;
  the old `~/Projects/SwiftEchada/bin/echada` is checked second) and warns if
  it falls back. Check `bin/echada --version`: a stale `bin/` build can lag
  the Homebrew release. Rebuild with `make install && make codesign-cli`.
- **The audition text is a long reading passage (echada >= 2.0.0).** The
  reference clip that each `.vox` embedding is locked from is no longer a
  single sentence. In English it is one of six curated excerpts from *The
  North Wind and the Sun*, the *Rainbow Passage* and *Please Call Stella*
  (34-51 words, about 12-15 seconds), which gives the clone more to lock onto.
  Other languages still use curated single sentences. The pool entry is
  picked by a stable hash of the character name, so a voice is reproducible.
  But **regenerating a cast made by echada < 2.0.0 gives different voices.**
  Warn the person before a `--force-regenerate` on an older project.
- **`--audition-variant N`** (on `echada cast` and `echada generate vox`)
  forces pool entry `N` (0-5 for English) for every character, for A/B
  listening. The driver doesn't pass it. Run by hand, pass the same `N` on
  both the 1.7b and 0.6b passes.

## Prerequisites

macOS, Apple Silicon. On-device (MLX); no Linux/`apt-get` path.

```bash
# The signed, app-group-entitled echada (and diga) come from SwiftEchada/SwiftVoxAlta.
codesign -d --entitlements - ~/Projects/package-collection/pkg/SwiftEchada/bin/echada 2>/dev/null | grep group.intrusive-memory.models
# → [String] group.intrusive-memory.models
```

If `~/Projects/package-collection/pkg/SwiftEchada/bin/echada` is missing or unsigned, build + sign it:

```bash
cd ~/Projects/package-collection/pkg/SwiftEchada && make install && make codesign-cli
```

The Qwen3-TTS models must be in `~/Library/Group Containers/group.intrusive-memory.models`:
**Base-1.7B**, **Base-0.6B**, and **VoiceDesign-1.7B** (Phase A always uses the
1.7B design model regardless of `--tts-model`). A missing model is fetched on
first use; warm runs load from disk.

## Run (agent path)

The driver is the whole flow. It probes the binary's version (see the
capability section above) and picks `CAST.md` or the legacy `PROJECT.md`
`cast:` accordingly. It **stops** (exit 2) if `PROJECT.md` is absent, the
roster is empty (run `personaje cast-discover`), any cast member lacks a
voicePrompt, or echada can't place a voice (a `✗` in the dry run, e.g. a
non-canonical name: run `reparto canonicalize`) — fix the project first,
then re-run.

After generation it reads every `voices.voxalta` pointer from the roster's
YAML front matter (inline, block-list and flow-list forms; spaces kept) and
verifies the file each one names, wherever it lives. It also **reports** (never
moves or deletes) a legacy `voices/` folder: pointers that still name
`voices/`, and `.vox` files there that no pointer names. On 3.0 it adds a
hint to run `echada migrate voices`.

```bash
~/.claude/skills/cast-voices/generate-cast-voices.sh <PROJECT_DIR>   # default: .
# Output ends with, per character (the pointer as written in CAST.md):
#   ✓ characters/NARRATOR.dossier/voice/NARRATOR.vox: [1.7b 0.6b ]
#   DONE: all voices carry [1.7b 0.6b].
```

Override the binary if needed:

```bash
ECHADA=/path/to/signed/echada ~/.claude/skills/cast-voices/generate-cast-voices.sh ~/Projects/podcasts/x
```

Toolchain self-check (scratch project, no real data, ~25s warm):

```bash
bash ~/.claude/skills/cast-voices/smoke.sh   # → "SMOKE PASS"
```

### Doing it by hand (what the driver runs)

```bash
cd ~/Projects/podcasts/x
E=~/Projects/package-collection/pkg/SwiftEchada/bin/echada
[ "$("$E" --version | head -n1 | grep -oE '^[0-9]+')" -ge 1 ] && echo "cast source: CAST.md" || echo "cast source: PROJECT.md (legacy)"
"$E" cast --project PROJECT.md --dry-run --verbose   # ensures/migrates CAST.md; "has no cast members" = stop
"$E" generate vox --project PROJECT.md --dry-run --verbose   # 2.x+: "(empty — will skip)" or "✗" = stop; 3.0 prints each "→ <path>"
"$E" cast --project PROJECT.md --tts-model 1.7b --verbose   # pass 1
"$E" cast --project PROJECT.md --tts-model 0.6b --verbose   # pass 2 — appends, do NOT add --force-regenerate
grep -A2 'voxalta:' CAST.md   # where each voice went (paths relative to CAST.md)
unzip -Z1 "characters/NARRATOR.dossier/voice/NARRATOR.vox" | grep embeddings   # the pointer's path; both 1.7b/ and 0.6b/ present
```

On 3.0, two more verbs:

```bash
"$E" migrate voices --project PROJECT.md           # dry run: old path → new path per member, plus unclaimed voices/ files
"$E" migrate voices --project PROJECT.md --apply   # copy + SHA-256 check, rewrite pointers, then remove old files
"$E" sample "THE PRACTITIONER" --project PROJECT.md   # <character dir>/voice/sample-neutral.m4a from the .vox's embedded sample
"$E" sample NARRATOR --all-variants --json            # every samples.yaml variant (or neutral per model size)
```

### VoxAlta dossier samples (`echada sample`, echada >= 3.0.0)

Samples are written beside the `.vox` as 24 kHz mono AAC:
`<character dir>/voice/sample-<variant>.m4a`. Model sizes other than 1.7b
add a suffix: `sample-neutral-0.6b.m4a`.

- **`neutral` (the default) does no synthesis.** It exports the clip already
  embedded in the `.vox`, which is the audition passage above. On a voice
  made by echada >= 2.0.0, that is the long 12-15 second reading passage.
  This is the best "what does this voice sound like" sample, and it's free.
  Passing `--text` with `neutral` synthesizes new audio instead.
  Caveat: the `sampleText` it reports is recomputed from the current pool.
  It does not come from the `.vox`. It's wrong for voices made with
  `--audition-variant` or by echada < 2.0.0.
- **Any other `--variant`** (e.g. `whisper`, `angry`) synthesizes new audio.
  The text comes from `--text`, else the character's `sampleLine` in
  `CHARACTER.md` front matter, else a fixed neutral sentence. The variant
  name is the delivery instruction. For a longer custom sample, pass a longer
  `--text`. A reading-passage length (30-50 words) works better than a
  one-liner.
- **`--all-variants`** renders every entry in `<character dir>/voice/samples.yaml`
  (a list of `variant`, `text`, optional `model`, `language`, `instruct`).
  `text` is required in each entry, so every `samples.yaml` entry is
  synthesized. To get the free embedded clip as well, run plain
  `echada sample NAME` (and `--model 0.6b`).
  With no `samples.yaml`, it renders `neutral` for each model size the `.vox`
  holds. It can't be combined with `--variant` or `--text`.
- **`--model 0.6b`** renders on the small model (default `1.7b`).
- **`--json`** prints `variant`, `model`, `language`, `sampleText` and the
  path for the manifest writer. echada never writes `manifest.json`. The
  dossier builder (or SwiftDossier / Personaje) registers the files.

```yaml
# characters/MAYA.dossier/voice/samples.yaml
- variant: neutral-long
  text: "When the sunlight strikes raindrops in the air, they act as a prism and form a rainbow. ..."
- variant: whisper
  text: "Did you sleep at all? I heard you pacing until nearly four."
  instruct: "whispering, worried"
- variant: whisper
  model: 0.6b
  text: "Did you sleep at all? I heard you pacing until nearly four."
```

`--project` always points at `PROJECT.md` in both modes. On a CAST.md-capable
binary the cast roster is read from (and written to) `CAST.md` beside it —
seeded from a legacy `cast:` block automatically if `CAST.md` is absent — and
`--cast <filename>` renames the roster file (filename only; path separators
are rejected). On a legacy binary the same commands read/write `PROJECT.md`'s
`cast:` directly.

One ad-hoc voice from a prompt (no project), e.g. to audition wording:

```bash
~/Projects/package-collection/pkg/SwiftEchada/bin/echada voice "Warm, measured male documentary narrator. Calm baritone." \
  --output /tmp/NARRATOR.vox --name NARRATOR --tts-model 0.6b --verbose   # → "Wrote /tmp/NARRATOR.vox"
```

Regenerate a single character (both passes), or force a full rebuild:

```bash
"$E" cast --project PROJECT.md --character NARRATOR --tts-model 1.7b
"$E" cast --project PROJECT.md --character NARRATOR --tts-model 0.6b
# full rebuild of one voice (discards then recreates — then re-add the other slug):
"$E" cast --project PROJECT.md --character NARRATOR --tts-model 1.7b --force-regenerate
"$E" cast --project PROJECT.md --character NARRATOR --tts-model 0.6b
```

## ElevenLabs voices

The VoxAlta `.vox` path above stays the **default**. Use this section only
when the user asks for ElevenLabs voices (or a character has
`provider: elevenlabs` in CAST.md). Never route characters here on your own.

**ElevenLabs voices are additive (echada >= 3.1.1).** `voices design --pick`
and `voices assign` add `voices.elevenlabs` beside the character's VoxAlta
voice. They do not write or change `provider:`, so the character still
renders in VoxAlta. Rendering in ElevenLabs is chosen per run with
`produciesta generate --provider elevenlabs` or PROJECT.md `tts.providerId`.
Pass `--switch` to `--pick` or `assign` only when the person wants ElevenLabs
to be permanent for that character: it also sets `provider: elevenlabs`
(Produciesta prefers a member's `provider:` over everything, and
`produciesta generate --provider` cannot override it).
Needs echada >= 3.1.1 and `ELEVENLABS_API_KEY` set (check with
`test -n "$ELEVENLABS_API_KEY"`; never print it).

### Designed voices: two steps, and a person chooses

```bash
# Step 1: generate candidates. Writes preview WAVs + index.json, then exits.
"$E" voices design [CHARACTER ...] --project PROJECT.md [--cast CAST.md] \
  [--role narrator,lead] [--sample-text "<100-1000 chars>"] \
  [--design-model eleven_multilingual_ttv_v2|eleven_ttv_v3] \
  --candidates-dir ./candidates

# Step 2: ONLY after the person has listened and named a candidate.
"$E" voices design --candidates-dir ./candidates --pick <generated_voice_id> \
  CHARACTER --project PROJECT.md [--cast CAST.md]
```

1. Run step 1 with `--candidates-dir`. No character names means every
   character with `provider: elevenlabs`; if there are none, name characters
   or pass `--all` (every member with a `voicePrompt`). `index.json` lists, per candidate,
   `character`, `generated_voice_id`, `preview_file`, `prompt_sent`,
   `design_model` and `sample_text`.
2. **STOP.** Present the preview WAV paths to the person, grouped by
   character, and offer to play them (e.g. `afplay <preview_file>`). Wait for
   them to say which `generated_voice_id` they want.
3. Run `--pick` with the id **they chose**. It saves the voice into the
   character's `.vox` (the qwen3-tts entries and `voices.voxalta` stay) and adds
   `voices.elevenlabs` in CAST.md; `provider:` is left alone unless you add
   `--switch`. Redesigning
   deletes the old ElevenLabs voice only after the new one is saved.

**Never `--pick` on a person's behalf. Never run `--pick` unless the person has
listened to the previews and told you which candidate they want, even if one
looks obviously best or the run is otherwise unattended.** Picking spends a
voice slot; a skipped listening pass means a wasted slot.

### Premade and library voices

```bash
"$E" voices assign CHARACTER --provider elevenlabs --voice-id <id> --project PROJECT.md
```

This validates the id and writes it under `voices.elevenlabs` in CAST.md (add `--switch` to also set `provider: elevenlabs`). Premade/library voices take
**no** designed slot and cost no design credits, so prefer them for minor
roles (underfive, background).

### ElevenLabs dossier samples (echada >= 3.2.0)

The dossier's secondary, ElevenLabs sample set sits beside the VoxAlta samples
(`voice/sample-<variant>-elevenlabs.m4a`, shown on the page as "ElevenLabs").
The character needs `voices.elevenlabs` first (a designed `.vox` or an assigned
id). In a podcast with a dossier builder (synchronized-worlds:
`tools/build_dossiers.py`), use it; it calls echada and writes the manifest:

```bash
python3 tools/build_dossiers.py samples --provider elevenlabs --dry-run [NAME ...]   # total credit cost, spends nothing
python3 tools/build_dossiers.py samples --provider elevenlabs [NAME ...]             # render + register in manifest.json
```

By hand, one file at a time (read the cost back to the person first; `--json`
gives what the manifest needs: path, provider, model, voiceId, text, instruct,
variant, creditsUsed):

```bash
"$E" sample CHARACTER --provider elevenlabs --variant whisper --text "<line>" --dry-run --project PROJECT.md
"$E" sample CHARACTER --provider elevenlabs --variant whisper --text "<line>" --json --project PROJECT.md
# designed voice only: export the picked design preview, no API call, 0 credits
"$E" sample CHARACTER --provider elevenlabs --from-design-preview --json --project PROJECT.md
```

`--dry-run` never calls ElevenLabs. Default model is `eleven_v4`
(`--elevenlabs-model`); `--instruct` (default: the variant name) becomes an
audio tag. `0.6b` entries stay VoxAlta-only. Only render when the person asked
for ElevenLabs samples: it spends credits (about 1 per character).

### Slots and credits (check before designing)

- **Slots.** The current plan allows **30** designed voices, **shared across
  all projects**. Free slots = `voice_limit − voice_slots_used`. Check the
  free count before designing; `design` refuses to run when the designs
  exceed it, and prints the shortfall. Never design more than the free slots.
  Fixes, cheapest first: use `voices assign` for minor roles, leave minor
  roles on VoxAlta, or delete unused voices.
- **Don't design a character twice.** A second design spends a second slot
  until the old voice is deleted.
- **Credits.** Every design call costs credits, and `design` prints an
  estimated cost first; read it back to the person before step 1 on a large
  batch. Renders cost about 1 credit per character of text.
- A prompt ElevenLabs rejects (a minor, a real person) is a permanent error
  naming the character; the run moves on. Rewrite that `voicePrompt`; do not
  retry the same text.

## Gotchas

- **`PROJECT.md` needs the full project header** — a cast-only file is rejected
  with `Error: Missing required field: author`. Required keys:
  `type, title, author, created, description, episodes, genre, episodesDir,
  audioDir, filePattern, exportFormat`. Real podcasts/* projects have them.
  `PROJECT.md` is required even in CAST.md mode (project config lives there).
- **`CAST.md` needs `type: cast` AND a `cast:` array** in its front matter to
  be accepted — a `type:`-only file is not a valid roster.
- **`voicePrompt` (preferred) and `voiceDescription` (legacy) are interchangeable**
  on input; both decode to the same field (`podcasts/meditations` uses the legacy
  key). Write-back normalizes to `voicePrompt`.
- **No voicePrompt ⇒ the character is silently skipped** by `echada` (shown as
  `(empty — will skip)` in the dry-run). The driver treats this as a hard STOP
  so you don't ship a project with un-voiced characters.
- **Phase A always loads VoiceDesign 1.7B** regardless of `--tts-model`; the
  flag only sets the *lock* model (the slug stored in the `.vox`). Both 1.7B and
  the selected base model must be on disk.
- **`echada cast` rewrites the cast roster** to fill in `voices.voxalta` paths
  — `CAST.md` on a capable binary, `PROJECT.md` on a legacy one. **Read the
  pointer; never assume a folder.** On 3.0 a new voice goes to
  `characters/<NAME>.dossier/voice/<NAME>.vox` (or beside its `manifest:`),
  an existing pointer is regenerated in place, and pre-3.0 binaries used
  `<project>/voices/<NAME>.vox`. Paths may contain spaces, so quote them. A
  capable binary never writes cast data into `PROJECT.md`; 2.0.0+ migrates
  a legacy `cast:` block out of it automatically (original kept as
  `PROJECT.md.bak`).
- **echada 3.0 never moves a voice silently.** An old `voices/X.vox` pointer
  stays where it is until `echada migrate voices --apply`. echada never
  writes `manifest.json`; the next SwiftDossier `refresh` or Personaje run
  adopts the new `.dossier/` folder.
- **Older `.vox` may be 1.7b-only** (e.g. confessions). Re-running the 0.6b pass
  upgrades them in place; no need to delete and regenerate.

## Troubleshooting

- **`Error: Missing required field: <x>`** — `PROJECT.md` lacks top-level
  project metadata. Add the required keys above; the cast block alone is invalid.
- **`echada ... could not be opened … Refusing to overwrite`** — an existing
  `.vox` is corrupt/unreadable. Re-run that character with `--force-regenerate`
  (both passes) to discard and rebuild it.
- **Model re-downloads / "not found in container"** — you're on the **unsigned**
  Homebrew `echada`. Use the signed binary (driver does this automatically):
  `cd ~/Projects/package-collection/pkg/SwiftEchada && make install && make codesign-cli`.
- **`CAST.md has no cast members`** (echada 3.0) — echada no longer
  discovers characters. Build the roster with `personaje cast-discover`, or
  add members by hand.
- **`✗ … isn't canonical` / `reparto canonicalize`** (echada 3.0) — run
  `reparto canonicalize` to fix the names in CAST.md, then re-run. A name
  with `/` or `:`, or one that starts with `.`, has to be renamed in the
  screenplay.
- **`✗ <pointer>: not generated (pointer doesn't resolve)`** — the roster names
  a `.vox` that isn't there. Check the path relative to CAST.md (spaces and
  case must match exactly).
- **`[SwiftAcervo] Warning: re-registering component '...Qwen3-TTS...'`** —
  harmless; base and voice-design variants share component names.
- **First run hangs** — a model is downloading into the shared container.
  Warm runs are ~13s/voice/model on 0.6b (so ~25s per voice for the two-pass).
