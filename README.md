# CodexForCodex

CodexForCodex is a Windows-first session manager for Codex CLI and the Codex app-server.

It adds a lightweight workspace layer on top of Codex threads so a project can track its own named sessions, cache thread discovery results, and switch between sessions without storing sensitive thread content in the repository.

## What It Does

- Initializes workspace metadata under `.cfc/`
- Tracks CFC sessions in a global registry under `%LOCALAPPDATA%\\cfc\\sessions.json`
- Lists tracked sessions for the current workspace with optional cross-workspace view
- Lists indexed rollout threads and caches their indexes for later reuse
- Creates a new session from:
  - a fresh Codex thread
  - an explicit thread id
  - a cached thread index from `cfc list -t`
- Clones an existing session by forking its thread and copying its session-local runtime workspace
- Stores the active session id per workspace
- Creates a dedicated per-session workspace under `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/`
- Removes tracked sessions and their associated rollout file path when requested
- Finds stale indexed records and orphan rollout files with `cfc gc`
- Shows detailed info for the active session or a named session

## Current CLI

```powershell
cfc init
cfc fetch
cfc fetch --full
cfc gc
cfc gc --apply
cfc prune
cfc list
cfc list -t
cfc list -a
cfc list --refresh
cfc status
cfc status -a
cfc status --refresh
cfc info
cfc info <session_name>
cfc add <session_name>
cfc add <session_name> <thread_id>
cfc add <session_name> --idx 0
cfc clone <source_session_or_thread_id> <new_session_name>
cfc checkout <session_name>
cfc checkout <thread_id>
cfc checkout <session_name> --profile local_model_fast
cfc remove <session_name>
cfc remove <session_name> --force
cfc resume <thread_id> "<prompt>"
cfc template mark <session_name_or_thread_id>
cfc template unmark <session_name_or_thread_id>
cfc worker spawn <template_session> [--name <worker_name>]
cfc worker list [--template <template_session>]
cfc worker exec [-v|--verbose] <worker_session> "<prompt>"
cfc worker reset <worker_session>
cfc worker cleanup <worker_session>
cfc system_prompt init
cfc system_prompt clear
cfc system_prompt clone C:\path\to\AGENTS-template.md
cfc system_format init
cfc system_format clone C:\path\to\system_format.toml
cfc system_format apply
cfc system_format apply --reset
cfc system_format --mode auto
cfc system_format --mode manual
cfc exec "<prompt>"
```

## Session Model

- A `session` is a CFC-managed wrapper around a Codex thread
- Session metadata is stored in the global registry, not inferred from thread names
- Workspace-local state only stores the currently selected session id and thread-list cache
- `cfc list` prints the compact one-line session summary
- `cfc status` prints the older detailed multi-line session view
- `cfc list -t` reads Codex app-server threads for the current workspace and excludes already tracked thread ids

## Storage Layout

Workspace-local files:

- `.cfc/workspace.json`
- `.cfc/cache/thread_list.json`

Global user data:

- `%LOCALAPPDATA%\\cfc\\state.json`
- `%LOCALAPPDATA%\\cfc\\workspaces\\<workspace_hash>\\<thread_id>.json`

Per-session runtime workspaces:

- `%USERPROFILE%\\.cfc\\<workspace_hash>\\<session_name-or-thread_id>\\session.json`

## Development Entry Points

- Python CLI entry: `py -m cfc.cli.main`
- Local Windows launcher: `.\cfc.cmd`

## Implementation Notes

- Rollout discovery comes from `%USERPROFILE%\\.codex\\sessions\\**\\rollout-*.jsonl`
- `cfc fetch --full` ignores the saved search cursor and rescans all rollout files
- Thread lifecycle actions and live status checks are handled through the Codex app-server client when available
- Session registry writes are JSON-based and intentionally minimal
- `cfc list` avoids app-server refresh by default for better speed; use `--refresh` when live thread status is needed
- `cfc status` keeps the older expanded session view for workspace, runtime, and path details
- Thread index caching is 0-based and scoped to the current workspace
- `cfc gc` is dry-run by default; use `--apply` to remove candidates
- `cfc checkout` initializes per-session runtime metadata including profile, output schema path, and additional exec options
- `cfc checkout` also initializes `agents_mode=sync` for session-local `AGENTS.md` behavior
- `cfc resume` resolves an indexed thread in the current workspace, initializes runtime metadata on first use, and runs the same Codex resume flow without changing the active session
- `cfc system_prompt init` and `cfc system_prompt clone` switch `agents_mode` to `manual`
- `cfc system_prompt clear` deletes `AGENTS.md` and switches `agents_mode` back to `sync`
- `cfc template mark` turns an existing session into a reusable template without changing its thread
- `cfc worker spawn` forks a template thread and clones its session workspace/runtime settings into a worker session
- `cfc worker exec` refreshes `AGENTS.md`, `system_format.toml`, and runtime settings from the template immediately before running
- `cfc worker reset` trims the worker rollout back to a single `session_meta` line and returns the worker to `idle`
- `cfc worker cleanup` removes the worker rollout, worker workspace, and indexed worker record
- `cfc system_format apply --reset` rewrites the first rollout line and removes all later rollout log lines
- `cfc exec` resumes the active thread inside the per-session workspace, syncs the nearest `AGENTS.md` from the thread workspace ancestry when `agents_mode=sync`, and adds the original workdirectory with `--add-dir`

## Project Structure

```text
cfc/
  cli/
    commands/
  core/
  utils/
```

Key areas:

- `cfc/cli/` command parsing and command handlers
- `cfc/core/` workspace metadata, session registry, app-server integration, Codex integration helpers
- `cfc/utils/` JSON, filesystem, output, and validation helpers

## Status

The repository currently contains the working CFC Python CLI skeleton and session-management flow described above. The README intentionally documents only the implemented code and avoids local machine data, secrets, and user-specific runtime artifacts.

## TODO

- Codex 금지 모드: 테스트 시 무료 API만 쓰도록 강제하는 모드 추가
- Codex 제어 우선순위: 현재 session -> 현재 workspace -> global
