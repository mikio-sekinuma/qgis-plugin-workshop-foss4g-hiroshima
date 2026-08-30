#!/usr/bin/env python3
"""Find translation keys in the code and update i18n/<locale>.json.

Scans every `tr("...")` / `i18n.tr("...")` call and updates the JSON file:

  - key in code but not in JSON  -> added with an empty "" (to translate)
  - key in JSON but not in code  -> reported as "unused" (never removed)
  - existing translations        -> kept

Keys built from variables or f-strings can't be read from the code, so they are
only warned about.

Usage:
    python3 i18n/extract.py            # update i18n/en.json
    python3 i18n/extract.py --locale ja
"""

import argparse
import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Only runtime code is scanned (tests, deps and i18n itself are excluded).
EXCLUDE_DIRS = {".venv", ".git", ".claude", "tests", "i18n", "__pycache__"}


def _iter_py_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            if name.endswith(".py"):
                yield os.path.join(dirpath, name)


def _is_tr_call(node: ast.Call) -> bool:
    """True if the call is `tr(...)` or `i18n.tr(...)`."""
    func = node.func
    if isinstance(func, ast.Name):
        return func.id == "tr"
    if isinstance(func, ast.Attribute):
        return func.attr == "tr"
    return False


def collect(root: str):
    """Return the set of translation keys found, plus a list of warnings."""
    keys: set[str] = set()
    warnings: list[str] = []
    for path in _iter_py_files(root):
        with open(path, encoding="utf-8") as f:
            try:
                tree = ast.parse(f.read(), filename=path)
            except SyntaxError as e:
                warnings.append(f"{path}: parse error: {e}")
                continue
        rel = os.path.relpath(path, root)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and _is_tr_call(node) and node.args):
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                keys.add(first.value)
            else:
                warnings.append(
                    f"{rel}:{node.lineno}: non-literal argument to tr() (cannot extract)"
                )
    return keys, warnings


def update(locale: str, check: bool) -> int:
    keys, warnings = collect(ROOT)
    path = os.path.join(ROOT, "i18n", f"{locale}.json")
    existing = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            existing = json.load(f)

    # Keep existing translations, add new keys as "". Never delete old keys.
    merged = dict(existing)
    for k in keys:
        merged.setdefault(k, "")
    unused = sorted(set(existing) - keys)
    added = sorted(k for k in keys if k not in existing)

    # Only new keys require an update; unused keys alone don't fail --check.
    changed = merged != existing
    if check:
        if changed:
            print("i18n: update needed. Run `python3 i18n/extract.py`.")
        for k in added:
            print(f"  + new key (untranslated): {k!r}")
    else:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
        print(f"i18n: updated {path} ({len(merged)} keys, {len(added)} new)")

    for k in unused:
        print(f"  - unused (not in code): {k!r}")
    for w in warnings:
        print(f"  ! {w}")

    untranslated = [k for k in keys if not merged.get(k)]
    if untranslated:
        print(f"i18n: {len(untranslated)} untranslated keys")

    return 1 if (check and changed) else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--locale", default="en")
    p.add_argument(
        "--check", action="store_true", help="exit non-zero if an update is needed (CI)"
    )
    args = p.parse_args()
    return update(args.locale, args.check)


if __name__ == "__main__":
    sys.exit(main())
