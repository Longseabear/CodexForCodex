# AGENTS.md

## Purpose

This repository implements **Codex for Codex (CFC)**, a Windows-first session manager for Codex CLI and Codex app-server.

CFC manages two different resource types:

- **Codex thread**: a native Codex resource owned by app-server
- **CFC session**: a CFC-owned wrapper that points at a Codex thread

The source of truth for sessions is **not** thread naming.  
The source of truth is a **global session registry** stored in app-local cache.

---

## Core model

### Thread

A Codex-native thread returned by app-server.

### Session

A CFC-managed wrapper around a Codex thread.

A session stores at minimum:

- `session_id`
- `session_name`
- `thread_id`
- `cwd`
- `workspace_hash`
- `created_at`
- optional `path`
- optional `source_thread_id`

Sessions are tracked in a global registry, not inferred from thread names.

### Workspace

The current working directory where CFC is initialized.

Each workspace has:

- local metadata under `.cfc/`
- its own `workspace_hash`
- its own active session pointer
- its own local thread-list cache

### Active session

The current workspace's selected session id.

When `cfc add <session_name>` is called without a source thread,
CFC creates a brand new Codex thread and registers it as a session.

---

## Storage layout

### Local workspace metadata

```text
.cfc/
  workspace.json
  cache/
    thread_list.json
```

### Global session registry

Windows default location:

```text
%LOCALAPPDATA%\cfc\sessions.json
```

The global registry is the authoritative store for session existence and ownership.

---

## CLI model

The intended command set is:

```bash
cfc init
cfc list
cfc list --all
cfc list -t
cfc add <session_name>
cfc add <session_name> <thread_id>
cfc add <session_name> --idx <n>
cfc checkout <session_name>
cfc remove <session_name>
cfc llm set <provider/model>
cfc llm list
cfc exec "<prompt or command>"
```

Deprecated commands:

```bash
cfc fork
```

They should fail clearly.

---

## Command behavior

### `cfc init`

Initialize local workspace metadata.

Expected behavior:

- create `.cfc/`
- create `.cfc/workspace.json`
- create `.cfc/cache/`
- ensure the global session registry exists

### `cfc list`

List sessions for the current workspace.

Implementation rule:

- read the global session registry
- filter by current `workspace_hash`
- compare with local `active_session_id`
- optionally enrich with current thread status from app-server

### `cfc list --all`

List all sessions from the global registry across all workspaces.

### `cfc list -t`

List non-session Codex threads for the current workspace.

Implementation rule:

- query app-server for workspace threads
- exclude threads whose `thread_id` is already tracked by a session in this workspace
- assign **0-based indices**
- write results to `.cfc/cache/thread_list.json`

### `cfc add <session_name>`

Create a new session by starting a brand new Codex thread.

### `cfc add <session_name> <thread_id>`

Create a new session by forking the specified thread id.

### `cfc add <session_name> --idx <n>`

Create a new session by resolving a thread id from the latest cached `cfc list -t` result.

### `cfc checkout <session_name>`

Set the active session for the current workspace.

Implementation rule:

- resolve the session from the global registry using current `workspace_hash`
- store only the selected `session_id` in local workspace metadata

### `cfc exec "<prompt or command>"`

Run `codex exec` from the current workspace.

Implementation rule:

- read Codex global config from `~/.codex/config.toml`
- read workspace config from `.codex/config.toml` if present
- extract only `profile`
- inject the effective profile through `codex exec -c profile="..."`
- if no profile is configured, run `codex exec` without profile override

---

## Session identifiers

Session ids are generated as:

```text
{workspace_hash}\{random_hash}
```

Example:

```text
cff4cc\8f12ab
```

The `workspace_hash` is derived from the absolute workspace path.

---

## Architectural rules

- session discovery must not depend on thread names
- local workspace files are not the source of truth for session existence
- global registry drives session ownership and workspace grouping
- app-server is used to inspect and fork threads
- Codex profile selection comes from Codex config, not from CFC-owned LLM settings
- thread list caching remains workspace-local
- all path handling must remain Windows-safe

---

## Validation expectations

At minimum, changes should be validated against:

- `cfc init` creating `.cfc/` instead of `.c2c/`
- creating the global registry under `%LOCALAPPDATA%\cfc`
- listing workspace-local sessions from the global registry
- listing all sessions with `--all`
- listing non-session threads with `-t`
- excluding already-tracked session thread ids from thread list
- creating sessions from:
  - active session
  - explicit thread id
  - cached thread index
- failing on duplicate session name in the same workspace
- failing on missing active session / invalid cached index

---

## Summary

CFC treats **sessions as global registry entries that wrap Codex threads**.

The first implementation should optimize for:

- safe distinction between threads and sessions
- workspace-local behavior backed by a global registry
- small local metadata under `.cfc/`
- predictable session creation through `cfc add`
