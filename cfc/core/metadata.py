from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class WorkspaceMetadata:
    version: int = 4
    active_session_id: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "WorkspaceMetadata":
        active_session_id = data.get("active_session_id")
        if active_session_id is None:
            active_session_id = data.get("active_session")
        return cls(
            version=int(data.get("version", 4)),
            active_session_id=str(active_session_id) if active_session_id is not None else None,
        )
