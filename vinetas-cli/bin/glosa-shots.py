#!/usr/bin/env python3
"""Parse GLOSA `<shot>` directives out of a screenplay, fold the defaults
convention, and emit renderable shots — either as resolved JSON (one per line)
or as a NUL-delimited `vinetas generate` argument vector.

GLOSA-AV is the native storyboard language for Vinetas; see
reference/glosa-av.md. GlosaCore is *parse-and-carry* (it does not fold the
defaults), so this helper implements the folding the orchestrator owes:

  - A `<shot>` with an EMPTY/omitted `prompt` renders nothing; its other
    attributes become the active defaults for every subsequent shot.
  - A `<shot>` WITH a `prompt` renders a panel, inheriting each active default
    it does not set itself. A per-shot attribute wins wholesale (a shot's
    `negative` replaces the default negative; it does not append).

`id="…"` is not a GlosaCore field — it is carried here purely as a filename hint.

Usage:
  glosa-shots.py <screenplay.fountain>            # resolved shots, one JSON per line
  glosa-shots.py <screenplay.fountain> --jsonl    # (same; explicit)
  glosa-shots.py <screenplay.fountain> --dry-run  # human-readable resolved prompts
  glosa-shots.py --to-generate-args '<shot-json>' --output <path>
                                                  # NUL-delimited argv for `vinetas generate`
"""
import sys
import re
import json
import argparse

# `<shot>` attribute -> `generate` flag. `prompt` is the positional arg; `id`
# is a naming hint only (not passed to generate).
ATTR_FLAG = {
    "style": "--style",
    "model": "--model",
    "aspect": "--aspect",
    "width": "--width",
    "height": "--height",
    "steps": "--steps",
    "guidance": "--guidance",
    "seed": "--seed",
    "negative": "--negative",
    "lora": "--lora",
    "loraScale": "--lora-scale",
    "preview": "--preview",      # boolean flag
    "telemetry": "--telemetry",  # boolean flag
}
BOOL_ATTRS = {"preview", "telemetry"}
# Attributes that participate in defaults folding (everything except the
# per-shot identity/output fields).
FOLDABLE = set(ATTR_FLAG) | {"output"}

SHOT_RE = re.compile(r"<shot\b(.*?)/?>", re.DOTALL | re.IGNORECASE)
# Attribute name="value" — value may contain anything but a double quote.
ATTR_RE = re.compile(r'([A-Za-z_][\w-]*)\s*=\s*"([^"]*)"', re.DOTALL)


def parse_attrs(tag_body):
    attrs = {}
    for m in ATTR_RE.finditer(tag_body):
        attrs[m.group(1)] = m.group(2)
    return attrs


def resolve_shots(text):
    """Yield resolved (folded) shots in document order — only those that render
    (non-empty prompt)."""
    defaults = {}
    for m in SHOT_RE.finditer(text):
        attrs = parse_attrs(m.group(1))
        prompt = (attrs.get("prompt") or "").strip()
        if not prompt:
            # Defaults setter: each named foldable attribute updates the defaults.
            for k, v in attrs.items():
                if k in FOLDABLE:
                    defaults[k] = v
            continue
        # Renderable panel: start from active defaults, per-shot attrs win.
        resolved = dict(defaults)
        for k, v in attrs.items():
            if k in FOLDABLE:
                resolved[k] = v
        resolved["prompt"] = prompt
        resolved["id"] = attrs.get("id") or ""
        yield resolved


def to_generate_args(shot, output=None):
    """NUL-delimited argv for `vinetas generate` (subcommand-first)."""
    argv = ["generate", shot["prompt"]]
    for attr, flag in ATTR_FLAG.items():
        if attr not in shot:
            continue
        val = shot[attr]
        if attr in BOOL_ATTRS:
            if str(val).lower() in ("1", "true", "yes"):
                argv.append(flag)
            continue
        argv += [flag, str(val)]
    out = output or shot.get("output")
    if out:
        argv += ["--output", out]
    return argv


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("screenplay", nargs="?", help="Fountain/FDX file with <shot> notes")
    ap.add_argument("--jsonl", action="store_true", help="emit one resolved shot as JSON per line (default)")
    ap.add_argument("--dry-run", action="store_true", help="human-readable resolved prompts")
    ap.add_argument("--to-generate-args", metavar="SHOT_JSON",
                    help="convert a single resolved-shot JSON to a NUL-delimited generate argv")
    ap.add_argument("--output", help="output path to inject when using --to-generate-args")
    args = ap.parse_args()

    if args.to_generate_args is not None:
        shot = json.loads(args.to_generate_args)
        argv = to_generate_args(shot, output=args.output)
        sys.stdout.write("\0".join(argv))
        return

    if not args.screenplay:
        ap.error("screenplay path required (or use --to-generate-args)")
    with open(args.screenplay, "r", encoding="utf-8") as fh:
        text = fh.read()

    shots = list(resolve_shots(text))
    if args.dry_run:
        for i, s in enumerate(shots, 1):
            sid = s.get("id") or f"panel-{i:03d}"
            print(f"[{i:03d}] id={sid} aspect={s.get('aspect','-')} steps={s.get('steps','-')}")
            print(f"      prompt: {s['prompt'][:120]}{'…' if len(s['prompt'])>120 else ''}")
            if s.get("negative"):
                print(f"      negative: {s['negative'][:80]}{'…' if len(s['negative'])>80 else ''}")
        print(f"\n{len(shots)} renderable shot(s).", file=sys.stderr)
        return

    for s in shots:
        print(json.dumps(s, ensure_ascii=False))


if __name__ == "__main__":
    main()
