"""Classify Cylc S014 diagnostic line numbers in simple, untemplated workflows."""

import argparse
import json
import pathlib
import re
import sys

_HEADER = re.compile(r"^(\[+)([^\[\]]+)(\]+)\s*(?:#.*)?$")
_TRIPLE = re.compile(r"^([^=]+?)\s*=\s*(\x27{3}|\x22{3})(.*)$")
_SCRIPT_KEYS = {
    "script", "init-script", "env-script", "pre-script", "post-script",
    "err-script", "exit-script"
}
_TEMPLATE = re.compile(r"^\s*#!(?:jinja2|empy)|^\s*%include\b|\{\{|\{%|\{#", re.I | re.M)


def scopes(text):
    """Return conservative scope labels for 1-based raw source lines."""
    lines = re.split(r"\r\n|\r|\n", text)
    if lines[-1] == "":
        lines.pop()
    if _TEMPLATE.search(text):
        return ["template_or_include"] * len(lines)
    stack = []
    quote = None
    script = False
    result = []
    for raw in lines:
        line = raw.strip()
        if quote:
            if quote in line:
                quote = None
                result.append("unknown")
            else:
                result.append("multiline_runtime_script" if script else "other_multiline_value")
            continue
        if line.endswith("\\") and not line.startswith("#"):
            # Raw continuation lines can alter section boundaries.
            return ["unknown_continuation"] * len(lines)
        if line.startswith("#") or not line:
            result.append("unknown")
            continue
        match = _HEADER.fullmatch(line)
        if match:
            opening, name, closing = match.groups()
            level = len(opening)
            if level != len(closing) or level > len(stack) + 1:
                stack = []
            else:
                stack[level - 1:] = [name.strip()]
            result.append("unknown")
            continue
        if line.startswith("["):
            # Unknown section syntax means we cannot rely on the previous scope.
            stack = []
        match = _TRIPLE.match(line)
        if match:
            key, delimiter, tail = match.groups()
            if delimiter not in tail:
                quote = delimiter
                script = len(stack) == 2 and stack[0] == "runtime" and key.strip() in _SCRIPT_KEYS
            result.append("unknown")
            continue
        if len(stack) == 3 and stack[0] == "runtime" and stack[2] == "directives":
            result.append("runtime_directives")
        else:
            result.append("unknown")
    if quote is not None:
        raise ValueError("unterminated multiline value")
    return result


def audit(text, numbers):
    labels = scopes(text)
    findings = []
    for number in numbers:
        if type(number) is not int or not 1 <= number <= len(labels):
            raise ValueError("line number outside source")
        findings.append({"line": number, "scope": labels[number - 1]})
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", help="UTF-8 flow.cylc (raw, not rendered)")
    parser.add_argument("lines", nargs="+", type=int, help="line numbers reported by S014 for this file")
    args = parser.parse_args(argv)
    try:
        text = pathlib.Path(args.workflow).read_text(encoding="utf-8-sig")
        print(json.dumps(audit(text, args.lines), indent=2))
    except (ValueError, UnicodeError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
