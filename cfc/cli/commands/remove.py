from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.fs import remove_file
from cfc.utils.output import emphasize, print_status, print_success


def handle_remove(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    service.require_initialized()

    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()
    session = registry.find_session_by_name(
        workspace_hash=workspace_hash,
        session_name=args.session_name,
    )
    if session is None:
        raise SystemExit(f"Session '{args.session_name}' was not found in this workspace.")

    if workspace.active_session_id == session.session_id and not args.force:
        raise SystemExit(
            "Cannot remove the active session without --force."
        )

    if session.path:
        remove_file(Path(session.path))

    removed = registry.remove_session_by_id(session.session_id)
    if removed is None:
        raise SystemExit(f"Failed to remove session '{args.session_name}' from the global registry.")

    if workspace.active_session_id == session.session_id:
        service.set_active_session_id(None)

    label = session.session_name or session.display_name or session.thread_id
    print_success(f"Removed session {emphasize(label)}")
    print_status(f"Session id: {session.session_id}")
    if session.path:
        print_status(f"Deleted file: {session.path}")
    return 0
