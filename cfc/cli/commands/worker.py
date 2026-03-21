from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
import secrets

from cfc.cli.commands.resume import run_session_prompt
from cfc.core.app_server import CodexAppServerClient
from cfc.core.codex_config import CodexConfigService
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.session_runtime import DEFAULT_PROFILE, SessionRuntimeService
from cfc.core.system_format import (
    apply_system_format_to_rollout,
    load_system_format_config,
    should_auto_apply_system_format,
    system_format_path,
)
from cfc.core.workspace import WorkspaceService
from cfc.utils.fs import remove_file
from cfc.utils.output import accent, dim, emphasize, print_heading, print_status, print_success, print_warning
from cfc.utils.validation import is_valid_session_name


def handle_worker(args: Namespace) -> int:
    action = getattr(args, "worker_action", None)
    if action == "spawn":
        return _handle_spawn(args)
    if action == "list":
        return _handle_list(args)
    if action == "exec":
        return _handle_exec(args)
    if action == "reset":
        return _handle_reset(args)
    if action == "cleanup":
        return _handle_cleanup(args)
    raise SystemExit("Use 'cfc worker spawn', 'list', 'exec', 'reset', or 'cleanup'.")


def _handle_spawn(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    runtime_service = SessionRuntimeService()
    service.require_initialized()

    workspace_hash = service.get_workspace_hash()
    template = _resolve_subject(registry=registry, workspace_hash=workspace_hash, subject=args.template_subject)
    if template is None:
        raise SystemExit(f"Session or thread '{args.template_subject}' was not found in this workspace.")
    if template.session_kind != "template":
        raise SystemExit(f"Session '{template.session_name or template.thread_id}' is not marked as a template.")

    worker_name = args.name or _generate_worker_name(template)
    if not is_valid_session_name(worker_name):
        raise SystemExit("Invalid worker name. Use letters, numbers, dot, underscore, or dash.")
    if registry.find_session_by_name(workspace_hash=workspace_hash, session_name=worker_name) is not None:
        raise SystemExit(f"Session '{worker_name}' already exists in this workspace.")

    source_runtime = _load_or_create_runtime(runtime_service=runtime_service, session=template)

    client = CodexAppServerClient()
    try:
        client.initialize()
        config = client.resume_thread(template.thread_id)
        forked = client.fork_thread(
            template.thread_id,
            cwd=service.root,
            config=config,
        )
        worker_rollout_path = Path(forked.path).resolve() if forked.path else None
    finally:
        client.close()

    now = datetime.now(timezone.utc).isoformat()
    worker_session = SessionRecord(
        session_id=registry.generate_session_id(workspace_hash),
        session_name=worker_name,
        thread_id=forked.thread_id,
        cwd=str(service.root.resolve()),
        workspace_hash=workspace_hash,
        created_at=now,
        display_name=worker_name,
        path=str(worker_rollout_path) if worker_rollout_path is not None else forked.path,
        source_thread_id=template.thread_id,
        updated_at=now,
        source="cfc_worker_spawn",
        model_provider=forked.model_provider,
        session_kind="worker",
        template_session_id=template.session_id,
        worker_state="idle",
    )

    source_workspace, target_workspace = runtime_service.clone_session_workspace(
        source_session=template,
        target_session=worker_session,
    )
    worker_runtime = runtime_service.build_cloned_runtime_metadata(
        source_runtime=source_runtime,
        target_session=worker_session,
    )
    runtime_service.save_session_runtime(
        session=worker_session,
        metadata=worker_runtime,
    )
    target_format_path = system_format_path(target_workspace)
    if target_format_path.exists() and worker_session.path:
        config = load_system_format_config(target_format_path)
        applied_at = apply_system_format_to_rollout(
            rollout_path=Path(worker_session.path).resolve(),
            thread_id=worker_session.thread_id,
            cwd=Path(worker_session.cwd),
            model_provider=worker_session.model_provider,
            forked_from_id=worker_session.source_thread_id,
            config=config,
        )
        runtime_service.mark_system_format_applied(worker_session, applied_at=applied_at)
    registry.add_session(worker_session)

    print_success(f"Spawned worker {emphasize(worker_name)}")
    print_status(f"Template: {template.session_name or template.thread_id}")
    print_status(f"Session id: {worker_session.session_id}")
    print_status(f"Thread id: {worker_session.thread_id}")
    print_status(f"Worker state: {worker_session.worker_state or '-'}")
    print_status(f"Source workspace: {accent(str(source_workspace.resolve()))}")
    print_status(f"Worker workspace: {accent(str(target_workspace.resolve()))}")
    if worker_rollout_path is not None:
        print_status(f"Rollout: {accent(str(worker_rollout_path))}")
    return 0


def _handle_list(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    service.require_initialized()

    workspace_hash = service.get_workspace_hash()
    sessions = [
        session
        for session in registry.list_sessions_for_workspace(workspace_hash)
        if session.session_kind == "worker"
    ]

    template_filter_id: str | None = None
    template_label: str | None = None
    if getattr(args, "template_subject", None):
        template = _resolve_subject(
            registry=registry,
            workspace_hash=workspace_hash,
            subject=args.template_subject,
        )
        if template is None:
            raise SystemExit(f"Session or thread '{args.template_subject}' was not found in this workspace.")
        template_filter_id = template.session_id
        template_label = template.session_name or template.thread_id
        sessions = [session for session in sessions if session.template_session_id == template_filter_id]

    print_heading(f"Workers in this workspace: {len(sessions)}")
    if template_label:
        print_status(f"Template filter: {template_label}")
    if not sessions:
        print_status("No worker sessions found.")
        return 0

    by_id = {session.session_id: session for session in registry.list_sessions_for_workspace(workspace_hash)}
    for session in sorted(sessions, key=lambda item: item.session_name or item.thread_id):
        template = by_id.get(session.template_session_id or "")
        template_name = template.session_name if template is not None else session.template_session_id or "-"
        print_status(
            f"{emphasize(session.session_name or session.thread_id)}  "
            f"thread={accent(session.thread_id)}  state={session.worker_state or '-'}  "
            f"template={template_name}"
        )
        print_status(dim(f"  workspace={session.cwd}"))
    return 0


def _handle_exec(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    runtime_service = SessionRuntimeService()
    service.require_initialized()

    workspace_hash = service.get_workspace_hash()
    worker = _resolve_subject(registry=registry, workspace_hash=workspace_hash, subject=args.worker_subject)
    if worker is None:
        raise SystemExit(f"Session or thread '{args.worker_subject}' was not found in this workspace.")
    if worker.session_kind != "worker":
        raise SystemExit(f"Session '{worker.session_name or worker.thread_id}' is not a worker.")
    if not worker.template_session_id:
        raise SystemExit(f"Worker '{worker.session_name or worker.thread_id}' is missing its template reference.")

    template = registry.get_session_by_id(worker.template_session_id)
    if template is None:
        raise SystemExit(f"Template session '{worker.template_session_id}' was not found in the global registry.")

    template_runtime = _load_or_create_runtime(runtime_service=runtime_service, session=template)
    worker_runtime, worker_workspace = runtime_service.load_session_runtime(worker)
    template_workspace = runtime_service.session_workspace_path(template)

    if template_runtime.agents_mode == "sync":
        runtime_service.sync_agents_from_thread_workspace(
            session=template,
            runtime=template_runtime,
            session_workspace=template_workspace,
        )
    runtime_service.sync_agents_between_session_workspaces(
        source_workspace=template_workspace,
        target_workspace=worker_workspace,
    )

    copied_format = runtime_service.sync_system_format_between_session_workspaces(
        source_workspace=template_workspace,
        target_workspace=worker_workspace,
    )

    worker_runtime.profile = template_runtime.profile
    worker_runtime.agents_mode = template_runtime.agents_mode
    worker_runtime.system_format_mode = template_runtime.system_format_mode
    worker_runtime.output_schema_path = template_runtime.output_schema_path
    worker_runtime.additional_options = list(template_runtime.additional_options)
    runtime_service.save_session_runtime(session=worker, metadata=worker_runtime)

    if (
        copied_format is not None
        and worker.path
        and worker_runtime.system_format_mode == "auto"
        and should_auto_apply_system_format(
            format_path=copied_format,
            last_applied_at=worker_runtime.system_format_last_applied_at,
        )
    ):
        config = load_system_format_config(copied_format)
        applied_at = apply_system_format_to_rollout(
            rollout_path=Path(worker.path).resolve(),
            thread_id=worker.thread_id,
            cwd=Path(worker.cwd),
            model_provider=worker.model_provider,
            forked_from_id=worker.source_thread_id,
            config=config,
        )
        worker_runtime, _ = runtime_service.mark_system_format_applied(worker, applied_at=applied_at)
        print_status(f"Applied system_format: {copied_format.resolve()}")

    worker.worker_state = "leased"
    registry.save_session(worker)
    result = run_session_prompt(
        runtime_service=runtime_service,
        session=worker,
        runtime=worker_runtime,
        session_workspace=worker_workspace,
        prompt=args.prompt,
        verbose=getattr(args, "verbose", False),
        sync_agents_from_thread_workspace=False,
    )
    worker.worker_state = "done" if result == 0 else "failed"
    worker.updated_at = datetime.now(timezone.utc).isoformat()
    registry.save_session(worker)
    return result


def _handle_cleanup(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    runtime_service = SessionRuntimeService()
    service.require_initialized()

    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()
    worker = _resolve_subject(registry=registry, workspace_hash=workspace_hash, subject=args.worker_subject)
    if worker is None:
        raise SystemExit(f"Session or thread '{args.worker_subject}' was not found in this workspace.")
    if worker.session_kind != "worker":
        raise SystemExit(f"Session '{worker.session_name or worker.thread_id}' is not a worker.")

    archived = _try_archive_thread(worker.thread_id)
    deleted_rollout: str | None = None
    if worker.path:
        remove_file(Path(worker.path))
        deleted_rollout = worker.path
    session_workspace = runtime_service.remove_session_workspace(worker)
    removed = registry.remove_session_by_id(worker.session_id)
    if workspace.active_session_id == worker.session_id:
        service.set_active_session_id(None)

    print_success(f"Cleaned up worker {emphasize(worker.session_name or worker.thread_id)}")
    print_status(f"Archived in app-server: {emphasize('yes') if archived else '-'}")
    if removed is not None:
        print_status(f"Removed session id: {removed.session_id}")
    if deleted_rollout:
        print_status(f"Deleted rollout: {deleted_rollout}")
    print_status(f"Deleted workspace: {accent(str(session_workspace.resolve()))}")
    return 0


def _handle_reset(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    runtime_service = SessionRuntimeService()
    service.require_initialized()

    workspace_hash = service.get_workspace_hash()
    worker = _resolve_subject(registry=registry, workspace_hash=workspace_hash, subject=args.worker_subject)
    if worker is None:
        raise SystemExit(f"Session or thread '{args.worker_subject}' was not found in this workspace.")
    if worker.session_kind != "worker":
        raise SystemExit(f"Session '{worker.session_name or worker.thread_id}' is not a worker.")
    if not worker.path:
        raise SystemExit(f"Worker '{worker.session_name or worker.thread_id}' has no rollout path.")
    if not worker.template_session_id:
        raise SystemExit(f"Worker '{worker.session_name or worker.thread_id}' is missing its template reference.")

    template = registry.get_session_by_id(worker.template_session_id)
    if template is None:
        raise SystemExit(f"Template session '{worker.template_session_id}' was not found in the global registry.")

    template_runtime = _load_or_create_runtime(runtime_service=runtime_service, session=template)
    worker_runtime, worker_workspace = runtime_service.load_session_runtime(worker)
    template_workspace = runtime_service.session_workspace_path(template)

    if template_runtime.agents_mode == "sync":
        runtime_service.sync_agents_from_thread_workspace(
            session=template,
            runtime=template_runtime,
            session_workspace=template_workspace,
        )
    synced_agents = runtime_service.sync_agents_between_session_workspaces(
        source_workspace=template_workspace,
        target_workspace=worker_workspace,
    )
    copied_format = runtime_service.sync_system_format_between_session_workspaces(
        source_workspace=template_workspace,
        target_workspace=worker_workspace,
    )

    worker_runtime.profile = template_runtime.profile
    worker_runtime.agents_mode = template_runtime.agents_mode
    worker_runtime.system_format_mode = template_runtime.system_format_mode
    worker_runtime.output_schema_path = template_runtime.output_schema_path
    worker_runtime.additional_options = list(template_runtime.additional_options)
    runtime_service.save_session_runtime(session=worker, metadata=worker_runtime)

    if copied_format is not None:
        config = load_system_format_config(copied_format)
        applied_at = apply_system_format_to_rollout(
            rollout_path=Path(worker.path).resolve(),
            thread_id=worker.thread_id,
            cwd=Path(worker.cwd),
            model_provider=worker.model_provider,
            forked_from_id=worker.source_thread_id,
            config=config,
            keep_rest=False,
        )
        worker_runtime, _ = runtime_service.mark_system_format_applied(worker, applied_at=applied_at)
    else:
        first_line = _load_rollout_first_line(Path(worker.path).resolve())
        if first_line is None:
            raise SystemExit(f"Worker rollout has no session_meta line to preserve: {worker.path}")
        Path(worker.path).resolve().write_text(first_line + "\n", encoding="utf-8")

    worker.worker_state = "idle"
    worker.updated_at = datetime.now(timezone.utc).isoformat()
    registry.save_session(worker)

    print_success(f"Reset worker {emphasize(worker.session_name or worker.thread_id)}")
    print_status(f"Template: {template.session_name or template.thread_id}")
    print_status(f"Worker state: {worker.worker_state}")
    print_status(f"Rollout: {accent(str(Path(worker.path).resolve()))}")
    print_status(f"System format: {accent(str(copied_format.resolve())) if copied_format is not None else '-'}")
    print_status(f"Synced AGENTS.md: {accent(str(synced_agents.resolve())) if synced_agents is not None else '-'}")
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


def _load_or_create_runtime(
    *,
    runtime_service: SessionRuntimeService,
    session: SessionRecord,
):
    try:
        runtime, _ = runtime_service.load_session_runtime(session)
        return runtime
    except SystemExit:
        config_service = CodexConfigService(Path(session.cwd))
        profile_info = config_service.read_profiles()
        runtime, _ = runtime_service.ensure_session_runtime(
            session=session,
            workspace_root=Path(session.cwd),
            default_profile=profile_info.effective_profile or DEFAULT_PROFILE,
        )
        return runtime


def _generate_worker_name(template: SessionRecord) -> str:
    base = template.session_name or "template"
    return f"{base}-worker-{secrets.token_hex(2)}"


def _try_archive_thread(thread_id: str) -> bool:
    try:
        client = CodexAppServerClient()
    except FileNotFoundError as exc:
        print_warning(str(exc))
        return False

    try:
        client.initialize()
        client.archive_thread(thread_id)
        return True
    except Exception as exc:
        print_warning(f"Could not archive thread '{thread_id}' in Codex app-server: {exc}")
        return False
    finally:
        client.close()


def _load_rollout_first_line(path: Path) -> str | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.rstrip("\r\n")
            if line.strip():
                return line
    return None
