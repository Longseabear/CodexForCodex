from __future__ import annotations

import json
import queue
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class CodexThreadSummary:
    thread_id: str
    name: str | None
    preview: str
    created_at: int
    updated_at: int
    model_provider: str
    status: str
    path: str | None

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "CodexThreadSummary":
        return cls(
            thread_id=str(data.get("id", "")),
            name=_optional_str(data.get("name")),
            preview=str(data.get("preview", "")),
            created_at=int(data.get("createdAt", 0)),
            updated_at=int(data.get("updatedAt", 0)),
            model_provider=str(data.get("modelProvider", "")),
            status=_status_to_str(data.get("status")),
            path=_optional_str(data.get("path")),
        )


@dataclass(slots=True)
class CodexThreadConfig:
    thread_id: str
    model: str
    model_provider: str
    service_tier: str | None
    approval_policy: str | None
    reasoning_effort: str | None


class CodexAppServerClient:
    def __init__(self, codex_cmd: str = "codex") -> None:
        resolved_codex_cmd = self._resolve_codex_command(codex_cmd)
        self.proc = subprocess.Popen(
            [resolved_codex_cmd, "app-server"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

        self._responses: queue.Queue[dict[str, object]] = queue.Queue()
        self._notifications: queue.Queue[dict[str, object]] = queue.Queue()
        self._closed = False
        self._next_id = 1

        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._reader_thread.start()

    @staticmethod
    def _resolve_codex_command(codex_cmd: str) -> str:
        if Path(codex_cmd).name != codex_cmd:
            return codex_cmd

        candidates = [codex_cmd]
        if "." not in Path(codex_cmd).name:
            candidates = [f"{codex_cmd}.exe", codex_cmd, f"{codex_cmd}.cmd", f"{codex_cmd}.bat"]

        for candidate in candidates:
            resolved = shutil.which(candidate)
            if resolved:
                return resolved

        raise FileNotFoundError(
            "Could not find 'codex' executable. Run this command where 'codex --version' works."
        )

    @staticmethod
    def _normalize_workspace_path(workspace_path: Path) -> str:
        resolved = str(workspace_path.resolve())
        if resolved.startswith("\\\\?\\"):
            return resolved
        return "\\\\?\\" + resolved

    def _reader_loop(self) -> None:
        while not self._closed:
            line = self.proc.stdout.readline()
            if not line:
                break

            line = line.strip()
            if not line:
                continue

            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue

            if "id" in message:
                self._responses.put(message)
            else:
                self._notifications.put(message)

    def send(self, method: str, params: dict[str, object] | None = None, request_id: int | None = None) -> None:
        payload: dict[str, object] = {
            "method": method,
            "params": params or {},
        }
        if request_id is not None:
            payload["id"] = request_id

        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def request(self, method: str, params: dict[str, object] | None = None, timeout: int = 10) -> dict[str, object]:
        request_id = self._next_id
        self._next_id += 1

        self.send(method, params=params, request_id=request_id)

        while True:
            response = self._responses.get(timeout=timeout)
            if response.get("id") != request_id:
                continue
            if "error" in response:
                raise RuntimeError(f"{method} failed: {response['error']}")
            result = response.get("result")
            if not isinstance(result, dict):
                raise RuntimeError(f"{method} returned an unexpected response shape.")
            return result

    def initialize(self, client_name: str = "cfc", client_title: str = "Codex for Codex", version: str = "0.1.0") -> None:
        self.request(
            "initialize",
            {
                "clientInfo": {
                    "name": client_name,
                    "title": client_title,
                    "version": version,
                }
            },
        )
        self.send("initialized", {})

    def list_threads_for_workspace(
        self,
        workspace_path: Path,
        *,
        limit: int = 100,
        sort_key: str = "updated_at",
        archived: bool = False,
    ) -> list[CodexThreadSummary]:
        normalized_cwd = self._normalize_workspace_path(workspace_path)
        all_threads: list[CodexThreadSummary] = []
        cursor: str | None = None

        while True:
            result = self.request(
                "thread/list",
                {
                    "cursor": cursor,
                    "limit": limit,
                    "sortKey": sort_key,
                    "archived": archived,
                    "cwd": normalized_cwd,
                },
            )

            data = result.get("data", [])
            if isinstance(data, list):
                all_threads.extend(
                    CodexThreadSummary.from_dict(item)
                    for item in data
                    if isinstance(item, dict)
                )

            next_cursor = result.get("nextCursor")
            if next_cursor is None:
                break
            cursor = str(next_cursor)

        return all_threads

    def start_thread(self, *, cwd: Path) -> CodexThreadSummary:
        result = self.request(
            "thread/start",
            {
                "cwd": self._normalize_workspace_path(cwd),
                "experimentalRawEvents": False,
                "persistExtendedHistory": False,
            },
        )
        thread = result.get("thread")
        if not isinstance(thread, dict):
            raise RuntimeError("thread/start returned no thread payload.")
        return CodexThreadSummary.from_dict(thread)

    def resume_thread(self, thread_id: str) -> CodexThreadConfig:
        result = self.request(
            "thread/resume",
            {
                "threadId": thread_id,
                "persistExtendedHistory": False,
            },
        )
        thread = result.get("thread")
        if not isinstance(thread, dict):
            raise RuntimeError("thread/resume returned no thread payload.")

        return CodexThreadConfig(
            thread_id=str(thread.get("id", thread_id)),
            model=str(result.get("model", "")),
            model_provider=str(result.get("modelProvider", "")),
            service_tier=_stringify_nullable(result.get("serviceTier")),
            approval_policy=_approval_policy_to_str(result.get("approvalPolicy")),
            reasoning_effort=_stringify_nullable(result.get("reasoningEffort")),
        )

    def fork_thread(
        self,
        source_thread_id: str,
        *,
        cwd: Path,
        config: CodexThreadConfig,
    ) -> CodexThreadSummary:
        result = self.request(
            "thread/fork",
            {
                "threadId": source_thread_id,
                "cwd": self._normalize_workspace_path(cwd),
                "model": config.model,
                "modelProvider": config.model_provider,
                "serviceTier": config.service_tier,
                "approvalPolicy": config.approval_policy,
                "persistExtendedHistory": False,
            },
        )
        thread = result.get("thread")
        if not isinstance(thread, dict):
            raise RuntimeError("thread/fork returned no thread payload.")
        return CodexThreadSummary.from_dict(thread)

    def set_thread_name(self, thread_id: str, name: str) -> None:
        self.request(
            "thread/name/set",
            {
                "threadId": thread_id,
                "name": name,
            },
        )

    def archive_thread(self, thread_id: str) -> None:
        self.request(
            "thread/archive",
            {
                "threadId": thread_id,
            },
        )

    def get_thread_by_id(
        self,
        workspace_path: Path,
        thread_id: str,
    ) -> CodexThreadSummary | None:
        for thread in self.list_threads_for_workspace(workspace_path):
            if thread.thread_id == thread_id:
                return thread
        return None

    def close(self) -> None:
        self._closed = True
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass

        try:
            self.proc.terminate()
        except Exception:
            pass


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _status_to_str(value: object) -> str:
    if isinstance(value, dict):
        status_type = value.get("type")
        if status_type is not None:
            return str(status_type)
    if value is None:
        return ""
    return str(value)


def _approval_policy_to_str(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        policy_type = value.get("type")
        if policy_type is not None:
            return str(policy_type)
    return str(value)


def _stringify_nullable(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)
