from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import os
import secrets

from cfc.core.session import SessionRecord
from cfc.utils.fs import ensure_directory, read_json, remove_file, write_json


@dataclass(slots=True)
class GlobalRegistryPaths:
    root: Path

    @property
    def state_file(self) -> Path:
        return self.root / "state.json"

    @property
    def workspaces_dir(self) -> Path:
        return self.root / "workspaces"

    def workspace_dir(self, workspace_hash: str) -> Path:
        return self.workspaces_dir / workspace_hash

    def session_file(self, workspace_hash: str, thread_id: str) -> Path:
        return self.workspace_dir(workspace_hash) / f"{thread_id}.json"


class GlobalSessionRegistry:
    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            local_app_data = os.environ.get("LOCALAPPDATA")
            if local_app_data:
                root = Path(local_app_data) / "cfc"
            else:
                root = Path.home() / "AppData" / "Local" / "cfc"
        self.paths = GlobalRegistryPaths(root=root)
        self._initialized = False
        self._migrating = False

    def ensure_initialized(self) -> None:
        if self._initialized:
            return
        ensure_directory(self.paths.root)
        ensure_directory(self.paths.workspaces_dir)
        if not self.paths.state_file.exists():
            write_json(
                self.paths.state_file,
                {
                    "version": 1,
                    "last_search_time": None,
                },
            )
        self._migrate_legacy_sessions_file()
        self._initialized = True

    def list_sessions(self) -> list[SessionRecord]:
        self.ensure_initialized()
        sessions: list[SessionRecord] = []
        for path in self.paths.workspaces_dir.glob("*/*.json"):
            try:
                sessions.append(SessionRecord.from_dict(read_json(path)))
            except Exception:
                continue
        return sessions

    def save_session(self, session: SessionRecord) -> None:
        self.ensure_initialized()
        write_json(
            self.paths.session_file(session.workspace_hash, session.thread_id),
            session.to_dict(),
        )

    def add_session(self, session: SessionRecord) -> None:
        self.save_session(session)

    def upsert_fetched_session(self, session: SessionRecord) -> None:
        existing = self.find_session_by_thread_id(
            workspace_hash=session.workspace_hash,
            thread_id=session.thread_id,
        )
        if existing is not None:
            session.session_id = existing.session_id
            session.session_name = existing.session_name
            if existing.session_name is not None and existing.display_name and (
                session.display_name is None or session.display_name == session.thread_id
            ):
                session.display_name = existing.display_name
            if existing.source_thread_id and session.source_thread_id is None:
                session.source_thread_id = existing.source_thread_id
            session.session_kind = existing.session_kind
            session.template_session_id = existing.template_session_id
            session.worker_state = existing.worker_state
        self.save_session(session)

    def remove_session_by_id(self, session_id: str) -> SessionRecord | None:
        for session in self.list_sessions():
            if session.session_id != session_id:
                continue
            remove_file(self.paths.session_file(session.workspace_hash, session.thread_id))
            return session
        return None

    def get_session_by_id(self, session_id: str) -> SessionRecord | None:
        for session in self.list_sessions():
            if session.session_id == session_id:
                return session
        return None

    def list_sessions_for_workspace(self, workspace_hash: str) -> list[SessionRecord]:
        self.ensure_initialized()
        workspace_dir = self.paths.workspace_dir(workspace_hash)
        if not workspace_dir.exists():
            return []
        sessions: list[SessionRecord] = []
        for path in workspace_dir.glob("*.json"):
            try:
                sessions.append(SessionRecord.from_dict(read_json(path)))
            except Exception:
                continue
        return sessions

    def find_session_by_name(
        self,
        *,
        workspace_hash: str,
        session_name: str,
    ) -> SessionRecord | None:
        for session in self.list_sessions_for_workspace(workspace_hash):
            if session.session_name == session_name:
                return session
            if session.thread_id == session_name:
                return session
        return None

    def find_session_by_thread_id(
        self,
        *,
        workspace_hash: str,
        thread_id: str,
    ) -> SessionRecord | None:
        for session in self.list_sessions_for_workspace(workspace_hash):
            if session.thread_id == thread_id:
                return session
        return None

    def generate_session_id(self, workspace_hash: str) -> str:
        existing_ids = {session.session_id for session in self.list_sessions()}
        while True:
            candidate = f"{workspace_hash}\\{secrets.token_hex(3)}"
            if candidate not in existing_ids:
                return candidate

    def get_last_search_time(self) -> datetime | None:
        self.ensure_initialized()
        data = read_json(self.paths.state_file)
        raw = data.get("last_search_time")
        if not isinstance(raw, str) or not raw:
            return None
        try:
            return datetime.fromisoformat(raw)
        except ValueError:
            return None

    def set_last_search_time(self, value: datetime | None) -> None:
        self.ensure_initialized()
        write_json(
            self.paths.state_file,
            {
                "version": 1,
                "last_search_time": value.isoformat() if value is not None else None,
            },
        )

    @staticmethod
    def compute_workspace_hash(cwd: str | Path, length: int = 6) -> str:
        digest = hashlib.sha256(str(Path(cwd).resolve()).encode("utf-8")).hexdigest()
        return digest[:length]

    @staticmethod
    def search_window_start(last_search_time: datetime | None) -> datetime | None:
        if last_search_time is None:
            return None
        return last_search_time - timedelta(minutes=5)

    def _migrate_legacy_sessions_file(self) -> None:
        if self._migrating:
            return
        legacy_file = self.paths.root / "sessions.json"
        if not legacy_file.exists():
            return
        self._migrating = True
        try:
            data = read_json(legacy_file)
        except Exception:
            self._migrating = False
            return
        sessions = data.get("sessions")
        if not isinstance(sessions, list):
            self._migrating = False
            return
        for item in sessions:
            if not isinstance(item, dict):
                continue
            try:
                session = SessionRecord.from_dict(item)
            except Exception:
                continue
            write_json(
                self.paths.session_file(session.workspace_hash, session.thread_id),
                session.to_dict(),
            )
        remove_file(legacy_file)
        self._migrating = False
