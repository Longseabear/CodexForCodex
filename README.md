# CodexForCodex

CodexForCodex is a Windows-first session manager for Codex CLI and the Codex app-server.

It adds a lightweight workspace layer on top of Codex threads so a project can track its own named sessions, cache thread discovery results, and switch between sessions without storing sensitive thread content in the repository.

## What It Does

- Initializes workspace metadata under `.cfc/`
- Tracks CFC sessions in a global registry under `%LOCALAPPDATA%\\cfc\\sessions.json`
- Lists tracked sessions for the current workspace with optional cross-workspace view
- Lists non-tracked Codex app-server threads and caches their indexes for later reuse
- Creates a new session from:
  - a fresh Codex thread
  - an explicit thread id
  - a cached thread index from `cfc list -t`
- Stores the active session id per workspace
- Removes tracked sessions and their associated rollout file path when requested
- Shows detailed info for the active session or a named session

## Current CLI

```powershell
cfc init
cfc list
cfc list --refresh
cfc list -a
cfc list -t
cfc info
cfc info <session_name>
cfc add <session_name>
cfc add <session_name> <thread_id>
cfc add <session_name> --idx 0
cfc checkout <session_name>
cfc remove <session_name>
cfc remove <session_name> --force
cfc exec "<prompt>"
```

## Session Model

- A `session` is a CFC-managed wrapper around a Codex thread
- Session metadata is stored in the global registry, not inferred from thread names
- Workspace-local state only stores the currently selected session id and thread-list cache
- `cfc list` reads the session registry
- `cfc list -t` reads Codex app-server threads for the current workspace and excludes already tracked thread ids

## Storage Layout

Workspace-local files:

- `.cfc/workspace.json`
- `.cfc/cache/thread_list.json`

Global user data:

- `%LOCALAPPDATA%\\cfc\\sessions.json`

## Development Entry Points

- Python CLI entry: `py -m cfc.cli.main`
- Local Windows launcher: `.\cfc.cmd`

## Implementation Notes

- Thread discovery and thread lifecycle actions are handled through the Codex app-server client
- Session registry writes are JSON-based and intentionally minimal
- `cfc list` avoids app-server refresh by default for better speed; use `--refresh` when live thread status is needed
- Thread index caching is 0-based and scoped to the current workspace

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
