# Python conventions

The rules for our Python code: the emulator and its tests ([src/emu](src/emu/)), the ROM's build
and table generators ([src/rom](src/rom/)), [src/tools/validate/vgaref.py](src/tools/validate/vgaref.py),
the return export ([return](return/)) and the skill scripts in `.claude/skills/`. Third-party files
under `standards/` and `datasheets/` are not ours and are not checked.

## Type hints

- Every function and method signature is annotated: each parameter (except `self` and `cls`) and
  the return type (`-> None` when nothing is returned).
- Local variables need a hint only where mypy cannot infer the type (an empty list or dict, a value
  that starts as None).
- A `# type: ignore` needs the error code and a reason next to it
  (`# type: ignore[attr-defined]  # unicorn constant set at runtime`); mypy reports one without a
  code, and one that is no longer needed.

## mypy

The code passes mypy with the settings in [pyproject.toml](pyproject.toml) (`[tool.mypy]`):

- `disallow_untyped_defs` and `disallow_incomplete_defs`: every signature typed in full.
- `check_untyped_defs`: the bodies are checked too.
- `warn_unused_ignores` and the `ignore-without-code` error code.
- unicorn and capstone ship no type information, so their imports are not checked
  (`ignore_missing_imports` for those two only).

This is not `--strict`: `Any` from untyped libraries is accepted, and there is no `warn_return_any`
or `no_implicit_reexport`.

## Function length

No function or method is longer than 120 lines, counted from its first decorator or `def` line to
its last line, docstring, comments and blank lines included.
[src/funclen.py](src/funclen.py) checks it. A longer function is split into helpers named after
what they do.

## Running the checks

```
python3 -m venv .venv
.venv/bin/pip install .[typecheck]
PATH=$PWD/.venv/bin:$PATH make typecheck
```

`make typecheck` runs mypy, then src/funclen.py. CI runs it in its `typecheck` job
([CI.md](CI.md)); an error fails the build like a failing test.
