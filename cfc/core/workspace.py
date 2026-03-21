from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path

from cfc.core.app_server import CodexThreadSummary
from cfc.core.metadata import WorkspaceMetadata
from cfc.utils.fs import ensure_directory, read_json, remove_tree, write_json


@dataclass(slots=True)
class WorkspacePaths:
    root: Path

    @property
    def cfc_dir(self) -> Path:
        return self.root / ".cfc"

    @property
    def legacy_c2c_dir(self) -> Path:
        return self.root / ".c2c"

    @property
    def workspace_file(self) -> Path:
        return self.cfc_dir / "workspace.json"

    @property
    def cache_dir(self) -> Path:
        return self.cfc_dir / "cache"

    @property
    def thread_list_cache_file(self) -> Path:
        return self.cache_dir / "thread_list.json"


@dataclass(slots=True)
class WorkspaceService:
    root: Path

    @classmethod
    def for_current_directory(cls) -> "WorkspaceService":
        return cls(root=Path.cwd())

    @property
    def paths(self) -> WorkspacePaths:
        return WorkspacePaths(self.root)

    def initialize(self, force: bool = False) -> WorkspaceMetadata:
        paths = self.paths

        if paths.cfc_dir.exists() and not force:
            raise SystemExit(
                "CFC is already initialized in this workspace. Use 'cfc init --force' to reinitialize."
            )

        if paths.cfc_dir.exists() and force:
            remove_tree(paths.cfc_dir)

        ensure_directory(paths.cache_dir)

        workspace = WorkspaceMetadata()
        write_json(paths.workspace_file, workspace.to_dict())
        return workspace

    def require_initialized(self) -> None:
        if not self.paths.workspace_file.exists():
            raise SystemExit(
                "CFC is not initialized in this workspace. Run 'cfc init' first."
            )

    def load_workspace_metadata(self) -> WorkspaceMetadata:
        self.require_initialized()
        return WorkspaceMetadata.from_dict(read_json(self.paths.workspace_file))

    def save_workspace_metadata(self, workspace: WorkspaceMetadata) -> WorkspaceMetadata:
        self.require_initialized()
        workspace.version = max(workspace.version, 4)
        write_json(self.paths.workspace_file, workspace.to_dict())
        return workspace

    def set_active_session_id(self, session_id: str | None) -> WorkspaceMetadata:
        workspace = self.load_workspace_metadata()
        workspace.active_session_id = session_id
        return self.save_workspace_metadata(workspace)

    def save_thread_list_cache(
        self,
        threads: list[CodexThreadSummary],
        *,
        sort_key: str = "updated_at",
    ) -> None:
        self.require_initialized()
        ensure_directory(self.paths.cache_dir)

        payload = {
            "workspace": str(self.root.resolve()),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "sort_key": sort_key,
            "threads": [
                {
                    "index": index,
                    "thread_id": thread.thread_id,
                    "name": thread.name,
                    "preview": thread.preview,
                    "model_provider": thread.model_provider,
                    "status": thread.status,
                    "updated_at": thread.updated_at,
                    "path": thread.path,
                }
                for index, thread in enumerate(threads)
            ],
        }
        write_json(self.paths.thread_list_cache_file, payload)

    def load_thread_list_cache(self) -> dict[str, object]:
        self.require_initialized()
        cache_file = self.paths.thread_list_cache_file
        if not cache_file.exists():
            raise SystemExit("Thread list cache not found. Run 'cfc list -t' first.")
        data = read_json(cache_file)
        workspace = data.get("workspace")
        if workspace != str(self.root.resolve()):
            raise SystemExit("Thread list cache does not match this workspace. Run 'cfc list -t' again.")
        return data

    def resolve_cached_thread_index(self, index: int) -> str:
        entry = self.resolve_cached_thread_entry(index)
        thread_id = entry.get("thread_id")
        if isinstance(thread_id, str) and thread_id:
            return thread_id
        raise SystemExit(f"Thread cache index {index} was not found.")

    def resolve_cached_thread_entry(self, index: int) -> dict[str, object]:
        data = self.load_thread_list_cache()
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
        raise SystemExit(f"Thread cache index {index} was not found.")

    def get_workspace_hash(self, length: int = 6) -> str:
        digest = hashlib.sha256(str(self.root.resolve()).encode("utf-8")).hexdigest()
        return digest[:length]
