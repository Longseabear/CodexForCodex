from __future__ import annotations

from argparse import Namespace

from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import emphasize, print_status, print_success


def handle_template(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    service.require_initialized()

    workspace_hash = service.get_workspace_hash()
    action = getattr(args, "template_action", None)
    if action not in {"mark", "unmark"}:
        raise SystemExit("Use 'cfc template mark <session>' or 'cfc template unmark <session>'.")

    subject = args.subject
    session = _resolve_subject(registry=registry, workspace_hash=workspace_hash, subject=subject)
    if session is None:
        raise SystemExit(f"Session or thread '{subject}' was not found in this workspace.")

    if action == "mark":
        if session.session_kind == "worker":
            raise SystemExit("Worker sessions cannot be marked as templates.")
        session.session_kind = "template"
        session.template_session_id = None
        session.worker_state = None
        registry.save_session(session)
        print_success(f"Marked {emphasize(session.session_name or session.thread_id)} as a template")
    else:
        session.session_kind = "normal"
        session.template_session_id = None
        session.worker_state = None
        registry.save_session(session)
        print_success(f"Removed template role from {emphasize(session.session_name or session.thread_id)}")

    print_status(f"Session id: {session.session_id}")
    print_status(f"Thread id: {session.thread_id}")
    print_status(f"Session kind: {session.session_kind}")
    return 0


def _resolve_subject(
    *,
    registry: GlobalSessionRegistry,
    workspace_hash: str,
    subject: str,
) -> SessionRecord | None:
    matched = registry.find_session_by_name(
        workspace_hash=workspace_hash,
        session_name=subject,
    )
    if matched is not None:
        return matched

    for session in registry.list_sessions_for_workspace(workspace_hash):
        if session.thread_id == subject:
            return session
    return None
