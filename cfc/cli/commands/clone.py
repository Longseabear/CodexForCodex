from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

from cfc.core.app_server import CodexAppServerClient
from cfc.core.codex_config import CodexConfigService
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.session_runtime import DEFAULT_PROFILE, SessionRuntimeService
from cfc.core.system_format import (
    apply_system_format_to_rollout,
    load_system_format_config,
    system_format_path,
)
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import accent, emphasize, print_status, print_success
from cfc.utils.validation import is_valid_session_name


def handle_clone(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    runtime_service = SessionRuntimeService()
    service.require_initialized()

    source_subject = args.source
    target_session_name = args.session_name
    if not is_valid_session_name(target_session_name):
        raise SystemExit("Invalid session name. Use letters, numbers, dot, underscore, or dash.")

    workspace_hash = service.get_workspace_hash()
    source_session = _resolve_subject(
        registry=registry,
        workspace_hash=workspace_hash,
        subject=source_subject,
    )
    if source_session is None:
        raise SystemExit(f"Session or thread '{source_subject}' was not found in this workspace.")

    if registry.find_session_by_name(workspace_hash=workspace_hash, session_name=target_session_name) is not None:
        raise SystemExit(f"Session '{target_session_name}' already exists in this workspace.")

    source_runtime = _load_or_create_source_runtime(
        runtime_service=runtime_service,
        source_session=source_session,
    )

    client = CodexAppServerClient()
    try:
        client.initialize()
        config = client.resume_thread(source_session.thread_id)
        forked = client.fork_thread(
            source_session.thread_id,
            cwd=service.root,
            config=config,
        )
        cloned_rollout_path = Path(forked.path).resolve() if forked.path else None
    finally:
        client.close()

    now = datetime.now(timezone.utc).isoformat()
    target_session = SessionRecord(
        session_id=registry.generate_session_id(workspace_hash),
        session_name=target_session_name,
        thread_id=forked.thread_id,
        cwd=str(service.root.resolve()),
        workspace_hash=workspace_hash,
        created_at=now,
        display_name=target_session_name,
        path=str(cloned_rollout_path) if cloned_rollout_path is not None else forked.path,
        source_thread_id=source_session.thread_id,
        updated_at=now,
        source="cfc_clone",
        model_provider=forked.model_provider,
    )

    source_workspace, target_workspace = runtime_service.clone_session_workspace(
        source_session=source_session,
        target_session=target_session,
    )
    cloned_runtime = runtime_service.build_cloned_runtime_metadata(
        source_runtime=source_runtime,
        target_session=target_session,
    )
    runtime_service.save_session_runtime(
        session=target_session,
        metadata=cloned_runtime,
    )
    target_format_path = system_format_path(target_workspace)
    if target_format_path.exists() and target_session.path:
        config = load_system_format_config(target_format_path)
        applied_at = apply_system_format_to_rollout(
            rollout_path=Path(target_session.path).resolve(),
            thread_id=target_session.thread_id,
            cwd=Path(target_session.cwd),
            model_provider=target_session.model_provider,
            forked_from_id=target_session.source_thread_id,
            config=config,
        )
        runtime_service.mark_system_format_applied(target_session, applied_at=applied_at)
    registry.add_session(target_session)

    print_success(f"Cloned session {emphasize(target_session_name)}")
    print_status(f"Source session: {source_session.session_name or source_session.thread_id}")
    print_status(f"Source thread: {source_session.thread_id}")
    print_status(f"Forked thread: {target_session.thread_id}")
    print_status(f"Cloned rollout: {cloned_rollout_path or '-'}")
    print_status(f"Session id: {target_session.session_id}")
    print_status(f"Source workspace: {accent(str(source_workspace.resolve()))}")
    print_status(f"Cloned workspace: {accent(str(target_workspace.resolve()))}")
    if target_format_path.exists():
        print_status(f"Cloned system format: {accent(str(target_format_path.resolve()))}")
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


def _load_or_create_source_runtime(
    *,
    runtime_service: SessionRuntimeService,
    source_session: SessionRecord,
):
    try:
        source_runtime, _ = runtime_service.load_session_runtime(source_session)
        return source_runtime
    except SystemExit:
        config_service = CodexConfigService(Path(source_session.cwd))
        profile_info = config_service.read_profiles()
        source_runtime, _ = runtime_service.ensure_session_runtime(
            session=source_session,
            workspace_root=Path(source_session.cwd),
            default_profile=profile_info.effective_profile or DEFAULT_PROFILE,
        )
        return source_runtime
