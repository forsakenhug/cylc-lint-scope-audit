# Cylc Lint Scope Audit

A read-only, dependency-free Python 3.10+ helper for reviewing S014 warnings from `cylc lint` in a simple, untemplated workflow. It reports whether a specified source line is inside a triple-quoted runtime script, under a runtime task's `[[[directives]]]` section, inside another multiline value, or unknown.

S014 currently checks wall-clock-looking lines without considering where they occur ([cylc-flow #7639](https://github.com/cylc/cylc-flow/issues/7639)). A command argument such as `--times` in a runtime script can be mistaken for Slurm's `--time`.

## Use

Take the line numbers from S014 diagnostics for the same raw workflow file:

```sh
python cylc_lint_scope_audit.py flow.cylc 13 24
python -m unittest -v
```

Example output:

```json
[
  {"line": 13, "scope": "multiline_runtime_script"},
  {"line": 24, "scope": "runtime_directives"}
]
```

Use the scope as review evidence. A runtime-script result is a potential false positive, while a directives result warrants checking the scheduler's requirements. The tool does not decide whether a directive is valid or whether a warning is actionable. It never edits a workflow, suppresses diagnostics, runs shell commands, or changes job limits. Only line numbers and categories appear in normal output.

## Scope and limits

This is intentionally not a complete Cylc parser. It handles common section headers and triple-quoted values in raw UTF-8 files; does not render Jinja/EmPy or resolve includes, and reports unknown for files with those markers or external line continuations rather than guessing. Valid line numbering is 1-based, LF/CRLF/CR. It refuses unterminated multiline values and out-of-range positions. It assumes the supplied numbers refer to the exact raw file the linter reported, and does not inspect any external workflow or scheduler. Never use this to automatically drop or override warnings.

## Evidence

At [Cylc master revision 6cc05c03](https://github.com/cylc/cylc-flow/blob/6cc05c03d1e0d3df1b2bfb31dfe459d2524c1c19/cylc/flow/scripts/lint.py), a local isolated fixture on CPython 3.14.10 / Windows executed the actual inspected `lint`, `check_wallclock_directives`, `no_qa` and `get_index_str` functions, with the observed Slurm directive pattern and a small S014-only check dictionary. No scheduler, Cylc installation, or workflow commands were run.

The reported line-13 script case produced one S014 warning and was classified as `multiline_runtime_script`. Two further runtime-script fixtures (pre-script and section-like text inside a quoted script) also produced warnings and were classified correctly. A genuine directives fixture still reported S014 and was classified as `runtime_directives`; a different multiline value was separately identified. Clean and comment/noqa controls had zero warnings. This is a function-level check, not a full Cylc CLI execution or an upstream change.

Sixteen independent unit tests pass, including BOM, newline handling, section transitions, multiline delimiters, unknown template/include and continuation cases, and read-only output.

MIT.
