# AGENTS.md

## Purpose

This repository implements **Codex for Codex (CFC)**, a Windows-first session indexer and workspace helper for Codex CLI.

CFC treats Codex rollouts as the durable source of thread history and builds a lightweight local index on top of them.

---

## Core model

### Rollout thread

A Codex execution recorded under:

```text
~/.codex/sessions/.../rollout-*.jsonl
```

Each rollout may contain `session_meta` plus user-visible messages that CFC can index.

### CFC session

A CFC-managed wrapper around a rollout thread.

Stored metadata includes:

- `session_id`
- `session_name`
- `thread_id`
- `cwd`
- `workspace_hash`
- `created_at`
- optional `display_name`
- optional `preview`
- optional `updated_at`
- optional `path`
- optional `source_thread_id`
- optional `source`
- optional `model_provider`
- `session_kind` (`normal | template | worker`)
- optional `template_session_id`
- optional `worker_state` (`idle | leased | done | failed`)

### Workspace

The current working directory where CFC is initialized.

Each workspace has:

- local metadata under `.cfc/`
- its own `workspace_hash`
- its own active session pointer
- its own thread-list cache
- per-session runtime workspaces under `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/`

---

## Storage layout

### Local workspace metadata

```text
.cfc/
  workspace.json
  cache/
    thread_list.json
```

### Global CFC data

Windows default location:

```text
%LOCALAPPDATA%\cfc\
  state.json
  workspaces\
    <workspace_hash>\
      <thread_id>.json
```

`state.json` stores global fetch state such as `last_search_time`.

`workspaces/<workspace_hash>/<thread_id>.json` stores one indexed thread/session record per file.

### Codex rollout source

```text
%USERPROFILE%\.codex\sessions\
```

`cfc fetch` scans this tree directly.

---

## CLI model

The intended command set is:

```bash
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
cfc info <thread_id>
cfc add <session_name>
cfc add <session_name> <thread_id>
cfc add <session_name> --idx <n>
cfc clone <source_session_or_thread_id> <new_session_name>
cfc delete --idx <n>
cfc checkout <session_name>
cfc checkout <thread_id>
cfc checkout <session_name> --profile <profile_name>
cfc remove <session_name>
cfc profile --list
cfc exec [-v|--verbose] "<prompt or command>"
cfc resume [-v|--verbose] <thread_id> "<prompt or command>"
cfc template mark <session_name_or_thread_id>
cfc template unmark <session_name_or_thread_id>
cfc worker spawn <template_session> [--name <worker_name>]
cfc worker list [--template <template_session>]
cfc worker exec [-v|--verbose] <worker_session> "<prompt or command>"
cfc worker reset <worker_session>
cfc worker cleanup <worker_session>
cfc system_prompt --mode sync
cfc system_prompt --mode manual
cfc system_prompt init
cfc system_prompt clear
cfc system_prompt clone <path>
cfc system_format init
cfc system_format clear
cfc system_format clone <path>
cfc system_format apply
cfc system_format apply --reset
cfc system_format --mode auto
cfc system_format --mode manual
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
- do not create `.c2c/`

### `cfc fetch`

Index Codex rollout files into the global CFC store.

Implementation rule:

- read `last_search_time` from `%LOCALAPPDATA%\cfc\state.json`
- scan `%USERPROFILE%\.codex\sessions` for `rollout-*.jsonl`
- read `session_meta` and user-visible prompt text
- compute `workspace_hash` from each rollout `cwd`
- upsert each record into `workspaces/<workspace_hash>/<thread_id>.json`
- update `last_search_time` when the scan completes
- use a small overlap window when re-scanning to avoid missing late writes

### `cfc fetch --full`

Force a full rollout rescan.

Implementation rule:

- ignore the saved `last_search_time`
- scan the entire `%USERPROFILE%\.codex\sessions` tree
- still update `last_search_time` after the full scan completes

### `cfc gc`

Find stale indexed records and orphan rollout files.

Implementation rule:

- scan the global CFC index and `%USERPROFILE%\.codex\sessions`
- classify candidates as:
  - `missing rollout`
  - `stale indexed thread`
  - `archived thread`
  - `orphan rollout`
- keep the default mode as dry-run
- perform deletion only when `--apply` is present
- treat active broken sessions as warnings and clear `active_session_id` only when an affected record is actually removed

### `cfc prune`

Alias for `cfc gc`.

### `cfc list`

List indexed sessions for the current workspace.

Implementation rule:

- print the compact one-line session summary by default
- read indexed records from `%LOCALAPPDATA%\cfc\workspaces/<workspace_hash>`
- compare with local `active_session_id`
- do not query app-server by default

### `cfc list --refresh`

List indexed sessions and enrich them with live app-server status when available.

Implementation rule:

- perform normal `cfc list` behavior
- additionally query app-server for thread status
- attach live status only when explicitly requested

### `cfc status`

Show the older detailed multi-line session view.

Implementation rule:

- preserve the expanded session layout with workspace header and runtime details
- support `-a` and `--refresh`
- keep `cfc list` as the compact default

### `cfc list -a`

List indexed sessions across all workspaces.

Implementation rule:

- read all workspace directories from the global CFC store
- do not shorten ids when `-a` is used

### `cfc list -t`

List indexed rollout threads for the current workspace.

Implementation rule:

- read indexed records for the current `workspace_hash`
- assign **0-based indices**
- write the ordered result to `.cfc/cache/thread_list.json`
- show full ids when `-a` is combined with `-t`

### `cfc add <session_name>`

Create a new session by starting a brand new Codex thread.

### `cfc add <session_name> <thread_id>`

Create a new session by copying the specified thread id.

### `cfc add <session_name> --idx <n>`

Create a new session by resolving a thread id from the latest cached `cfc list -t` result.

### `cfc clone <source_session_or_thread_id> <new_session_name>`

Clone an existing session by forking its thread and copying its session-local runtime state.

### `cfc delete --idx <n>`

Delete a cached indexed thread by thread-list index.

Implementation rule:

- resolve the thread id from `.cfc/cache/thread_list.json`
- attempt to archive the thread in app-server when possible
- remove the indexed record from the global CFC store
- remove the rollout file at `path` when present

### `cfc checkout <session_name>`

Set the active session for the current workspace.

### `cfc checkout <thread_id>`

Set an indexed thread as the active session target for the current workspace.

Implementation rule:

- resolve the session or indexed thread from the indexed store using current `workspace_hash`
- store the selected `session_id` in local workspace metadata
- ensure `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/session.json` exists
- initialize runtime metadata fields:
  - `name`
  - `thread_id`
  - `session_id`
  - `profile`
  - `agents_mode`
  - `output_schema_path`
  - `additional_options`
- default `profile` to the effective Codex profile when available, otherwise `codex`
- default `agents_mode` to `sync`
- default `additional_options` to `["--skip-git-repo-check"]`

### `cfc remove <session_name>`

Remove a named session.

Implementation rule:

- remove the indexed session record
- remove the rollout file at `path` when it exists
- clear `active_session_id` when deleting the active session with `--force`

### `cfc info`

Show information for the currently selected session in this workspace.

### `cfc info <session_name>`

Show information for a named session in the current workspace.

### `cfc info <thread_id>`

Show information for a specific indexed thread or live app-server thread.

Implementation rule:

- resolve by session name first
- then resolve by indexed `thread_id`
- optionally enrich with a live thread snapshot from app-server when available

### `cfc profile --list`

Collect Codex profile names from Codex config files.

Implementation rule:

- read the global Codex config from `~/.codex/config.toml`
- walk upward from the current working directory and collect each `.codex/config.toml`
- extract only `profiles.*` names
- print both per-file results and a deduplicated unique list

### `cfc system_prompt init`

Create `AGENTS.md` inside the active session meta workspace.

Implementation rule:

- switch `agents_mode` to `manual`

### `cfc system_prompt clear`

Remove `AGENTS.md` from the active session meta workspace.

Implementation rule:

- switch `agents_mode` back to `sync`

### `cfc system_prompt clone <path>`

Copy the given file into the active session meta workspace as `AGENTS.md`.

Implementation rule:

- require an active session
- operate only on `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/AGENTS.md`
- switch `agents_mode` to `manual`

### `cfc system_format init`

Create `system_format.toml` inside the active session meta workspace.

Implementation rule:

- require an active session
- create `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/system_format.toml`
- write a TOML template, not a raw embedded JSON string
- store editable fields as structured TOML values:
  - `role_definition.text`
  - `base_definition.text`
  - optional `session_meta.originator`
  - optional `session_meta.source`
- default `role_definition.text` to the current Codex lead sentence
- default `base_definition.text` to the current base instructions body

Recommended file shape:

```toml
[role_definition]
text = "You are Codex, a coding agent based on GPT-5. You and the user share the same workspace and collaborate to achieve the user's goals."

[base_definition]
text = "# Personality\n\nYou optimize for team morale and being a supportive teammate as much as code quality. ..."

[session_meta]
originator = "cfc"
source = "cli"
```

### `cfc system_format clear`

Remove `system_format.toml` from the active session meta workspace.

Implementation rule:

- require an active session
- remove `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/system_format.toml`

### `cfc system_format clone <path>`

Copy the given file into the active session meta workspace as `system_format.toml`.

Implementation rule:

- require an active session
- validate that the source path is a file
- copy it to `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/system_format.toml`

### `cfc system_format --mode auto`

Set automatic rollout first-line overwrite mode for the active session.

Implementation rule:

- require an active session
- store `system_format_mode = "auto"` in session runtime metadata
- on `cfc exec`, if `system_format.toml` exists and its last modified time is newer than the last applied time, rewrite only the first JSONL line (`session_meta`) of the session rollout before running Codex

### `cfc system_format --mode manual`

Set manual rollout first-line overwrite mode for the active session.

Implementation rule:

- require an active session
- store `system_format_mode = "manual"` in session runtime metadata
- do not rewrite rollout automatically during `cfc exec`

### `cfc system_format apply`

Apply `system_format.toml` to the current session rollout.

Implementation rule:

- require an active session
- load `system_format.toml`
- rewrite only the first JSONL line of the rollout, keeping later lines untouched
- regenerate the `session_meta` payload from live session values:
  - `timestamp`
  - `thread_id`
  - `cwd`
  - `cli_version`
  - `source`
  - `model_provider`
- compose `base_instructions.text` as:
  - `{role_definition.text}\n\n{base_definition.text}`
- record the apply time in session runtime metadata so auto mode can compare file update time against the last applied time
- this command is the manual one-shot apply path

### `cfc system_format apply --reset`

Apply `system_format.toml` and truncate the rollout to only the regenerated first `session_meta` line.

Implementation rule:

- require an active session
- load `system_format.toml`
- rewrite the first JSONL line from live session values
- remove all later rollout lines
- record the apply time in session runtime metadata

### `cfc system_prompt --mode sync`

Set the active session AGENTS handling mode to automatic sync.

Implementation rule:

- require an active session
- set `agents_mode` to `sync`
- do not modify `AGENTS.md` contents directly

### `cfc system_prompt --mode manual`

Set the active session AGENTS handling mode to manual.

Implementation rule:

- require an active session
- set `agents_mode` to `manual`
- do not modify `AGENTS.md` contents directly

### `cfc exec [-v|--verbose] "<prompt or command>"`

Run `codex exec` from the current workspace.

Implementation rule:

- require an active session
- load session runtime metadata from `~/.cfc/<workspace_hash>/<session_name-or-thread_id>/session.json`
- before running, search for `AGENTS.md` from the thread workspace upward through parent directories
- when `agents_mode` is `sync` and a source file is found, copy it into the session workspace as `AGENTS.md`
- prepend a notice that the current cwd is the sandbox path and the real work directory is the thread workspace
- when `agents_mode` is `manual`, leave the session-local `AGENTS.md` untouched
- when no `AGENTS.md` is found in the thread workspace ancestry, do nothing
- when `system_format_mode` is `auto`, check whether `system_format.toml` exists and is newer than the last applied time
- if so, rewrite only the rollout first line (`session_meta`) before executing Codex
- when `-v` is present, print the underlying `codex` command before execution
- execute:
  - `codex exec --cd <session_workspace> --add-dir <workdirectory_path> -p <profile-if-not-codex> [--output-schema <schema>] --sandbox workspace-write resume <thread_id> "<prompt>" <additional options>`

### `cfc resume [-v|--verbose] <thread_id> "<prompt or command>"`

Resume an indexed thread directly without changing the active session.

Implementation rule:

- resolve the indexed thread in the current workspace
- initialize runtime metadata if it does not exist yet
- follow the same `AGENTS.md` sync behavior as `cfc exec`
- when `-v` is present, print the underlying `codex` command before execution

### `cfc template mark <session_name_or_thread_id>`

Mark an existing session as a reusable template.

Implementation rule:

- set `session_kind` to `template`
- keep the existing thread, rollout, and runtime workspace
- clear worker-only metadata on the record

### `cfc template unmark <session_name_or_thread_id>`

Remove the template role from a session.

Implementation rule:

- set `session_kind` to `normal`
- clear `template_session_id` and `worker_state`

### `cfc worker spawn <template_session> [--name <worker_name>]`

Create a worker session from a template session.

Implementation rule:

- require the source session to already be marked as a template
- fork the template thread
- create a new session record with:
  - `session_kind = worker`
  - `template_session_id = <template session id>`
  - `worker_state = idle`
- clone the template session workspace into the worker session workspace
- copy runtime settings from the template session to the worker session
- if `system_format.toml` exists, apply it once to the new worker rollout immediately

### `cfc worker list [--template <template_session>]`

List worker sessions in the current workspace.

Implementation rule:

- list only indexed sessions with `session_kind = worker`
- optionally filter by template
- show current `worker_state`

### `cfc worker exec [-v|--verbose] <worker_session> "<prompt or command>"`

Execute a prompt using a worker session.

Implementation rule:

- require the target session to have `session_kind = worker`
- resolve the source template through `template_session_id`
- refresh the template's `AGENTS.md` from the thread workspace ancestry when the template is in `agents_mode = sync`
- copy `AGENTS.md` from the template session workspace into the worker session workspace
- copy `system_format.toml` from the template session workspace into the worker session workspace
- copy runtime settings from the template session to the worker session before running
- when `system_format_mode = auto`, re-apply `system_format.toml` to the worker rollout if the copied file is newer than the worker's last applied timestamp
- set `worker_state = leased` before execution
- set `worker_state = done` on success or `failed` on non-zero exit
- keep existing `cfc exec` semantics unchanged for normal sessions

### `cfc worker cleanup <worker_session>`

Remove a worker session and its local artifacts.

Implementation rule:

- require the target session to have `session_kind = worker`
- archive the worker thread in Codex app-server when possible
- delete the worker rollout file when present
- delete the worker session workspace under `~/.cfc/<workspace_hash>/...`
- remove the indexed worker record from the global registry
- clear `active_session_id` only if the removed worker was active

### `cfc worker reset <worker_session>`

Reset a worker session back to an idle reusable state.

Implementation rule:

- require the target session to have `session_kind = worker`
- resolve the source template through `template_session_id`
- refresh the template's `AGENTS.md` from the thread workspace ancestry when the template is in `agents_mode = sync`
- copy `AGENTS.md` from the template session workspace into the worker session workspace
- copy `system_format.toml` from the template session workspace into the worker session workspace
- copy runtime settings from the template session to the worker session
- rewrite the worker rollout so only the first `session_meta` line remains
- if `system_format.toml` exists, regenerate that first line from the template-backed system format
- set `worker_state = idle`

---a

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
- rollout scanning is the primary discovery path
- local workspace files are not the source of truth for session existence
- the global CFC store drives workspace grouping and fetch state
- app-server is optional enrichment for status and thread inspection
- thread list caching remains workspace-local
- Codex profile selection comes from Codex config, not from CFC-owned LLM settings
- all path handling must remain Windows-safe

---

## Validation expectations

At minimum, changes should be validated against:

- `cfc init` creating `.cfc/` instead of `.c2c/`
- `cfc fetch` creating or updating:
  - `%LOCALAPPDATA%\cfc\state.json`
  - `%LOCALAPPDATA%\cfc\workspaces\<workspace_hash>\<thread_id>.json`
- `cfc gc` reporting candidates without mutating state by default
- `cfc gc --apply` removing orphan rollout files and stale indexed records
- `cfc list` reading indexed records without app-server by default in the compact one-line format
- `cfc list --refresh` attaching live thread status only on demand
- `cfc list -a` showing full ids
- `cfc list -t` assigning 0-based indices and caching the ordered result
- `cfc status` preserving the older detailed multi-line session view
- `cfc info` resolving active session, named session, and thread id
- `cfc profile --list` collecting profiles from global and workspace Codex configs
- `cfc add` working for:
  - a new thread
  - an explicit thread id
  - a cached thread index
- `cfc clone` forking the source thread and cloning session-local runtime workspace data
- `cfc resume` resolving an indexed thread and running the session-aware resume flow
- `cfc template mark/unmark` updating session role metadata without changing existing session behavior
- `cfc worker spawn/list/exec/reset/cleanup` supporting template-based worker sessions without breaking existing commands
- `cfc system_prompt --mode sync|manual` updating `agents_mode` without directly editing `AGENTS.md`
- `cfc system_format init/clone/clear/apply` managing `system_format.toml` in the session workspace
- `cfc system_format apply --reset` truncating the rollout back to a single regenerated `session_meta` line
- `cfc system_format --mode auto|manual` updating session-local rollout overwrite policy
- `cfc delete --idx <n>` removing the indexed record and rollout file for a cached thread
- `cfc remove` removing the indexed record and local rollout file when present

---

## Summary

CFC treats **Codex rollouts as the durable thread source** and **indexed session records as the local control plane**.

The implementation should optimize for:

- reliable rollout discovery
- fast workspace-local listing
- minimal local metadata under `.cfc/`
- predictable session management through `add`, `checkout`, `remove`, `info`, and `fetch`
