#!/usr/bin/env bash
#
# find-vinetas-cli.sh — resolve the SIGNED, app-group-entitled VinetasCLI binary.
#
# The shared model cache lives in the macOS App Group container
# `group.intrusive-memory.models`. Only a binary code-signed with that
# entitlement resolves it the way the GUI app does. This script returns ONLY
# such a binary (prints its absolute path to stdout) and refuses anything that
# is unsigned, invalid, or missing the entitlement — so an agent can never
# accidentally drive an unsigned build that can't see the models.
#
# Resolution order (first valid wins):
#   1. $VINETAS_CLI            — explicit override
#   2. /Applications/Vinetas.app  — installed, distribution-signed (preferred)
#   3. Canonical DerivedData build (Release then Debug), skipping git worktrees
#
# Exit 0 + path on success; exit 1 + remediation on failure.
set -euo pipefail

verify() {
  local bin="${1:-}"
  [ -n "$bin" ] && [ -x "$bin" ] || return 1
  # Must be a valid code signature...
  codesign --verify "$bin" >/dev/null 2>&1 || return 1
  # ...that actually carries the App Group entitlement (the whole point).
  codesign -d --entitlements - "$bin" 2>/dev/null | tr -d '\0' \
    | grep -q "com.apple.security.application-groups" || return 1
  return 0
}

# 1. Explicit override
if [ -n "${VINETAS_CLI:-}" ] && verify "${VINETAS_CLI:-}"; then
  echo "$VINETAS_CLI"; exit 0
fi

# 2. Installed app — stable path, no DerivedData hash chasing
APP_CLI="/Applications/Vinetas.app/Contents/MacOS/VinetasCLI"
if verify "$APP_CLI"; then echo "$APP_CLI"; exit 0; fi

# 3. Canonical DerivedData build (never an agent worktree build — those omit the CLI target)
DD_BASE="$HOME/Library/Developer/Xcode/DerivedData"
if [ -d "$DD_BASE" ]; then
  for d in "$DD_BASE"/Vinetas-*; do
    [ -d "$d" ] || continue
    wp="$(/usr/bin/plutil -extract WorkspacePath raw "$d/info.plist" 2>/dev/null || true)"
    case "$wp" in
      */.claude/worktrees/*) continue ;;   # skip throwaway worktree builds
      *Vinetas.xcodeproj) ;;               # canonical project — ok
      *) continue ;;
    esac
    for cfg in Release Debug; do
      cand="$d/Build/Products/$cfg/Vinetas.app/Contents/MacOS/VinetasCLI"
      if verify "$cand"; then echo "$cand"; exit 0; fi
    done
  done
fi

cat >&2 <<'EOF'
ERROR: no signed VinetasCLI found.

The shared models are only reachable through a binary signed with the
`group.intrusive-memory.models` App Group entitlement. None was found.

Fix one of:
  • Install the app:  open the Vinetas repo and Run it once, or
                      `make -C ~/Projects/Vinetas release`
                      then copy/keep Vinetas.app in /Applications.
  • Point at a known-good binary:  export VINETAS_CLI=/path/to/VinetasCLI

NOTE: ../SwiftVinetas/bin/vinetas is NOT acceptable here — it is unsigned and
only reaches the cache by filesystem luck + an exported ACERVO_APP_GROUP_ID.
This skill deliberately requires the entitled, sandboxed binary.
EOF
exit 1
