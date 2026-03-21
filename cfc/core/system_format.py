from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import tomllib

from cfc.core.rollouts import DEFAULT_BASE_INSTRUCTIONS_BODY, DEFAULT_BASE_INSTRUCTIONS_LEAD


DEFAULT_CLI_VERSION = "0.116.0-alpha.10"


@dataclass(slots=True)
class SystemFormatConfig:
    role_definition_text: str
    base_definition_text: str
    originator: str = "cfc"
    source: str = "cli"


def default_system_format_config() -> SystemFormatConfig:
    return SystemFormatConfig(
        role_definition_text=DEFAULT_BASE_INSTRUCTIONS_LEAD,
        base_definition_text=DEFAULT_BASE_INSTRUCTIONS_BODY,
    )


def system_format_path(session_workspace: Path) -> Path:
    return session_workspace / "system_format.toml"


def load_system_format_config(path: Path) -> SystemFormatConfig:
    with path.open("rb") as handle:
        data = tomllib.load(handle)

    role_definition = _read_nested_text(data, "role_definition")
    base_definition = _read_nested_text(data, "base_definition")
    session_meta = data.get("session_meta")
    originator = "cfc"
    source = "cli"
    if isinstance(session_meta, dict):
        originator = str(session_meta.get("originator") or originator).strip() or originator
        source = str(session_meta.get("source") or source).strip() or source

    return SystemFormatConfig(
        role_definition_text=role_definition or DEFAULT_BASE_INSTRUCTIONS_LEAD,
        base_definition_text=base_definition or DEFAULT_BASE_INSTRUCTIONS_BODY,
        originator=originator,
        source=source,
    )


def write_default_system_format(path: Path) -> Path:
    config = default_system_format_config()
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(
        [
            "[role_definition]",
            f"text = {json.dumps(config.role_definition_text, ensure_ascii=False)}",
            "",
            "[base_definition]",
            f"text = {json.dumps(config.base_definition_text, ensure_ascii=False)}",
            "",
            "[session_meta]",
            f"originator = {json.dumps(config.originator, ensure_ascii=False)}",
            f"source = {json.dumps(config.source, ensure_ascii=False)}",
            "",
        ]
    )
    path.write_text(content, encoding="utf-8")
    return path


def apply_system_format_to_rollout(
    *,
    rollout_path: Path,
    thread_id: str,
    cwd: Path,
    model_provider: str | None,
    forked_from_id: str | None,
    config: SystemFormatConfig,
    timestamp: str | None = None,
    cli_version: str = DEFAULT_CLI_VERSION,
    keep_rest: bool = True,
) -> str:
    applied_at = timestamp or _utc_now_iso()
    session_meta_line = _build_session_meta_line(
        thread_id=thread_id,
        cwd=cwd,
        model_provider=model_provider or "openai",
        forked_from_id=forked_from_id,
        config=config,
        timestamp=applied_at,
        cli_version=cli_version,
    )

    existing_lines: list[str] = []
    if keep_rest and rollout_path.exists():
        existing_lines = _load_non_session_meta_tail(rollout_path)

    rollout_path.parent.mkdir(parents=True, exist_ok=True)
    with rollout_path.open("w", encoding="utf-8") as handle:
        handle.write(session_meta_line + "\n")
        if existing_lines:
            handle.write("\n".join(existing_lines) + "\n")

    return applied_at


def should_auto_apply_system_format(
    *,
    format_path: Path,
    last_applied_at: str | None,
) -> bool:
    if not format_path.exists():
        return False
    if last_applied_at is None:
        return True
    try:
        applied = datetime.fromisoformat(last_applied_at.replace("Z", "+00:00"))
    except ValueError:
        return True
    modified = datetime.fromtimestamp(format_path.stat().st_mtime, tz=timezone.utc)
    return modified > applied.astimezone(timezone.utc)


def _build_session_meta_line(
    *,
    thread_id: str,
    cwd: Path,
    model_provider: str,
    forked_from_id: str | None,
    config: SystemFormatConfig,
    timestamp: str,
    cli_version: str,
) -> str:
    payload: dict[str, object] = {
        "id": thread_id,
        "timestamp": timestamp,
        "cwd": str(cwd.resolve()),
        "originator": config.originator,
        "cli_version": cli_version,
        "source": config.source,
        "model_provider": model_provider,
        "base_instructions": {
            "text": f"{config.role_definition_text}\n\n{config.base_definition_text}".strip(),
        },
    }
    if forked_from_id:
        payload["forked_from_id"] = forked_from_id

    item = {
        "timestamp": timestamp,
        "type": "session_meta",
        "payload": payload,
    }
    return json.dumps(item, ensure_ascii=False)


def _read_nested_text(data: dict[str, object], key: str) -> str:
    section = data.get(key)
    if not isinstance(section, dict):
        return ""
    value = section.get("text")
    if value is None:
        return ""
    return str(value)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _load_non_session_meta_tail(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if lines:
        lines = lines[1:]
    filtered: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError:
            filtered.append(line)
            continue
        if isinstance(item, dict) and item.get("type") == "session_meta":
            continue
        filtered.append(line)
    return filtered
