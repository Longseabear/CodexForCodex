from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone

from cfc.core.app_server import CodexAppServerClient, CodexThreadSummary
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.system_format import system_format_path
from cfc.core.session_runtime import SessionRuntimeService
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import accent, emphasize, print_heading, print_status, print_warning


def handle_info(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    service.require_initialized()

    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()
    subject = getattr(args, "subject", None)
    session = _resolve_session(
        registry=registry,
        workspace_hash=workspace_hash,
        active_session_id=workspace.active_session_id,
        session_name=subject,
    )

    if session is not None:
        thread = _load_thread(service=service, thread_id=session.thread_id)
        _print_session_info(workspace_active_session_id=workspace.active_session_id, session=session)
        if thread is not None:
            print_status("")
            _print_thread_snapshot(thread)
        return 0

    if subject:
        linked_session = _find_session_by_thread_id(
            registry=registry,
            workspace_hash=workspace_hash,
            thread_id=subject,
        )
        if linked_session is not None:
            thread = _load_thread(service=service, thread_id=subject)
            _print_session_info(
                workspace_active_session_id=workspace.active_session_id,
                session=linked_session,
            )
            if thread is not None:
                print_status("")
                _print_thread_snapshot(thread)
            return 0

        thread = _load_thread(service=service, thread_id=subject)
        if thread is None:
            raise SystemExit(f"Session or thread '{subject}' was not found in this workspace.")
        print_heading(f"Codex thread info: {emphasize(thread.thread_id)}")
        _print_thread_snapshot(thread)
        return 0

    raise SystemExit("No active session is selected in this workspace.")


def _print_session_info(*, workspace_active_session_id: str | None, session: SessionRecord) -> None:
    runtime_service = SessionRuntimeService()
    session_workspace = runtime_service.session_workspace_path(session).resolve()
    session_metadata_path = runtime_service.session_metadata_path(session).resolve()
    system_format_file = system_format_path(session_workspace).resolve()
    label = session.session_name or session.display_name or session.thread_id
    print_heading(f"CFC session info: {emphasize(label)}")
    print_status(f"Session id: {accent(session.session_id)}")
    print_status(f"Session name: {session.session_name or '-'}")
    print_status(f"Display name: {session.display_name or '-'}")
    print_status(f"Thread id: {accent(session.thread_id)}")
    print_status(f"Workspace hash: {accent(session.workspace_hash)}")
    print_status(f"Cwd: {session.cwd}")
    print_status(f"Created at: {_format_timestamp(session.created_at)}")
    print_status(f"Updated at: {_format_timestamp(session.updated_at or session.created_at)}")
    print_status(f"Source thread: {session.source_thread_id or '-'}")
    print_status(f"Source: {session.source or '-'}")
    print_status(f"Model provider: {session.model_provider or '-'}")
    print_status(f"Session kind: {session.session_kind}")
    print_status(f"Template session: {session.template_session_id or '-'}")
    print_status(f"Worker state: {session.worker_state or '-'}")
    print_status(f"Preview: {session.preview or '-'}")
    print_status(f"Rollout path: {session.path or '-'}")
    print_status(f"Session workspace: {session_workspace}")
    print_status(f"Session metadata: {session_metadata_path}")
    print_status(f"System format: {system_format_file}")
    print_status(f"Active in workspace: {emphasize('yes') if workspace_active_session_id == session.session_id else '-'}")


def _print_thread_snapshot(thread: CodexThreadSummary) -> None:
    print_heading("Thread snapshot")
    print_status(f"Name: {thread.name or '(untitled)'}")
    print_status(f"Provider: {thread.model_provider or '-'}")
    print_status(f"Status: {thread.status or '-'}")
    print_status(f"Updated at: {_format_unix_timestamp(thread.updated_at)}")
    print_status(f"Preview: {thread.preview or '-'}")
    print_status(f"Thread path: {thread.path or '-'}")


def _resolve_session(
    *,
    registry: GlobalSessionRegistry,
    workspace_hash: str,
    active_session_id: str | None,
    session_name: str | None,
) -> SessionRecord | None:
    if session_name:
        session = registry.find_session_by_name(
            workspace_hash=workspace_hash,
            session_name=session_name,
        )
        return session

    if not active_session_id:
        return None

    session = registry.get_session_by_id(active_session_id)
    if session is None:
        raise SystemExit(f"Active session '{active_session_id}' was not found in the global registry.")
    return session


def _find_session_by_thread_id(
    *,
    registry: GlobalSessionRegistry,
    workspace_hash: str,
    thread_id: str,
) -> SessionRecord | None:
    for session in registry.list_sessions_for_workspace(workspace_hash):
        if session.thread_id == thread_id:
            return session
    return None


def _load_thread(*, service: WorkspaceService, thread_id: str) -> CodexThreadSummary | None:
    try:
        client = CodexAppServerClient()
    except FileNotFoundError as exc:
        print_warning(str(exc))
        return None

    try:
        client.initialize()
        thread = client.get_thread_by_id(service.root, thread_id)
        if thread is None:
            print_warning(f"Thread '{thread_id}' was not found in Codex app-server for this workspace.")
        return thread
    except Exception as exc:
        print_warning(f"Could not query Codex app-server thread info: {exc}")
        return None
    finally:
        client.close()


def _format_timestamp(value: str) -> str:
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return value
    return dt.astimezone().isoformat(sep=" ", timespec="seconds")


def _format_unix_timestamp(value: int) -> str:
    if not value:
        return "-"
    return datetime.fromtimestamp(value, tz=timezone.utc).astimezone().isoformat(sep=" ", timespec="seconds")
