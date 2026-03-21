from __future__ import annotations

from argparse import Namespace
import shutil
from pathlib import Path

from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.session_runtime import SessionRuntimeService
from cfc.core.system_format import (
    apply_system_format_to_rollout,
    load_system_format_config,
    system_format_path,
    write_default_system_format,
)
from cfc.core.workspace import WorkspaceService
from cfc.utils.fs import remove_file
from cfc.utils.output import accent, emphasize, print_status, print_success


def handle_system_format(args: Namespace) -> int:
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
    runtime, session_workspace = runtime_service.load_session_runtime(session)
    format_path = system_format_path(session_workspace).resolve()

    mode = getattr(args, "mode", None)
    if mode:
        return _handle_mode(runtime_service=runtime_service, session=session, mode=mode, format_path=format_path)

    action = getattr(args, "system_format_action", None)
    if action == "init":
        return _handle_init(format_path=format_path)
    if action == "clear":
        return _handle_clear(format_path=format_path)
    if action == "clone":
        source_path = Path(args.source_path).expanduser().resolve()
        return _handle_clone(format_path=format_path, source_path=source_path)
    if action == "apply":
        return _handle_apply(
            runtime_service=runtime_service,
            session=session,
            format_path=format_path,
            reset=getattr(args, "reset", False),
        )

    raise SystemExit(
        "Use 'cfc system_format init', 'clear', 'clone <path>', 'apply', or '--mode {auto|manual}'."
    )


def _handle_mode(
    *,
    runtime_service: SessionRuntimeService,
    session,
    mode: str,
    format_path: Path,
) -> int:
    runtime_service.update_system_format_mode(session, mode)
    print_success(f"Updated {emphasize('system_format mode')}")
    print_status(f"Mode: {mode}")
    print_status(f"Path: {accent(str(format_path))}")
    return 0


def _handle_init(*, format_path: Path) -> int:
    if not format_path.exists():
        write_default_system_format(format_path)
        print_success(f"Created {emphasize('system_format.toml')}")
    else:
        print_success(f"Loaded existing {emphasize('system_format.toml')}")
    print_status(f"Path: {accent(str(format_path))}")
    return 0


def _handle_clear(*, format_path: Path) -> int:
    remove_file(format_path)
    print_success(f"Cleared {emphasize('system_format.toml')}")
    print_status(f"Path: {accent(str(format_path))}")
    return 0


def _handle_clone(*, format_path: Path, source_path: Path) -> int:
    if not source_path.exists():
        raise SystemExit(f"Source file was not found: {source_path}")
    if not source_path.is_file():
        raise SystemExit(f"Source path is not a file: {source_path}")

    format_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source_path, format_path)
    print_success(f"Cloned format into {emphasize('system_format.toml')}")
    print_status(f"Source: {accent(str(source_path))}")
    print_status(f"Path: {accent(str(format_path))}")
    return 0


def _handle_apply(
    *,
    runtime_service: SessionRuntimeService,
    session,
    format_path: Path,
    reset: bool,
) -> int:
    if not format_path.exists():
        raise SystemExit(f"System format file was not found: {format_path}")
    if not session.path:
        raise SystemExit(f"Session rollout path is missing for '{session.session_name or session.thread_id}'.")

    config = load_system_format_config(format_path)
    applied_at = apply_system_format_to_rollout(
        rollout_path=Path(session.path).resolve(),
        thread_id=session.thread_id,
        cwd=Path(session.cwd),
        model_provider=session.model_provider,
        forked_from_id=session.source_thread_id,
        config=config,
        keep_rest=not reset,
    )
    runtime_service.mark_system_format_applied(session, applied_at=applied_at)
    print_success(f"Applied {emphasize('system_format.toml')}")
    print_status(f"Path: {accent(str(format_path))}")
    print_status(f"Rollout: {accent(str(Path(session.path).resolve()))}")
    print_status(f"Reset rollout: {emphasize('yes') if reset else '-'}")
    return 0
