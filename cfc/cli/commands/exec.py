from __future__ import annotations

from argparse import Namespace
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.cli.commands.resume import handle_resume


def handle_exec(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    service.require_initialized()

    workspace = service.load_workspace_metadata()
    if not workspace.active_session_id:
        raise SystemExit("No active session is selected in this workspace. Run 'cfc checkout' first.")

    registry = GlobalSessionRegistry()
    session = registry.get_session_by_id(workspace.active_session_id)
    if session is None:
        raise SystemExit(f"Active session '{workspace.active_session_id}' was not found in the global registry.")
    return handle_resume(
        Namespace(
            thread_id=session.thread_id,
            prompt=args.prompt,
            verbose=getattr(args, "verbose", False),
        )
    )
