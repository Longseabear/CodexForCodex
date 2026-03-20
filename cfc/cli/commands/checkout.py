from __future__ import annotations

from argparse import Namespace

from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import emphasize, print_status, print_success


def handle_checkout(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    service.require_initialized()

    workspace_hash = service.get_workspace_hash()
    matched = registry.find_session_by_name(
        workspace_hash=workspace_hash,
        session_name=args.session_name,
    )
    if matched is None:
        raise SystemExit(f"Session '{args.session_name}' was not found in this workspace.")

    service.set_active_session_id(matched.session_id)
    print_success(f"Active session set to {emphasize(args.session_name)}")
    print_status(f"Session id: {matched.session_id}")
    print_status(f"Thread id: {matched.thread_id}")
    return 0
