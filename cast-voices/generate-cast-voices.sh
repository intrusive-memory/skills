#!/usr/bin/env bash
# generate-cast-voices.sh — the cast-voices driver.
#
# Turns the voice prompts in a project's cast roster into multi-model .vox
# voice identities, one per character. WHERE each .vox lives is echada's
# call, and the roster's `voices.voxalta` pointer is the authority: this
# script never assumes a folder, it reads the pointers back after generation.
#   echada >= 3.0.0 (EC-23): beside the member's manifest
#     (<bundle>/voice/<NAME>.vox), else the existing voxalta path (regenerated
#     in place), else characters/<NAME>.dossier/voice/<NAME>.vox. File names
#     are the exact canonical name, spaces kept (THE PRACTITIONER.vox).
#   echada <= 2.x: <project>/voices/<NAME>.vox (spaces -> underscores).
# Pointers are relative to the roster file's directory. Old `voices/X.vox`
# pointers keep resolving, so unmigrated projects still work.
#
# CAST SOURCE (probed at runtime, per OQ-5): echada >= 1.0.0 keeps the cast
# in a standalone CAST.md beside PROJECT.md (SwiftReparto schema); older
# binaries (<= 0.17.0, incl. the signed one embedded in shipped
# Produciesta.app) keep it in PROJECT.md's cast: front matter. We probe the
# major version, falling back to the SUBCOMMANDS list (3.0 adds `migrate` and
# `sample`), and pick the roster file accordingly. echada 1.x seeds CAST.md
# from a legacy cast: block and leaves PROJECT.md alone; echada >= 2.0.0
# MIGRATES it: roster -> CAST.md, original -> PROJECT.md.bak, cast: block
# removed. A Produciesta that still reads cast from PROJECT.md then finds no
# voices for that project.
#
# ROSTER: echada >= 3.0.0 does not discover characters. CAST.md comes from
# `personaje cast-discover` (SwiftPersonaje); an empty roster is a STOP here.
#
# WHY TWO PASSES: a .vox (see ../vox-format) is a ZIP that namespaces engine
# embeddings by model slug — embeddings/qwen3-tts/1.7b/ AND .../0.6b/ coexist
# in ONE file. echada writes the slug for whichever --tts-model it ran with.
# So we run `echada cast` twice (1.7b then 0.6b) pointing at the SAME files;
# the second pass OPENS the existing .vox and APPENDS its slug. The result is
# a single .vox per character carrying both StoredModelReference embeddings.
#
#   NEVER pass --force-regenerate to add a model — it DISCARDS the existing
#   file, destroying the slug from the first pass. Omitting it makes echada
#   merge (and skip any character that already has the requested variant).
#
# WHY THE SIGNED BINARY: only the App-Group-entitled echada
# (group.intrusive-memory.models) reuses models already downloaded into the
# shared container. The Homebrew echada is unsigned and would re-download
# (or fail to find) the StoredModelReferences. We resolve the signed one.
#
# Usage:  generate-cast-voices.sh [PROJECT_DIR]   # default: .
#         ECHADA=/path/to/signed/echada generate-cast-voices.sh ~/Projects/podcasts/x
#         CAST_NAME=MyCast.md generate-cast-voices.sh dir   # roster filename override
#                                                           # (capable echada only; ignored on legacy)
set -euo pipefail

PROJECT_DIR="${1:-.}"
PROJECT_MD="$PROJECT_DIR/PROJECT.md"
CAST_MD="$PROJECT_DIR/${CAST_NAME:-CAST.md}"   # CAST_NAME env overrides the roster filename (--cast)
MODELS=(1.7b 0.6b)                 # both variants, in this order

# ── Resolve the SIGNED echada (app-group entitled). ───────────────────────
resolve_echada() {
  if [[ -n "${ECHADA:-}" && -x "$ECHADA" ]]; then echo "$ECHADA"; return; fi
  local signed
  for signed in "$HOME/Projects/package-collection/pkg/SwiftEchada/bin/echada" \
                "$HOME/Projects/SwiftEchada/bin/echada"; do
    if [[ -x "$signed" ]] && codesign -d --entitlements - "$signed" 2>/dev/null \
         | grep -q "group.intrusive-memory.models"; then echo "$signed"; return; fi
  done
  command -v echada >/dev/null && { echo "echada"; return; }
  echo "";
}
ECHADA="$(resolve_echada)"
[[ -n "$ECHADA" ]] || { echo "FAIL: no echada found. Build the signed CLI: (cd ~/Projects/package-collection/pkg/SwiftEchada && make install && make codesign-cli)"; exit 1; }
if ! codesign -d --entitlements - "$ECHADA" 2>/dev/null | grep -q "group.intrusive-memory.models"; then
  echo "WARN: '$ECHADA' is NOT app-group signed — it may re-download models instead of reusing the shared container."
  echo "      Prefer the signed binary: (cd ~/Projects/package-collection/pkg/SwiftEchada && make install && make codesign-cli)"
fi
echo "echada: $ECHADA  ($("$ECHADA" --version | head -n1))"

# ── Capability probe (OQ-5): which roster, and which voice layout? ────────
# Major version first. If it doesn't parse, fall back to the verbs in the
# SUBCOMMANDS list: `migrate`/`sample` mean 3.0 (and so CAST.md-capable).
# Don't probe for `verify`: only 1.x had it (2.0.0 removed it), so it says
# nothing about 2.x or 3.x.
#   NOTE: do NOT probe with `echada migrate --help` — ArgumentParser prints
#   root help and exits 0 whenever --help is present, even for verbs the
#   binary does not have, so that probe false-positives on old binaries.
#   Read only the SUBCOMMANDS section of `echada --help` (discussion text
#   above it can wrap onto a line that starts with any word).
ECHADA_MAJOR="$("$ECHADA" --version 2>/dev/null | head -n1 | grep -oE '^[0-9]+' || true)"
ECHADA_VERBS="$("$ECHADA" --help 2>/dev/null \
  | awk '/^SUBCOMMANDS:/ {f = 1; next} f && /^[^[:space:]]/ {f = 0} f && NF {print $1}' || true)"
has_verb() { grep -qxF "$1" <<<"$ECHADA_VERBS"; }
ECHADA_V3=0
if [ "${ECHADA_MAJOR:-0}" -ge 3 ] || has_verb migrate || has_verb sample; then ECHADA_V3=1; fi
if [ "${ECHADA_MAJOR:-0}" -ge 1 ] || [ $ECHADA_V3 -eq 1 ]; then
  CAST_CAPABLE=1
  CAST_FILE="$CAST_MD"
  echo "cast source: $(basename "$CAST_FILE") (CAST.md-capable echada)"
else
  CAST_CAPABLE=0
  CAST_FILE="$PROJECT_MD"
  echo "cast source: PROJECT.md cast: (legacy echada < 1.0.0)"
fi
if [ $ECHADA_V3 -eq 1 ]; then
  echo "voice layout: echada 3.0 (character records; voices.voxalta is the pointer)"
else
  echo "voice layout: pre-3.0 (voices/<NAME>.vox)"
fi

# ── Precondition 1: PROJECT.md must exist (project config in BOTH modes). ─
[[ -f "$PROJECT_MD" ]] || { echo "STOP: no $PROJECT_MD. Project config (and, on legacy echada, the cast list) is required before generation."; exit 2; }

# --cast is only passed on a capable binary, and only for a non-default name.
CAST_ARGS=()
if [[ $CAST_CAPABLE -eq 1 && -n "${CAST_NAME:-}" ]]; then CAST_ARGS=(--cast "$CAST_NAME"); fi

# ── Precondition 2: a roster, and every cast member has a voicePrompt. ────
# `echada cast --dry-run` ENSURES the roster with zero inference: on a
# CAST.md-capable echada, CAST.md is created beside PROJECT.md, migrated from
# a legacy cast: block when present. On 2.x+ it then stops before the model
# stages, so it prints no prompts; `generate vox --dry-run` does, marking a
# member with no voicePrompt "(empty — will skip)". On 3.0 it also prints
# each member's destination, or "✗ <reason>" when the name can't be placed
# (not canonical, invalid, or a case clash with an existing folder).
echo "── resolving cast (dry-run) ──"
DRY="$("$ECHADA" cast --project "$PROJECT_MD" ${CAST_ARGS[@]+"${CAST_ARGS[@]}"} --dry-run --verbose 2>&1 | grep -vE 're-registering' || true)"
if [ "${ECHADA_MAJOR:-0}" -ge 2 ] || [ $ECHADA_V3 -eq 1 ]; then
  DRY+=$'\n'"$("$ECHADA" generate vox --project "$PROJECT_MD" ${CAST_ARGS[@]+"${CAST_ARGS[@]}"} --dry-run --verbose 2>&1 | grep -vE 're-registering' || true)"
fi
echo "$DRY"
# Empty roster first: `generate vox` reports it as an `Error:` line too.
if grep -qE 'has no cast members|No cast members found' <<<"$DRY"; then
  echo "STOP: the cast roster is empty. echada 3.0 doesn't discover characters:"
  echo "      build CAST.md with \`personaje cast-discover\` (or by hand), then re-run."; exit 2; fi
if grep -qE '^Error:' <<<"$DRY"; then
  echo "STOP: the project did not parse (see error above)."; exit 2; fi
if grep -q 'will skip' <<<"$DRY"; then
  echo "STOP: one or more cast members have no voicePrompt. Add a voicePrompt to each before generating."; exit 2; fi
if grep -qE '^[[:space:]]+✗' <<<"$DRY"; then
  echo "STOP: echada can't place one or more voices (see ✗ above). A non-canonical name is"
  echo "      fixed with \`reparto canonicalize\`; an invalid one is renamed in the screenplay."; exit 2; fi

# ── Two-pass generation into the same files (merge, never force). ─────────
for m in "${MODELS[@]}"; do
  echo "── generating: --tts-model $m (merges into existing .vox) ──"
  "$ECHADA" cast --project "$PROJECT_MD" ${CAST_ARGS[@]+"${CAST_ARGS[@]}"} --tts-model "$m" --verbose 2>&1 \
    | grep -vE 're-registering|AdaptiveRepPenalty' | grep -E 'Generating voice|Generated:|Skipped:|Written|Error|✗'
done

# ── Read the cast's .vox pointers back from the roster. ───────────────────
# After generation, echada has written a voices.voxalta pointer for every
# cast member — into CAST.md on a capable binary, into PROJECT.md on a legacy
# one ($CAST_FILE, chosen by the probe above). Those pointers ARE the cast's
# voices, wherever they live (dossier voice/ folder, legacy voices/, or a
# shared folder outside the project).
[[ -f "$CAST_FILE" ]] || { echo "FAIL: cast roster $CAST_FILE does not exist after generation."; exit 1; }
CAST_DIR="$(dirname "$CAST_FILE")"
#   Only the YAML front matter is read. The value takes three shapes: the
#   legacy inline string (`voxalta: voices/X.vox`), the block list
#   SwiftReparto writes into CAST.md (`voxalta:` then `- path` lines), and a
#   flow list (`voxalta: [a.vox, b.vox]`). Paths keep their spaces and
#   punctuation; surrounding YAML quotes are removed ('' -> ' in single
#   quotes). Flow lists are split on commas, so a path containing a comma
#   must be in block form.
CAST_VOX=()
while IFS= read -r p; do [[ -n "$p" ]] && CAST_VOX+=("$p"); done \
  < <(awk -v sq="'" '
        function emit(v,   n) {
          sub(/^[[:space:]]+/, "", v); sub(/[[:space:]]+$/, "", v)
          n = length(v)
          if (n >= 2 && substr(v, 1, 1) == "\"" && substr(v, n, 1) == "\"") {
            v = substr(v, 2, n - 2); gsub(/\\"/, "\"", v)
          } else if (n >= 2 && substr(v, 1, 1) == sq && substr(v, n, 1) == sq) {
            v = substr(v, 2, n - 2); gsub(sq sq, sq, v)
          } else {
            sub(/[[:space:]]+#.*$/, "", v)
          }
          sub(/^\.\//, "", v)
          if (v ~ /\.vox$/) print v
        }
        NR == 1 { if ($0 ~ /^---[[:space:]]*$/) next; else exit }
        /^---[[:space:]]*$/ { exit }
        /^[[:space:]]*voxalta:/ {
          inlist = 0
          v = $0; sub(/^[[:space:]]*voxalta:[[:space:]]*/, "", v)
          if (v ~ /^\[/) {
            sub(/^\[/, "", v); sub(/\][[:space:]]*$/, "", v)
            n = split(v, parts, ","); for (i = 1; i <= n; i++) emit(parts[i])
          } else if (v ~ /^[[:space:]]*(#.*)?$/) {
            inlist = 1
          } else {
            emit(v)
          }
          next
        }
        inlist && /^[[:space:]]*-[[:space:]]/ {
          v = $0; sub(/^[[:space:]]*-[[:space:]]*/, "", v); emit(v)
          next
        }
        { inlist = 0 }
      ' "$CAST_FILE")
[[ ${#CAST_VOX[@]} -gt 0 ]] || { echo "FAIL: no cast voices found in $CAST_FILE (no voxalta paths)."; exit 1; }
resolve_vox() { case "$1" in /*) echo "$1" ;; *) echo "$CAST_DIR/$1" ;; esac; }
is_cast() { local n="$1" c; for c in "${CAST_VOX[@]}"; do [[ "$c" == "$n" ]] && return 0; done; return 1; }

# ── Report a legacy voices/ folder (never moved or deleted here). ─────────
# Files in <project>/voices/ that no pointer names are strays (old audition
# or test files, or leftovers). Pointers that still name voices/ are the
# pre-3.0 layout. `echada migrate voices` (3.0) plans the move into the
# character records and lists unclaimed voices/ files in its dry run.
shopt -s nullglob
legacy_ptrs=0; unclaimed=0
for p in "${CAST_VOX[@]}"; do [[ "$p" == voices/* ]] && legacy_ptrs=$((legacy_ptrs + 1)); done
for vox in "$PROJECT_DIR"/voices/*.vox; do
  b="$(basename "$vox")"
  is_cast "voices/$b" && continue
  unclaimed=$((unclaimed + 1))
  if git -C "$PROJECT_DIR" check-ignore -q "$vox" 2>/dev/null; then
    echo "  • unclaimed (gitignored scratch): voices/$b"
  else
    echo "  • unclaimed (no cast pointer): voices/$b"
  fi
done
if [[ $legacy_ptrs -gt 0 || $unclaimed -gt 0 ]]; then
  if [ $ECHADA_V3 -eq 1 ]; then
    echo "  hint: legacy voices/ layout ($legacy_ptrs pointer(s), $unclaimed unclaimed file(s))."
    echo "        Run \`echada migrate voices --project \"$PROJECT_MD\"\` to see the plan (dry run),"
    echo "        then add --apply. Unclaimed files aren't moved; archive or delete them by hand."
  elif [[ $unclaimed -gt 0 ]]; then
    echo "  hint: $unclaimed unclaimed file(s) in voices/; archive or delete them by hand."
  fi
fi

# ── Verify each CAST .vox carries BOTH model slugs. ──────────────────────
echo "── verifying multi-model .vox files ──"
fail=0
for p in "${CAST_VOX[@]}"; do
  vox="$(resolve_vox "$p")"
  if [[ ! -f "$vox" ]]; then echo "  ✗ $p: not generated (pointer doesn't resolve)"; fail=1; continue; fi
  have=""; miss=0
  for slug in "${MODELS[@]}"; do
    if unzip -Z1 "$vox" 2>/dev/null | grep -q "embeddings/qwen3-tts/$slug/clone-prompt.bin"; then
      have+="$slug "
    else
      echo "  ✗ $p: missing $slug"; fail=1; miss=1
    fi
  done
  [[ $miss -eq 0 ]] && echo "  ✓ $p: [$have]"
done
[[ $fail -eq 0 ]] || { echo "FAIL: some voices are missing a model slug."; exit 1; }
echo "DONE: all voices carry [${MODELS[*]}]."
