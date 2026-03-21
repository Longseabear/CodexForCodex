from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

from cfc.core.app_server import CodexAppServerClient
from cfc.core.rollouts import parse_rollout_file, write_minimal_session_meta_rollout
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import emphasize, print_status, print_success
from cfc.utils.validation import is_valid_session_name


def handle_add(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()

    session_name = args.session_name
    if not is_valid_session_name(session_name):
        raise SystemExit(
            "Invalid session name. Use letters, numbers, dot, underscore, or dash."
        )

    source_thread_id = getattr(args, "thread_id", None)
    thread_index = getattr(args, "thread_index", None)
    if source_thread_id is not None and thread_index is not None:
        raise SystemExit("Use either a source thread id or --idx, not both.")

    service.require_initialized()
    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()
    cwd = str(service.root.resolve())

    if registry.find_session_by_name(workspace_hash=workspace_hash, session_name=session_name) is not None:
        raise SystemExit(f"Session '{session_name}' already exists in this workspace.")

    client = CodexAppServerClient()
    try:
        client.initialize()
        resolved_source_thread_id = _resolve_source_thread_id(
            service=service,
            explicit_thread_id=source_thread_id,
            thread_index=thread_index,
        )
        if resolved_source_thread_id is None:
            forked = client.start_thread(cwd=service.root)
            if not forked.path:
                raise SystemExit("thread/start returned no rollout path for the new thread.")
            created_rollout_path = write_minimal_session_meta_rollout(
                rollout_path=Path(forked.path),
                thread_id=forked.thread_id,
                cwd=service.root,
                originator="cfc",
                source="cli",
                model_provider=forked.model_provider or "openai",
            )
        else:
            config = client.resume_thread(resolved_source_thread_id)
            forked = client.fork_thread(
                resolved_source_thread_id,
                cwd=service.root,
                config=config,
            )
            created_rollout_path = Path(forked.path).resolve() if forked.path else None
    finally:
        client.close()

    session = SessionRecord(
        session_id=registry.generate_session_id(workspace_hash),
        session_name=session_name,
        thread_id=forked.thread_id,
        cwd=cwd,
        workspace_hash=workspace_hash,
        created_at=datetime.now(timezone.utc).isoformat(),
        display_name=session_name,
        path=str(created_rollout_path) if created_rollout_path is not None else forked.path,
        source_thread_id=resolved_source_thread_id,
        updated_at=datetime.now(timezone.utc).isoformat(),
        source="cfc_add",
        model_provider=forked.model_provider,
    )
    registry.add_session(session)

    print_success(f"Created session {emphasize(session_name)}")
    print_status(f"Session id: {session.session_id}")
    if resolved_source_thread_id is None:
        print_status(f"Created thread: {forked.thread_id}")
        print_status(f"Created rollout: {created_rollout_path}")
    else:
        print_status(f"Source thread: {resolved_source_thread_id}")
        print_status(f"Forked thread: {forked.thread_id}")
    return 0


def _resolve_source_thread_id(
    *,
    service: WorkspaceService,
    explicit_thread_id: str | None,
    thread_index: int | None,
) -> str | None:
    if explicit_thread_id is not None:
        return explicit_thread_id
    if thread_index is not None:
        entry = service.resolve_cached_thread_entry(thread_index)
        cached_thread_id = entry.get("thread_id")
        if isinstance(cached_thread_id, str) and cached_thread_id:
            path = entry.get("path")
            if isinstance(path, str) and path:
                rollout = parse_rollout_file(Path(path))
                if rollout is not None and rollout.thread_id:
                    return rollout.thread_id
            return cached_thread_id
    return None
