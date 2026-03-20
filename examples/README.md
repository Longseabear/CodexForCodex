# Python examples

## `python_codex_exec.py`

Minimal example that calls the local `codex` CLI from Python with `subprocess`.

Run:

```bash
py examples/python_codex_exec.py
py examples/python_codex_exec.py "Explain the role of the src folder."
```

Notes:

- this expects `codex` to be installed and available on `PATH`
- it uses `codex exec` for a simple non-interactive request
- it includes `--skip-git-repo-check` so it also works in folders that are not Git repositories yet

## `example1.py` and `example2.py`

These two files show a simple "section" workflow:

1. `example1.py` creates a role section, asks Codex an initial question, and saves the first reply.
2. `example2.py` loads that saved section and asks a follow-up question using the prior conversation.

Run:

```bash
py examples/example1.py
py examples/example2.py
```
