from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class SessionRecord:
    session_id: str
    session_name: str
    thread_id: str
    cwd: str
    workspace_hash: str
    created_at: str
    path: str | None = None
    source_thread_id: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "SessionRecord":
        return cls(
            session_id=str(data["session_id"]),
            session_name=str(data["session_name"]),
            thread_id=str(data["thread_id"]),
            cwd=str(data["cwd"]),
            workspace_hash=str(data["workspace_hash"]),
            created_at=str(data["created_at"]),
            path=_as_optional_str(data.get("path")),
            source_thread_id=_as_optional_str(data.get("source_thread_id")),
        )


def _as_optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)
