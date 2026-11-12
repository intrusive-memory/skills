#!/usr/bin/env bash
# cast-voices smoke — proves the toolchain end-to-end without a real project.
#
# Builds a throwaway PROJECT.md and runs the real driver
# (generate-cast-voices.sh), which resolves the SIGNED echada, probes it
# (major version, falling back to the 3.0 `migrate`/`sample` verbs;
# CAST.md-capable >= 1.0.0 vs legacy PROJECT.md cast:), runs the two-pass
# (1.7b + 0.6b) merge, reads every voices.voxalta pointer back from the
# roster, and asserts each pointed-at .vox carries both model slugs. This is
# the exact path used to author the skill.
#
# The seed project deliberately keeps its cast in PROJECT.md's legacy cast:
# block — a CAST.md-capable echada seeds (1.x) or migrates (>= 2.0.0) CAST.md
# from it automatically, so the same fixture exercises BOTH capability
# branches. Two members cover both voice layouts:
#   NARRATOR         already points at voices/NARRATOR.vox, so 3.0
#                    regenerates it in place (EC-23 rule 2) and older
#                    binaries write it there by convention.
#   THE PRACTITIONER has no pointer and a space in its name: 3.0 writes
#                    characters/THE PRACTITIONER.dossier/voice/THE PRACTITIONER.vox
#                    (rule 3); 2.x writes voices/THE_PRACTITIONER.vox. Either
#                    way the driver must find it through the pointer.
#
# Usage:  bash smoke.sh        # full two-pass generation, two voices (~50s warm)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d -t cast-voices-smoke)"
trap 'rm -rf "$WORK"' EXIT

cat > "$WORK/PROJECT.md" <<'EOF'
---
type: project
title: Cast Voices Smoke
author: Tom Stovall
created: 2026-01-01T00:00:00Z
description: "Throwaway project exercising the two-pass voice generator."
episodes: 1
genre: Education
tags: [test]
episodesDir: episodes
audioDir: audio
filePattern: ["*.fountain"]
exportFormat: m4a
cast:
  - character: NARRATOR
    voicePrompt: "Warm, measured male documentary narrator. Calm baritone, unhurried."
    voices:
      voxalta: voices/NARRATOR.vox
  - character: THE PRACTITIONER
    voicePrompt: "Dry, precise woman in her fifties. Low alto, clipped consonants, no warmth wasted."
---
EOF

bash "$HERE/generate-cast-voices.sh" "$WORK"
echo "SMOKE PASS"
