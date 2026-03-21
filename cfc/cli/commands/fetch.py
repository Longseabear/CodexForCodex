from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

from cfc.core.rollouts import iter_rollout_paths, parse_rollout_file
from cfc.core.session import SessionRecord
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.utils.output import accent, emphasize, print_status, print_success


def handle_fetch(args: Namespace) -> int:
    registry = GlobalSessionRegistry()
    registry.ensure_initialized()

    now = datetime.now(timezone.utc)
    full_scan = bool(getattr(args, "full", False))
    last_search_time = None if full_scan else registry.get_last_search_time()
    search_start = registry.search_window_start(last_search_time)
    session_root = Path.home() / ".codex" / "sessions"

    scanned = 0
    imported = 0
    updated = 0

    for rollout_path in iter_rollout_paths(session_root, search_start):
        scanned += 1
        record = _build_session_from_rollout(registry=registry, rollout_path=rollout_path)
        if record is None:
            continue
        existing = registry.find_session_by_thread_id(
            workspace_hash=record.workspace_hash,
            thread_id=record.thread_id,
        )
        registry.upsert_fetched_session(record)
        if existing is None:
            imported += 1
        else:
            updated += 1

    registry.set_last_search_time(now)

    print_success(f"Fetched rollout sessions into {accent(str(registry.paths.workspaces_dir))}")
    print_status(f"Scan mode: {emphasize('full')}" if full_scan else f"Scan mode: {accent('incremental')}")
    print_status(f"Search window start: {search_start.isoformat() if search_start is not None else '-'}")
    print_status(f"Scanned rollouts: {scanned}")
    print_status(f"Imported sessions: {imported}")
    print_status(f"Updated sessions: {updated}")
    print_status(f"Current workspace hash: {emphasize(registry.compute_workspace_hash(Path.cwd()))}")
    return 0


def _build_session_from_rollout(
    *,
    registry: GlobalSessionRegistry,
    rollout_path: Path,
) -> SessionRecord | None:
    rollout = parse_rollout_file(rollout_path)
    if rollout is None:
        return None

    workspace_hash = registry.compute_workspace_hash(rollout.cwd)
    existing = registry.find_session_by_thread_id(
        workspace_hash=workspace_hash,
        thread_id=rollout.thread_id,
    )
    session_id = existing.session_id if existing is not None else f"{workspace_hash}\\{rollout.thread_id}"
    session_name = existing.session_name if existing is not None else None
    display_name = existing.display_name if existing is not None and existing.session_name is not None else None
    if not display_name:
        display_name = rollout.preview or rollout.thread_id

    return SessionRecord(
        session_id=session_id,
        session_name=session_name,
        thread_id=rollout.thread_id,
        cwd=rollout.cwd,
        workspace_hash=workspace_hash,
        created_at=rollout.created_at,
        display_name=display_name,
        path=str(rollout_path),
        source_thread_id=existing.source_thread_id if existing is not None else None,
        updated_at=rollout.updated_at,
        preview=rollout.preview,
        source=rollout.source,
        model_provider=rollout.model_provider,
    )
