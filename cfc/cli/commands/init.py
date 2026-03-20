from __future__ import annotations

from argparse import Namespace

from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import print_status, print_success


def handle_init(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()

    result = service.initialize(force=args.force)
    registry.ensure_initialized()

    print_success(f"Initialized CFC workspace at {service.root}")
    print_status(f"Active session id: {result.active_session_id or '-'}")
    print_status(f"Workspace metadata dir: {service.paths.cfc_dir}")
    print_status(f"Global session registry: {registry.paths.sessions_file}")
    return 0
