from __future__ import annotations

from argparse import Namespace
from datetime import datetime
from pathlib import Path

from cfc.core.app_server import CodexAppServerClient, CodexThreadSummary
from cfc.core.rollouts import parse_rollout_file
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.session_runtime import DEFAULT_PROFILE, SessionRuntimeService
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
    if getattr(args, "detailed", False):
        return _handle_session_list_detailed(show_all=args.all, refresh=args.refresh)
    return _handle_session_list_compact(show_all=args.all, refresh=args.refresh)


def handle_status(args: Namespace) -> int:
    if args.threads:
        return _handle_thread_list(show_all=args.all)
    return _handle_session_list_detailed(show_all=args.all, refresh=args.refresh)


def _handle_session_list_compact(*, show_all: bool, refresh: bool) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()

    all_sessions = [session for session in registry.list_sessions() if _is_named_session(session)]
    sessions = all_sessions if show_all else [
        session for session in all_sessions if session.workspace_hash == workspace_hash
    ]

    current_threads = _load_workspace_threads(service) if refresh else []
    thread_by_id = {thread.thread_id: thread for thread in current_threads}

    if not sessions:
        print_status("No CFC sessions found.")
        return 0

    for session in sorted(
        sessions,
        key=lambda item: (
            item.workspace_hash,
            item.session_name or item.display_name or item.thread_id,
        ),
    ):
        is_active = session.session_id == workspace.active_session_id
        marker = emphasize("*") if is_active else " "
        display_label = session.session_name or session.display_name or session.thread_id
        session_name = emphasize(display_label) if is_active else display_label
        thread_id = session.thread_id if show_all else _short_id(session.thread_id)
        session_id = session.session_id if show_all else _short_id(session.session_id)
        thread = thread_by_id.get(session.thread_id)
        status_text = _colorize_thread_status(thread.status) if thread is not None else None
        role_text = _session_role_text(session)
        line = f"{marker} {session_name}  sid={accent(session_id)}  thread={thread_id}"
        if role_text:
            line += f"  kind={role_text}"
        if session.source:
            line += f"  source={session.source}"
        if status_text is not None:
            line += f"  status={status_text}"
        if show_all:
            line += f"  workspace={accent(session.workspace_hash)}"
        print_status(line)
    return 0


def _handle_session_list_detailed(*, show_all: bool, refresh: bool) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    runtime_service = SessionRuntimeService()
    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()

    all_sessions = [session for session in registry.list_sessions() if _is_named_session(session)]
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
    for session in sorted(
        sessions,
        key=lambda item: (
            item.workspace_hash,
            item.session_name or item.display_name or item.thread_id,
        ),
    ):
        is_active = session.session_id == workspace.active_session_id
        marker = emphasize("*") if is_active else " "
        display_label = session.session_name or session.display_name or session.thread_id
        session_name = emphasize(display_label) if is_active else display_label
        thread_id = session.thread_id if show_all else _short_id(session.thread_id)
        session_id = session.session_id if show_all else _short_id(session.session_id)
        thread = thread_by_id.get(session.thread_id)
        status_text = _colorize_thread_status(thread.status) if thread is not None else None
        runtime, runtime_workspace = _load_runtime_metadata(runtime_service, session)
        role_text = _session_role_text(session)
        profile_text = runtime.profile if runtime is not None else DEFAULT_PROFILE
        output_text = runtime.output_schema_path if runtime is not None and runtime.output_schema_path else "-"
        options_text = (
            " ".join(runtime.additional_options)
            if runtime is not None and runtime.additional_options
            else "-"
        )
        runtime_workspace_text = str(runtime_workspace) if runtime_workspace is not None else "-"
        if show_all:
            line = (
                f"{marker} {session_name}  sid={accent(session_id)}  thread={thread_id}  "
                f"workspace={accent(session.workspace_hash)}"
            )
            if role_text:
                line += f"  kind={role_text}"
            if session.source:
                line += f"  source={session.source}"
            if status_text is not None:
                line += f"  status={status_text}"
            print_status(line)
            print_status(f"  {info('>>')} workspace={session.cwd}")
            print_status(dim(f"     profile={profile_text}  output={output_text}"))
            print_status(dim(f"     options={options_text}"))
            print_status(dim(f"     meta_workspace={runtime_workspace_text}"))
            if session.preview:
                print_status(dim(f"     preview={session.preview}"))
            if session.path:
                print_status(dim(f"     path={session.path}"))
        else:
            line = f"{marker} {session_name}  sid={accent(session_id)}  thread={thread_id}"
            if role_text:
                line += f"  kind={role_text}"
            if session.source:
                line += f"  source={session.source}"
            if status_text is not None:
                line += f"  status={status_text}"
            print_status(line)
            print_status(dim(f"  profile={profile_text}  output={output_text}"))
            print_status(dim(f"  options={options_text}"))
            print_status(dim(f"  workspace={session.cwd}"))
            print_status(dim(f"  meta_workspace={runtime_workspace_text}"))
    return 0


def _handle_thread_list(*, show_all: bool) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    workspace = service.load_workspace_metadata()
    sessions = [
        session
        for session in registry.list_sessions_for_workspace(service.get_workspace_hash())
        if not _is_named_session(session)
    ]

    print_heading(f"Indexed rollout threads for this workspace: {len(sessions)}")
    service.save_thread_list_cache(
        [
            CodexThreadSummary(
                thread_id=_resolved_rollout_thread_id(session),
                name=session.display_name or session.session_name,
                preview=session.preview or "",
                created_at=0,
                updated_at=_iso_to_unix(session.updated_at),
                model_provider=session.model_provider or "",
                status="indexed",
                path=session.path,
            )
            for session in sessions
        ]
    )

    for index, session in enumerate(sorted(sessions, key=lambda item: item.updated_at or item.created_at or "")):
        is_active = session.session_id == workspace.active_session_id
        marker = emphasize("*") if is_active else " "
        display_name = session.display_name or session.session_name or "(untitled)"
        updated_at = session.updated_at or session.created_at or "-"
        preview = (session.preview or "").replace("\n", " ").strip()
        if len(preview) > 60:
            preview = preview[:57] + "..."
        resolved_thread_id = _resolved_rollout_thread_id(session)
        thread_id = resolved_thread_id if show_all else _short_id(resolved_thread_id)
        title_text = emphasize(display_name) if is_active else display_name
        print_status(
            f"{marker} [{index}] {title_text}  id={thread_id}  provider={session.model_provider or '-'}  "
            f"source={session.source or '-'}  updated={updated_at}"
        )
        if preview:
            print_status(f"  {info('>>')} {preview}")
        if session.path:
            print_status(dim(f"     path={session.path}"))

    return 0


def _is_named_session(session: object) -> bool:
    session_name = getattr(session, "session_name", None)
    return isinstance(session_name, str) and bool(session_name.strip())


def _session_role_text(session: object) -> str | None:
    session_kind = getattr(session, "session_kind", "normal")
    if session_kind == "template":
        return success("template")
    if session_kind == "worker":
        worker_state = getattr(session, "worker_state", None) or "-"
        return info(f"worker:{worker_state}")
    return None


def _resolved_rollout_thread_id(session: object) -> str:
    path = getattr(session, "path", None)
    if isinstance(path, str) and path:
        try:
            rollout = parse_rollout_file(Path(path))
        except Exception:
            rollout = None
        if rollout is not None and rollout.thread_id:
            return rollout.thread_id
    thread_id = getattr(session, "thread_id", None)
    return str(thread_id or "")


def _load_runtime_metadata(runtime_service: SessionRuntimeService, session: object):
    try:
        return runtime_service.load_session_runtime(session)  # type: ignore[arg-type]
    except BaseException:
        return None, None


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


def _iso_to_unix(value: str | None) -> int:
    if not value:
        return 0
    try:
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return 0
