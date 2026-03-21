from __future__ import annotations

from argparse import Namespace
from pathlib import Path
import subprocess

from cfc.core.codex_adapter import CodexAdapter
from cfc.core.codex_config import CodexConfigService
from cfc.core.session_runtime import DEFAULT_PROFILE, SessionRuntimeService
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.system_format import (
    apply_system_format_to_rollout,
    load_system_format_config,
    should_auto_apply_system_format,
    system_format_path,
)
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import print_status


def handle_resume(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    service.require_initialized()

    registry = GlobalSessionRegistry()
    workspace_hash = service.get_workspace_hash()
    session = registry.find_session_by_thread_id(
        workspace_hash=workspace_hash,
        thread_id=args.thread_id,
    )
    if session is None:
        raise SystemExit(f"Thread '{args.thread_id}' was not found in this workspace.")

    return resume_session_prompt(
        service=service,
        session=session,
        prompt=args.prompt,
        verbose=getattr(args, "verbose", False),
    )


def resume_session_prompt(
    *,
    service: WorkspaceService,
    session: SessionRecord,
    prompt: str,
    verbose: bool = False,
) -> int:
    runtime_service = SessionRuntimeService()
    try:
        runtime, session_workspace = runtime_service.load_session_runtime(session)
    except SystemExit:
        config_service = CodexConfigService(Path(session.cwd))
        profile_info = config_service.read_profiles()
        runtime, session_workspace = runtime_service.ensure_session_runtime(
            session=session,
            workspace_root=service.root,
            default_profile=profile_info.effective_profile or DEFAULT_PROFILE,
        )

    return run_session_prompt(
        runtime_service=runtime_service,
        session=session,
        runtime=runtime,
        session_workspace=session_workspace,
        prompt=prompt,
        verbose=verbose,
    )


def run_session_prompt(
    *,
    runtime_service: SessionRuntimeService,
    session: SessionRecord,
    runtime,
    session_workspace: Path,
    prompt: str,
    verbose: bool = False,
    sync_agents_from_thread_workspace: bool = True,
) -> int:
    synced_agents_path = None
    if sync_agents_from_thread_workspace:
        synced_agents_path = runtime_service.sync_agents_from_thread_workspace(
            session=session,
            runtime=runtime,
            session_workspace=session_workspace,
        )
    _maybe_auto_apply_system_format(
        runtime_service=runtime_service,
        session=session,
        runtime=runtime,
        session_workspace=session_workspace,
    )

    adapter = CodexAdapter()
    resolved_profile = runtime.profile.strip() if runtime.profile else DEFAULT_PROFILE
    profile_arg = None if resolved_profile == DEFAULT_PROFILE else resolved_profile

    print_status(f"Session workspace: {session_workspace.resolve()}")
    print_status(f"Workdirectory: {Path(session.cwd).resolve()}")
    print_status(f"Thread id: {session.thread_id}")
    print_status(f"Profile: {resolved_profile}")
    print_status(f"AGENTS mode: {runtime.agents_mode}")
    if synced_agents_path is not None:
        print_status(f"Synced AGENTS.md: {synced_agents_path.resolve()}")
    else:
        print_status("Synced AGENTS.md: -")
    if runtime.output_schema_path:
        print_status(f"Output schema: {runtime.output_schema_path}")
    else:
        print_status("Output schema: -")

    preview_command = adapter.build_resume_command(
        prompt=prompt,
        session_workspace=session_workspace,
        workdirectory_path=Path(session.cwd),
        thread_id=session.thread_id,
        profile=profile_arg,
        output_schema_path=runtime.output_schema_path or None,
        additional_options=runtime.additional_options,
    )
    if verbose:
        print_status(f"Command: {subprocess.list2cmdline(preview_command)}")

    result = adapter.exec_resume(
        prompt=prompt,
        session_workspace=session_workspace,
        workdirectory_path=Path(session.cwd),
        thread_id=session.thread_id,
        profile=profile_arg,
        output_schema_path=runtime.output_schema_path or None,
        additional_options=runtime.additional_options,
    )
    return result.returncode


def _maybe_auto_apply_system_format(
    *,
    runtime_service: SessionRuntimeService,
    session,
    runtime,
    session_workspace: Path,
) -> None:
    if runtime.system_format_mode != "auto":
        return
    if not session.path:
        return

    format_path = system_format_path(session_workspace)
    if not should_auto_apply_system_format(
        format_path=format_path,
        last_applied_at=runtime.system_format_last_applied_at,
    ):
        return

    config = load_system_format_config(format_path)
    applied_at = apply_system_format_to_rollout(
        rollout_path=Path(session.path).resolve(),
        thread_id=session.thread_id,
        cwd=Path(session.cwd),
        model_provider=session.model_provider,
        forked_from_id=session.source_thread_id,
        config=config,
    )
    runtime_service.mark_system_format_applied(session, applied_at=applied_at)
    print_status(f"Applied system_format: {format_path.resolve()}")
