from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
import os
import shlex
import shutil

from cfc.core.session import SessionRecord
from cfc.core.workspace import WorkspaceService
from cfc.utils.fs import ensure_directory, read_json, write_json


DEFAULT_PROFILE = "codex"
DEFAULT_ADDITIONAL_OPTIONS = ["--skip-git-repo-check"]
DEFAULT_AGENTS_MODE = "sync"
DEFAULT_SYSTEM_FORMAT_MODE = "auto"


@dataclass(slots=True)
class SessionRuntimeMetadata:
    name: str
    thread_id: str
    session_id: str
    profile: str = DEFAULT_PROFILE
    agents_mode: str = DEFAULT_AGENTS_MODE
    system_format_mode: str = DEFAULT_SYSTEM_FORMAT_MODE
    system_format_last_applied_at: str | None = None
    output_schema_path: str | None = None
    additional_options: list[str] = field(default_factory=lambda: list(DEFAULT_ADDITIONAL_OPTIONS))

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "SessionRuntimeMetadata":
        raw_options = data.get("additional_options")
        if isinstance(raw_options, list):
            additional_options = [str(item) for item in raw_options if str(item).strip()]
        elif isinstance(raw_options, str):
            additional_options = _split_options(raw_options)
        else:
            additional_options = list(DEFAULT_ADDITIONAL_OPTIONS)

        profile = str(data.get("profile") or DEFAULT_PROFILE).strip() or DEFAULT_PROFILE
        agents_mode = str(data.get("agents_mode") or DEFAULT_AGENTS_MODE).strip().lower() or DEFAULT_AGENTS_MODE
        if agents_mode not in {"sync", "manual"}:
            agents_mode = DEFAULT_AGENTS_MODE
        system_format_mode = (
            str(data.get("system_format_mode") or DEFAULT_SYSTEM_FORMAT_MODE).strip().lower()
            or DEFAULT_SYSTEM_FORMAT_MODE
        )
        if system_format_mode not in {"auto", "manual"}:
            system_format_mode = DEFAULT_SYSTEM_FORMAT_MODE
        system_format_last_applied_at = data.get("system_format_last_applied_at")
        if system_format_last_applied_at is not None:
            system_format_last_applied_at = str(system_format_last_applied_at)
        output_schema_path = data.get("output_schema_path")
        if output_schema_path is not None:
            output_schema_path = str(output_schema_path)

        return cls(
            name=str(data["name"]),
            thread_id=str(data["thread_id"]),
            session_id=str(data["session_id"]),
            profile=profile,
            agents_mode=agents_mode,
            system_format_mode=system_format_mode,
            system_format_last_applied_at=system_format_last_applied_at,
            output_schema_path=output_schema_path,
            additional_options=additional_options or list(DEFAULT_ADDITIONAL_OPTIONS),
        )


class SessionRuntimeService:
    def __init__(self, home_root: Path | None = None) -> None:
        self.home_root = home_root or (Path.home() / ".cfc")

    def session_workspace_root(self, workspace_hash: str) -> Path:
        return self.home_root / workspace_hash

    def session_workspace_path(self, session: SessionRecord) -> Path:
        return self.session_workspace_root(session.workspace_hash) / _session_folder_name(session)

    def session_metadata_path(self, session: SessionRecord) -> Path:
        return self.session_workspace_path(session) / "session.json"

    def ensure_session_runtime(
        self,
        *,
        session: SessionRecord,
        workspace_root: Path,
        profile_override: str | None = None,
        default_profile: str | None = None,
    ) -> tuple[SessionRuntimeMetadata, Path]:
        workspace_path = self.session_workspace_path(session)
        metadata_path = self.session_metadata_path(session)
        ensure_directory(workspace_path)

        if metadata_path.exists():
            metadata = SessionRuntimeMetadata.from_dict(read_json(metadata_path))
        else:
            resolved_profile = (profile_override or default_profile or DEFAULT_PROFILE).strip() or DEFAULT_PROFILE
            metadata = SessionRuntimeMetadata(
                name=_session_display_name(session),
                thread_id=session.thread_id,
                session_id=session.session_id,
                profile=resolved_profile,
                agents_mode=DEFAULT_AGENTS_MODE,
                system_format_mode=DEFAULT_SYSTEM_FORMAT_MODE,
                system_format_last_applied_at=None,
                output_schema_path=None,
                additional_options=list(DEFAULT_ADDITIONAL_OPTIONS),
            )

        metadata.name = _session_display_name(session)
        metadata.thread_id = session.thread_id
        metadata.session_id = session.session_id
        if profile_override is not None:
            metadata.profile = profile_override.strip() or DEFAULT_PROFILE
        elif not metadata.profile.strip():
            metadata.profile = (default_profile or DEFAULT_PROFILE).strip() or DEFAULT_PROFILE
        if metadata.agents_mode not in {"sync", "manual"}:
            metadata.agents_mode = DEFAULT_AGENTS_MODE
        if metadata.system_format_mode not in {"auto", "manual"}:
            metadata.system_format_mode = DEFAULT_SYSTEM_FORMAT_MODE

        write_json(metadata_path, metadata.to_dict())
        self._ensure_workspace_stub(workspace_path, workspace_root)
        return metadata, workspace_path

    def load_session_runtime(self, session: SessionRecord) -> tuple[SessionRuntimeMetadata, Path]:
        metadata_path = self.session_metadata_path(session)
        if not metadata_path.exists():
            raise SystemExit(
                f"Session runtime metadata was not found for '{_session_display_name(session)}'. Run 'cfc checkout' first."
            )
        metadata = SessionRuntimeMetadata.from_dict(read_json(metadata_path))
        return metadata, self.session_workspace_path(session)

    def sync_agents_from_thread_workspace(
        self,
        *,
        session: SessionRecord,
        runtime: SessionRuntimeMetadata,
        session_workspace: Path,
    ) -> Path | None:
        if runtime.agents_mode != "sync":
            return None
        target_agents = session_workspace / "AGENTS.md"

        source_agents = find_workspace_agents(Path(session.cwd))
        if source_agents is None:
            return None

        source_text = source_agents.read_text(encoding="utf-8")
        preamble = (
            "Note: this cwd is only a sandbox workspace for execution. "
            f"In practice, treat {session.cwd} as the real working directory.\n\n"
        )
        target_agents.write_text(preamble + source_text, encoding="utf-8")
        return target_agents

    def update_agents_mode(self, session: SessionRecord, agents_mode: str) -> tuple[SessionRuntimeMetadata, Path]:
        if agents_mode not in {"sync", "manual"}:
            raise ValueError(f"Unsupported agents mode: {agents_mode}")
        metadata, session_workspace = self.load_session_runtime(session)
        metadata.agents_mode = agents_mode
        write_json(self.session_metadata_path(session), metadata.to_dict())
        return metadata, session_workspace

    def update_system_format_mode(
        self,
        session: SessionRecord,
        system_format_mode: str,
    ) -> tuple[SessionRuntimeMetadata, Path]:
        if system_format_mode not in {"auto", "manual"}:
            raise ValueError(f"Unsupported system format mode: {system_format_mode}")
        metadata, session_workspace = self.load_session_runtime(session)
        metadata.system_format_mode = system_format_mode
        write_json(self.session_metadata_path(session), metadata.to_dict())
        return metadata, session_workspace

    def mark_system_format_applied(
        self,
        session: SessionRecord,
        *,
        applied_at: str,
    ) -> tuple[SessionRuntimeMetadata, Path]:
        metadata, session_workspace = self.load_session_runtime(session)
        metadata.system_format_last_applied_at = applied_at
        write_json(self.session_metadata_path(session), metadata.to_dict())
        return metadata, session_workspace

    def save_session_runtime(
        self,
        *,
        session: SessionRecord,
        metadata: SessionRuntimeMetadata,
    ) -> tuple[SessionRuntimeMetadata, Path]:
        session_workspace = self.session_workspace_path(session)
        ensure_directory(session_workspace)
        write_json(self.session_metadata_path(session), metadata.to_dict())
        self._ensure_workspace_stub(session_workspace, Path(session.cwd))
        return metadata, session_workspace

    def build_cloned_runtime_metadata(
        self,
        *,
        source_runtime: SessionRuntimeMetadata,
        target_session: SessionRecord,
    ) -> SessionRuntimeMetadata:
        return SessionRuntimeMetadata(
            name=_session_display_name(target_session),
            thread_id=target_session.thread_id,
            session_id=target_session.session_id,
            profile=source_runtime.profile,
            agents_mode=source_runtime.agents_mode,
            system_format_mode=source_runtime.system_format_mode,
            system_format_last_applied_at=None,
            output_schema_path=source_runtime.output_schema_path,
            additional_options=list(source_runtime.additional_options),
        )

    def clone_session_workspace(
        self,
        *,
        source_session: SessionRecord,
        target_session: SessionRecord,
    ) -> tuple[Path, Path]:
        source_workspace = self.session_workspace_path(source_session)
        target_workspace = self.session_workspace_path(target_session)
        if target_workspace.exists():
            raise SystemExit(f"Target session workspace already exists: {target_workspace.resolve()}")

        ensure_directory(target_workspace.parent)
        if source_workspace.exists():
            shutil.copytree(source_workspace, target_workspace)
        else:
            ensure_directory(target_workspace)
        self._ensure_workspace_stub(target_workspace, Path(target_session.cwd))
        return source_workspace, target_workspace

    def remove_session_workspace(self, session: SessionRecord) -> Path:
        session_workspace = self.session_workspace_path(session)
        if session_workspace.exists():
            shutil.rmtree(session_workspace)
        return session_workspace

    def sync_agents_between_session_workspaces(
        self,
        *,
        source_workspace: Path,
        target_workspace: Path,
    ) -> Path | None:
        source_agents = source_workspace / "AGENTS.md"
        target_agents = target_workspace / "AGENTS.md"
        if not source_agents.exists() or not source_agents.is_file():
            target_agents.unlink(missing_ok=True)
            return None
        ensure_directory(target_workspace)
        shutil.copyfile(source_agents, target_agents)
        return target_agents

    def sync_system_format_between_session_workspaces(
        self,
        *,
        source_workspace: Path,
        target_workspace: Path,
    ) -> Path | None:
        source_format = source_workspace / "system_format.toml"
        target_format = target_workspace / "system_format.toml"
        if not source_format.exists() or not source_format.is_file():
            target_format.unlink(missing_ok=True)
            return None
        ensure_directory(target_workspace)
        shutil.copyfile(source_format, target_format)
        return target_format

    def clear_active_session_if_matches(self, *, session: SessionRecord) -> None:
        workspace_root = Path(session.cwd)
        workspace_service = WorkspaceService(root=workspace_root)
        if not workspace_service.paths.workspace_file.exists():
            return
        workspace = workspace_service.load_workspace_metadata()
        if workspace.active_session_id == session.session_id:
            workspace_service.set_active_session_id(None)

    def _ensure_workspace_stub(self, session_workspace: Path, workspace_root: Path) -> None:
        ensure_directory(session_workspace)
        keep_path = session_workspace / ".keep"
        if not keep_path.exists():
            keep_path.write_text(
                f"CFC session workspace for {workspace_root}\n",
                encoding="utf-8",
            )


def _session_display_name(session: SessionRecord) -> str:
    return session.session_name or session.thread_id


def _session_folder_name(session: SessionRecord) -> str:
    label = _session_display_name(session)
    return label.replace(os.sep, "_").replace("/", "_").replace("\\", "_")


def _split_options(raw: str) -> list[str]:
    try:
        return [item for item in shlex.split(raw, posix=False) if item.strip()]
    except ValueError:
        return [raw] if raw.strip() else []


def find_workspace_agents(start_path: Path) -> Path | None:
    current = start_path.resolve()
    while True:
        candidate = current / "AGENTS.md"
        if candidate.exists() and candidate.is_file():
            return candidate
        if current.parent == current:
            return None
        current = current.parent
