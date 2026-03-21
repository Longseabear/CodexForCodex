from __future__ import annotations

from argparse import Namespace
import shutil
from pathlib import Path

from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.session_runtime import SessionRuntimeService
from cfc.core.workspace import WorkspaceService
from cfc.utils.fs import ensure_directory, remove_file
from cfc.utils.output import accent, emphasize, print_status, print_success


def handle_system_prompt(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    service.require_initialized()

    workspace = service.load_workspace_metadata()
    if not workspace.active_session_id:
        raise SystemExit("No active session is selected in this workspace. Run 'cfc checkout' first.")

    registry = GlobalSessionRegistry()
    session = registry.get_session_by_id(workspace.active_session_id)
    if session is None:
        raise SystemExit(f"Active session '{workspace.active_session_id}' was not found in the global registry.")

    runtime_service = SessionRuntimeService()
    _, session_workspace = runtime_service.load_session_runtime(session)
    ensure_directory(session_workspace)
    agents_path = session_workspace / "AGENTS.md"

    mode = getattr(args, "mode", None)
    if mode:
        return _handle_mode(runtime_service=runtime_service, session=session, mode=mode, agents_path=agents_path)

    action = getattr(args, "system_prompt_action", None)
    if action == "init":
        return _handle_init(runtime_service=runtime_service, session=session, agents_path=agents_path)
    if action == "clear":
        return _handle_clear(runtime_service=runtime_service, session=session, agents_path=agents_path)
    if action == "clone":
        source_path = Path(args.source_path).expanduser().resolve()
        return _handle_clone(
            runtime_service=runtime_service,
            session=session,
            agents_path=agents_path,
            source_path=source_path,
        )

    raise SystemExit("Use 'cfc system_prompt init', 'clear', 'clone <path>', or '--mode {sync|manual}'.")


def _handle_mode(*, runtime_service: SessionRuntimeService, session, mode: str, agents_path: Path) -> int:
    runtime_service.update_agents_mode(session, mode)
    print_success(f"Updated {emphasize('AGENTS mode')}")
    print_status(f"Mode: {mode}")
    print_status(f"Path: {accent(str(agents_path.resolve()))}")
    return 0


def _handle_init(*, runtime_service: SessionRuntimeService, session, agents_path: Path) -> int:
    if not agents_path.exists():
        agents_path.write_text("", encoding="utf-8")
        print_success(f"Created {emphasize('AGENTS.md')}")
    else:
        print_success(f"Loaded existing {emphasize('AGENTS.md')}")
    runtime_service.update_agents_mode(session, "manual")
    print_status(f"Path: {accent(str(agents_path.resolve()))}")
    print_status("AGENTS mode: manual")
    return 0


def _handle_clear(*, runtime_service: SessionRuntimeService, session, agents_path: Path) -> int:
    remove_file(agents_path)
    runtime_service.update_agents_mode(session, "sync")
    print_success(f"Cleared {emphasize('AGENTS.md')}")
    print_status(f"Path: {accent(str(agents_path.resolve()))}")
    print_status("AGENTS mode: sync")
    return 0


def _handle_clone(*, runtime_service: SessionRuntimeService, session, agents_path: Path, source_path: Path) -> int:
    if not source_path.exists():
        raise SystemExit(f"Source file was not found: {source_path}")
    if not source_path.is_file():
        raise SystemExit(f"Source path is not a file: {source_path}")

    shutil.copyfile(source_path, agents_path)
    runtime_service.update_agents_mode(session, "manual")
    print_success(f"Cloned system prompt into {emphasize('AGENTS.md')}")
    print_status(f"Source: {accent(str(source_path))}")
    print_status(f"Path: {accent(str(agents_path.resolve()))}")
    print_status("AGENTS mode: manual")
    return 0
