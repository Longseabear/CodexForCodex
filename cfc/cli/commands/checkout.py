from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from cfc.core.codex_config import CodexConfigService
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.session_runtime import DEFAULT_PROFILE, SessionRuntimeService
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import accent, emphasize, print_status, print_success


def handle_checkout(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    runtime_service = SessionRuntimeService()
    service.require_initialized()

    workspace_hash = service.get_workspace_hash()
    matched = _resolve_subject(
        registry=registry,
        workspace_hash=workspace_hash,
        subject=args.subject,
    )
    if matched is None:
        raise SystemExit(f"Session or thread '{args.subject}' was not found in this workspace.")

    config_service = CodexConfigService(Path(matched.cwd))
    profile_info = config_service.read_profiles()
    runtime, session_workspace = runtime_service.ensure_session_runtime(
        session=matched,
        workspace_root=service.root,
        profile_override=getattr(args, "profile", None),
        default_profile=profile_info.effective_profile or DEFAULT_PROFILE,
    )

    service.set_active_session_id(matched.session_id)
    label = matched.session_name or matched.display_name or matched.thread_id
    print_success(f"Active session set to {emphasize(label)}")
    print_status(f"Session id: {matched.session_id}")
    print_status(f"Thread id: {matched.thread_id}")
    print_status(f"Profile: {runtime.profile}")
    print_status(f"Session workspace: {accent(str(session_workspace))}")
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
