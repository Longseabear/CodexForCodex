from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class SessionRecord:
    session_id: str
    session_name: str | None
    thread_id: str
    cwd: str
    workspace_hash: str
    created_at: str
    display_name: str | None = None
    path: str | None = None
    source_thread_id: str | None = None
    updated_at: str | None = None
    preview: str | None = None
    source: str | None = None
    model_provider: str | None = None
    session_kind: str = "normal"
    template_session_id: str | None = None
    worker_state: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "SessionRecord":
        return cls(
            session_id=str(data["session_id"]),
            session_name=_as_optional_str(data.get("session_name")),
            thread_id=str(data["thread_id"]),
            cwd=str(data["cwd"]),
            workspace_hash=str(data["workspace_hash"]),
            created_at=str(data["created_at"]),
            display_name=_as_optional_str(data.get("display_name")),
            path=_as_optional_str(data.get("path")),
            source_thread_id=_as_optional_str(data.get("source_thread_id")),
            updated_at=_as_optional_str(data.get("updated_at")),
            preview=_as_optional_str(data.get("preview")),
            source=_as_optional_str(data.get("source")),
            model_provider=_as_optional_str(data.get("model_provider")),
            session_kind=_normalize_session_kind(data.get("session_kind")),
            template_session_id=_as_optional_str(data.get("template_session_id")),
            worker_state=_normalize_worker_state(data.get("worker_state")),
        )


def _as_optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _normalize_session_kind(value: object) -> str:
    text = str(value or "normal").strip().lower()
    if text not in {"normal", "template", "worker"}:
        return "normal"
    return text


def _normalize_worker_state(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text not in {"idle", "leased", "done", "failed"}:
        return None
    return text
