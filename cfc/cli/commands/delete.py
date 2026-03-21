from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from cfc.core.app_server import CodexAppServerClient
from cfc.core.session_registry import GlobalSessionRegistry
from cfc.core.workspace import WorkspaceService
from cfc.utils.fs import remove_file
from cfc.utils.output import accent, emphasize, print_status, print_success, print_warning


def handle_delete(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    registry = GlobalSessionRegistry()
    service.require_initialized()

    if args.thread_index is None:
        raise SystemExit("Thread delete requires '--idx <cached_idx>'. Run 'cfc list -t' first.")

    cache_entry = _resolve_cached_entry(service, args.thread_index)
    thread_id = str(cache_entry["thread_id"])
    workspace = service.load_workspace_metadata()
    workspace_hash = service.get_workspace_hash()
    record = registry.find_session_by_thread_id(workspace_hash=workspace_hash, thread_id=thread_id)
    if record is None:
        for item in registry.list_sessions():
            if item.thread_id == thread_id:
                record = item
                break

    archived = _try_archive_thread(thread_id)

    deleted_path: str | None = None
    removed_session_id: str | None = None

    cache_path = cache_entry.get("path")
    if isinstance(cache_path, str) and cache_path:
        remove_file(Path(cache_path))
        deleted_path = cache_path

    if record is not None:
        if deleted_path is None and record.path:
            remove_file(Path(record.path))
            deleted_path = record.path

        removed = registry.remove_session_by_id(record.session_id)
        if removed is not None:
            removed_session_id = removed.session_id
            if workspace.active_session_id == removed.session_id:
                service.set_active_session_id(None)

    print_success(f"Deleted thread {emphasize(thread_id)} from cached index {accent(str(args.thread_index))}")
    print_status(f"Archived in app-server: {emphasize('yes') if archived else '-'}")
    if removed_session_id is not None:
        print_status(f"Removed indexed record: {removed_session_id}")
    if deleted_path is not None:
        print_status(f"Deleted rollout: {deleted_path}")
    return 0


def _resolve_cached_entry(service: WorkspaceService, index: int) -> dict[str, object]:
    data = service.load_thread_list_cache()
    threads = data.get("threads")
    if not isinstance(threads, list) or not threads:
        raise SystemExit("Thread list cache is empty. Run 'cfc list -t' after opening threads.")

    for item in threads:
        if not isinstance(item, dict):
            continue
        if item.get("index") == index:
            thread_id = item.get("thread_id")
            if isinstance(thread_id, str) and thread_id:
                return item
            break
    raise SystemExit(f"Thread cache index {index} was not found.")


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
