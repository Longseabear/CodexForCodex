from __future__ import annotations

from argparse import Namespace
from datetime import datetime

from cfc.core.app_server import CodexAppServerClient, CodexThreadSummary
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import (
    accent,
    danger,
    emphasize,
    info,
    print_heading,
    print_status,
    print_warning,
    success,
    warning,
    dim,
)


def handle_list(args: Namespace) -> int:
    if args.threads:
        return _handle_thread_list(show_all=args.all)
    return _handle_session_list(show_all=args.all, refresh=args.refresh)


def _handle_session_list(*, show_all: bool, refresh: bool) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()

    all_sessions = registry.list_sessions()
    sessions = all_sessions if show_all else [
        session for session in all_sessions if session.workspace_hash == workspace_hash
    ]

    current_threads = _load_workspace_threads(service) if refresh else []
    thread_by_id = {thread.thread_id: thread for thread in current_threads}

    print_status(f"Workspace: {service.root}")
    print_status(f"Workspace hash: {accent(workspace_hash)}")
    print_status(f"Active session id: {emphasize(workspace.active_session_id or '-')}")
    print_status(f"Thread refresh: {accent('on') if refresh else dim('off')}")
    print_status("")

    if not sessions:
        print_status("No CFC sessions found.")
        return 0

    title = "CFC sessions (all workspaces)" if show_all else "CFC sessions"
    print_heading(title)
    for session in sorted(sessions, key=lambda item: (item.workspace_hash, item.session_name)):
        is_active = session.session_id == workspace.active_session_id
        marker = emphasize("*") if is_active else " "
        session_name = emphasize(session.session_name) if is_active else session.session_name
        thread_id = session.thread_id if show_all else _short_id(session.thread_id)
        session_id = session.session_id if show_all else _short_id(session.session_id)
        thread = thread_by_id.get(session.thread_id)
        status_text = _colorize_thread_status(thread.status) if thread is not None else None
        if show_all:
            line = (
                f"{marker} {session_name}  sid={accent(session_id)}  thread={thread_id}  "
                f"workspace={accent(session.workspace_hash)}"
            )
            if status_text is not None:
                line += f"  status={status_text}"
            print_status(line)
            print_status(f"  {info('>>')} cwd={session.cwd}")
            if session.path:
                print_status(dim(f"     path={session.path}"))
        else:
            line = f"{marker} {session_name}  sid={accent(session_id)}  thread={thread_id}"
            if status_text is not None:
                line += f"  status={status_text}"
            print_status(line)
    return 0


def _handle_thread_list(*, show_all: bool) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    threads = _load_workspace_threads(service)
    tracked_thread_ids = {
        session.thread_id
        for session in registry.list_sessions_for_workspace(service.get_workspace_hash())
    }
    non_session_threads = [
        thread
        for thread in threads
        if thread.thread_id not in tracked_thread_ids
    ]

    print_heading(f"Codex app-server threads for this workspace: {len(non_session_threads)}")
    service.save_thread_list_cache(non_session_threads)

    for index, thread in enumerate(non_session_threads):
        display_name = thread.name or "(untitled)"
        updated_at = (
            datetime.fromtimestamp(thread.updated_at).isoformat(sep=" ", timespec="seconds")
            if thread.updated_at
            else "-"
        )
        preview = thread.preview.replace("\n", " ").strip()
        if len(preview) > 60:
            preview = preview[:57] + "..."
        thread_id = thread.thread_id if show_all else _short_id(thread.thread_id)
        status_text = _colorize_thread_status(thread.status or "-")
        title_text = emphasize(display_name)
        print_status(
            f"[{index}] {title_text}  id={thread_id}  provider={thread.model_provider}  "
            f"status={status_text}  updated={updated_at}"
        )
        if preview:
            print_status(f"  {info('>>')} {preview}")
        if thread.path:
            print_status(dim(f"     path={thread.path}"))

    return 0


def _load_workspace_threads(service: WorkspaceService) -> list[CodexThreadSummary]:
    try:
        client = CodexAppServerClient()
    except FileNotFoundError as exc:
        print_warning(str(exc))
        return []

    try:
        client.initialize()
        return client.list_threads_for_workspace(service.root)
    except Exception as exc:
        print_warning(f"Could not query Codex app-server threads: {exc}")
        return []
    finally:
        client.close()


def _short_id(value: str) -> str:
    if len(value) <= 14:
        return value
    return f"{value[:8]}...{value[-4:]}"


def _colorize_thread_status(status: str) -> str:
    normalized = status.lower()
    if normalized in {"loaded", "running", "active"}:
        return success(status)
    if normalized in {"notloaded", "idle", "paused"}:
        return info(status)
    if normalized in {"error", "failed", "missing"}:
        return danger(status)
    return warning(status)
