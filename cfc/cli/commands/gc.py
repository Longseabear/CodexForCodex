from __future__ import annotations

from argparse import Namespace
from dataclasses import dataclass
from pathlib import Path

from cfc.core.app_server import CodexAppServerClient
from cfc.core.rollouts import RolloutRecord, iter_rollout_paths, parse_rollout_file
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.fs import remove_file
from cfc.utils.output import accent, danger, dim, emphasize, info, print_heading, print_status, print_warning, success, warning


@dataclass(slots=True)
class GcCandidate:
    kind: str
    reason: str
    thread_id: str
    display_name: str
    workspace_hash: str
    cwd: str | None
    path: str | None
    session: SessionRecord | None = None
    rollout: RolloutRecord | None = None
    is_active: bool = False


@dataclass(slots=True)
class WorkspaceThreadState:
    active_ids: set[str]
    archived_ids: set[str]
    app_server_error: str | None = None


def handle_gc(args: Namespace) -> int:
    registry = GlobalSessionRegistry()
    registry.ensure_initialized()

    sessions = registry.list_sessions()
    rollouts = _load_rollouts()
    rollout_by_thread_id = {rollout.thread_id: rollout for rollout in rollouts}
    thread_states = _load_workspace_thread_states(sessions)

    candidates, warnings_list = _collect_candidates(
        sessions=sessions,
        rollout_by_thread_id=rollout_by_thread_id,
        thread_states=thread_states,
    )

    _print_gc_report(
        apply=getattr(args, "apply", False),
        candidates=candidates,
        warnings_list=warnings_list,
        thread_states=thread_states,
    )

    if not getattr(args, "apply", False):
        return 0

    _apply_gc(candidates)
    return 0


def _load_rollouts() -> list[RolloutRecord]:
    root = Path.home() / ".codex" / "sessions"
    records: list[RolloutRecord] = []
    for rollout_path in iter_rollout_paths(root):
        record = parse_rollout_file(rollout_path)
        if record is not None:
            records.append(record)
    return records


def _load_workspace_thread_states(sessions: list[SessionRecord]) -> dict[str, WorkspaceThreadState]:
    states: dict[str, WorkspaceThreadState] = {}
    by_workspace: dict[str, Path] = {}
    for session in sessions:
        if session.cwd:
            by_workspace[session.workspace_hash] = Path(session.cwd)

    try:
        client = CodexAppServerClient()
    except FileNotFoundError as exc:
        message = str(exc)
        for workspace_hash in by_workspace:
            states[workspace_hash] = WorkspaceThreadState(active_ids=set(), archived_ids=set(), app_server_error=message)
        return states

    try:
        client.initialize()
        for workspace_hash, cwd in by_workspace.items():
            try:
                active_threads = client.list_threads_for_workspace(cwd, archived=False)
                archived_threads = client.list_threads_for_workspace(cwd, archived=True)
                states[workspace_hash] = WorkspaceThreadState(
                    active_ids={thread.thread_id for thread in active_threads},
                    archived_ids={thread.thread_id for thread in archived_threads},
                    app_server_error=None,
                )
            except Exception as exc:
                states[workspace_hash] = WorkspaceThreadState(
                    active_ids=set(),
                    archived_ids=set(),
                    app_server_error=str(exc),
                )
    finally:
        client.close()

    return states


def _collect_candidates(
    *,
    sessions: list[SessionRecord],
    rollout_by_thread_id: dict[str, RolloutRecord],
    thread_states: dict[str, WorkspaceThreadState],
) -> tuple[list[GcCandidate], list[GcCandidate]]:
    candidates: list[GcCandidate] = []
    warnings_list: list[GcCandidate] = []
    session_thread_ids = {session.thread_id for session in sessions}

    for session in sessions:
        display_name = session.session_name or session.display_name or session.thread_id
        state = thread_states.get(session.workspace_hash)
        rollout_exists = bool(session.path and Path(session.path).exists())
        named = bool(session.session_name and session.session_name.strip())
        is_active = _is_active_session(session)

        if is_active and not rollout_exists:
            warnings_list.append(
                GcCandidate(
                    kind="broken-active",
                    reason="active session points to a missing rollout",
                    thread_id=session.thread_id,
                    display_name=display_name,
                    workspace_hash=session.workspace_hash,
                    cwd=session.cwd,
                    path=session.path,
                    session=session,
                    is_active=True,
                )
            )

        if not rollout_exists:
            candidates.append(
                GcCandidate(
                    kind="missing rollout",
                    reason="indexed session path is missing",
                    thread_id=session.thread_id,
                    display_name=display_name,
                    workspace_hash=session.workspace_hash,
                    cwd=session.cwd,
                    path=session.path,
                    session=session,
                    is_active=is_active,
                )
            )
            continue

        if state is not None and state.app_server_error is None and session.thread_id in state.archived_ids:
            candidates.append(
                GcCandidate(
                    kind="archived thread",
                    reason="thread exists only in archived app-server state",
                    thread_id=session.thread_id,
                    display_name=display_name,
                    workspace_hash=session.workspace_hash,
                    cwd=session.cwd,
                    path=session.path,
                    session=session,
                    is_active=is_active,
                )
            )
            continue

        if (
            not named
            and state is not None
            and state.app_server_error is None
            and session.thread_id not in state.active_ids
            and session.thread_id not in state.archived_ids
        ):
            candidates.append(
                GcCandidate(
                    kind="stale indexed thread",
                    reason="thread is not present in active or archived app-server results",
                    thread_id=session.thread_id,
                    display_name=display_name,
                    workspace_hash=session.workspace_hash,
                    cwd=session.cwd,
                    path=session.path,
                    session=session,
                    is_active=is_active,
                )
            )

    for thread_id, rollout in rollout_by_thread_id.items():
        if thread_id in session_thread_ids:
            continue
        candidates.append(
            GcCandidate(
                kind="orphan rollout",
                reason="rollout exists without an indexed session record",
                thread_id=thread_id,
                display_name=rollout.preview or thread_id,
                workspace_hash=rollout.workspace_hash,
                cwd=rollout.cwd,
                path=str(rollout.path),
                rollout=rollout,
            )
        )

    candidates.sort(key=lambda item: (item.kind, item.workspace_hash, item.display_name, item.thread_id))
    warnings_list.sort(key=lambda item: (item.workspace_hash, item.display_name, item.thread_id))
    return candidates, warnings_list


def _print_gc_report(
    *,
    apply: bool,
    candidates: list[GcCandidate],
    warnings_list: list[GcCandidate],
    thread_states: dict[str, WorkspaceThreadState],
) -> None:
    print_heading("CFC garbage collection")
    print_status(f"Mode: {danger('apply')}" if apply else f"Mode: {info('dry-run')}")
    print_status(f"Candidates: {accent(str(len(candidates)))}")
    print_status(f"Warnings: {accent(str(len(warnings_list)))}")

    failed_workspaces = [
        (workspace_hash, state.app_server_error)
        for workspace_hash, state in thread_states.items()
        if state.app_server_error
    ]
    if failed_workspaces:
        print_status("")
        print_heading("App-server lookup")
        for workspace_hash, error in failed_workspaces:
            print_warning(f"{workspace_hash}: {error}")

    if warnings_list:
        print_status("")
        print_heading("Warnings")
        for item in warnings_list:
            _print_candidate(item, color=warning)

    grouped: dict[str, list[GcCandidate]] = {}
    for item in candidates:
        grouped.setdefault(item.kind, []).append(item)

    for kind in ("missing rollout", "stale indexed thread", "archived thread", "orphan rollout"):
        items = grouped.get(kind, [])
        if not items:
            continue
        print_status("")
        print_heading(f"{kind}: {len(items)}")
        for item in items:
            _print_candidate(item, color=success if apply else info)

    if not candidates and not warnings_list:
        print_status("")
        print_status("No GC candidates found.")


def _print_candidate(item: GcCandidate, *, color) -> None:
    label = color(item.display_name)
    print_status(
        f"- {label}  thread={accent(item.thread_id)}  workspace={accent(item.workspace_hash)}  "
        f"reason={item.reason}"
    )
    if item.cwd:
        print_status(dim(f"  cwd={item.cwd}"))
    if item.path:
        print_status(dim(f"  path={item.path}"))


def _apply_gc(candidates: list[GcCandidate]) -> None:
    registry = GlobalSessionRegistry()
    removed_records = 0
    removed_rollouts = 0

    for candidate in candidates:
        if candidate.kind == "orphan rollout":
            if candidate.path:
                remove_file(Path(candidate.path))
                removed_rollouts += 1
            continue

        if candidate.session is None:
            continue

        _try_archive_thread(candidate.thread_id)

        if candidate.path:
            remove_file(Path(candidate.path))
            removed_rollouts += 1

        removed = registry.remove_session_by_id(candidate.session.session_id)
        if removed is not None:
            removed_records += 1
            _clear_active_session_if_needed(removed)

    print_status("")
    print_heading("GC applied")
    print_status(f"Removed indexed records: {accent(str(removed_records))}")
    print_status(f"Removed rollout files: {accent(str(removed_rollouts))}")


def _clear_active_session_if_needed(session: SessionRecord) -> None:
    workspace_root = Path(session.cwd)
    workspace_service = WorkspaceService(root=workspace_root)
    if not workspace_service.paths.workspace_file.exists():
        return
    workspace = workspace_service.load_workspace_metadata()
    if workspace.active_session_id == session.session_id:
        workspace_service.set_active_session_id(None)


def _is_active_session(session: SessionRecord) -> bool:
    workspace_root = Path(session.cwd)
    workspace_service = WorkspaceService(root=workspace_root)
    if not workspace_service.paths.workspace_file.exists():
        return False
    try:
        workspace = workspace_service.load_workspace_metadata()
    except Exception:
        return False
    return workspace.active_session_id == session.session_id


def _try_archive_thread(thread_id: str) -> bool:
    try:
        client = CodexAppServerClient()
    except FileNotFoundError as exc:
        print_warning(str(exc))
        return False

    try:
        client.initialize()
        client.archive_thread(thread_id)
        return True
    except Exception as exc:
        print_warning(f"Could not archive thread '{thread_id}' in Codex app-server: {exc}")
        return False
    finally:
        client.close()
