from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
import secrets

from cfc.core.session import SessionRecord
from cfc.utils.fs import ensure_directory, read_json, write_json


@dataclass(slots=True)
class GlobalRegistryPaths:
    root: Path

    @property
    def sessions_file(self) -> Path:
        return self.root / "sessions.json"


class GlobalSessionRegistry:
    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            local_app_data = os.environ.get("LOCALAPPDATA")
            if local_app_data:
                root = Path(local_app_data) / "cfc"
            else:
                root = Path.home() / "AppData" / "Local" / "cfc"
        self.paths = GlobalRegistryPaths(root=root)

    def ensure_initialized(self) -> None:
        ensure_directory(self.paths.root)
        if not self.paths.sessions_file.exists():
            write_json(
                self.paths.sessions_file,
                {
                    "version": 1,
                    "sessions": [],
                },
            )

    def list_sessions(self) -> list[SessionRecord]:
        self.ensure_initialized()
        data = read_json(self.paths.sessions_file)
        sessions_data = data.get("sessions", [])
        if not isinstance(sessions_data, list):
            return []
        return [
            SessionRecord.from_dict(item)
            for item in sessions_data
            if isinstance(item, dict)
        ]

    def save_sessions(self, sessions: list[SessionRecord]) -> None:
        self.ensure_initialized()
        write_json(
            self.paths.sessions_file,
            {
                "version": 1,
                "sessions": [session.to_dict() for session in sessions],
            },
        )

    def add_session(self, session: SessionRecord) -> None:
        sessions = self.list_sessions()
        sessions.append(session)
        self.save_sessions(sessions)

    def remove_session_by_id(self, session_id: str) -> SessionRecord | None:
        sessions = self.list_sessions()
        remaining: list[SessionRecord] = []
        removed: SessionRecord | None = None

        for session in sessions:
            if session.session_id == session_id and removed is None:
                removed = session
                continue
            remaining.append(session)

        if removed is not None:
            self.save_sessions(remaining)
        return removed

    def get_session_by_id(self, session_id: str) -> SessionRecord | None:
        for session in self.list_sessions():
            if session.session_id == session_id:
                return session
        return None

    def list_sessions_for_workspace(self, workspace_hash: str) -> list[SessionRecord]:
        return [
            session
            for session in self.list_sessions()
            if session.workspace_hash == workspace_hash
        ]

    def find_session_by_name(
        self,
        *,
        workspace_hash: str,
        session_name: str,
    ) -> SessionRecord | None:
        for session in self.list_sessions_for_workspace(workspace_hash):
            if session.session_name == session_name:
                return session
        return None

    def generate_session_id(self, workspace_hash: str) -> str:
        existing_ids = {session.session_id for session in self.list_sessions()}
        while True:
            candidate = f"{workspace_hash}\\{secrets.token_hex(3)}"
            if candidate not in existing_ids:
                return candidate
