from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
import tomllib


@dataclass(slots=True)
class CodexProfileInfo:
    global_profile: str | None
    workspace_profile: str | None
    effective_profile: str | None
    global_config_path: str
    workspace_config_path: str


class CodexConfigService:
    def __init__(self, workspace_root: Path) -> None:
        self.workspace_root = workspace_root.resolve()

    @property
    def global_config_path(self) -> Path:
        return Path.home() / ".codex" / "config.toml"

    @property
    def workspace_config_path(self) -> Path:
        return self.workspace_root / ".codex" / "config.toml"

    def read_profiles(self) -> CodexProfileInfo:
        global_data = self._load_toml(self.global_config_path)
        workspace_data = self._load_toml(self.workspace_config_path)

        global_profile = self._extract_global_profile(global_data)
        workspace_profile = self._extract_workspace_profile(global_data, workspace_data)
        effective_profile = workspace_profile or global_profile

        return CodexProfileInfo(
            global_profile=global_profile,
            workspace_profile=workspace_profile,
            effective_profile=effective_profile,
            global_config_path=str(self.global_config_path),
            workspace_config_path=str(self.workspace_config_path),
        )

    def _extract_global_profile(self, data: dict[str, object]) -> str | None:
        profile = data.get("profile")
        if isinstance(profile, str) and profile.strip():
            return profile.strip()
        return None

    def _extract_workspace_profile(
        self,
        global_data: dict[str, object],
        workspace_data: dict[str, object],
    ) -> str | None:
        profile = workspace_data.get("profile")
        if isinstance(profile, str) and profile.strip():
            return profile.strip()

        projects = global_data.get("projects")
        if not isinstance(projects, dict):
            return None

        candidates = {
            str(self.workspace_root),
            self._normalize_windows_extended_path(self.workspace_root),
        }
        for key, value in projects.items():
            if key not in candidates or not isinstance(value, dict):
                continue
            project_profile = value.get("profile")
            if isinstance(project_profile, str) and project_profile.strip():
                return project_profile.strip()
        return None

    def _load_toml(self, path: Path) -> dict[str, object]:
        if not path.exists():
            return {}
        with path.open("rb") as handle:
            data = tomllib.load(handle)
        return data if isinstance(data, dict) else {}

    def _normalize_windows_extended_path(self, path: Path) -> str:
        value = str(path)
        if os.name == "nt" and not value.startswith("\\\\?\\"):
            return f"\\\\?\\{value}"
        return value

