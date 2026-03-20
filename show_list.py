import json
import subprocess
import threading
import queue
import shutil
from pathlib import Path


class CodexAppServerClient:
    def __init__(self, codex_cmd="codex"):
        resolved_codex_cmd = self._resolve_codex_command(codex_cmd)
        self.proc = subprocess.Popen(
            [resolved_codex_cmd, "app-server"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,  # line-buffered
        )

        self._responses = queue.Queue()
        self._notifications = queue.Queue()
        self._closed = False

        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._reader_thread.start()

        self._next_id = 1

    @staticmethod
    def _resolve_codex_command(codex_cmd):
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
            "Could not find 'codex' executable. "
            "Run this script in a shell where 'codex --version' works, "
            "or pass an absolute Codex CLI path to CodexAppServerClient."
        )

    @staticmethod
    def _normalize_workspace_path(workspace_path):
        resolved = str(Path(workspace_path).resolve())
        if resolved.startswith("\\\\?\\"):
            return resolved
        return "\\\\?\\" + resolved

    def _reader_loop(self):
        while not self._closed:
            line = self.proc.stdout.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue

            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue

            # JSON-RPC response: has "id"
            if "id" in msg:
                self._responses.put(msg)
            else:
                self._notifications.put(msg)

    def send(self, method, params=None, request_id=None):
        if params is None:
            params = {}
        msg = {"method": method, "params": params}
        if request_id is not None:
            msg["id"] = request_id

        payload = json.dumps(msg, ensure_ascii=False) + "\n"
        self.proc.stdin.write(payload)
        self.proc.stdin.flush()

    def request(self, method, params=None, timeout=10):
        request_id = self._next_id
        self._next_id += 1

        self.send(method, params=params, request_id=request_id)

        while True:
            resp = self._responses.get(timeout=timeout)
            if resp.get("id") != request_id:
                # 다른 요청 응답이면 일단 무시하거나 별도 매핑 구조를 두면 됨.
                continue
            if "error" in resp:
                raise RuntimeError(f"{method} failed: {resp['error']}")
            return resp["result"]

    def initialize(self, client_name="my_helper_app", client_title="My Helper App", version="0.1.0"):
        # 1) initialize request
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
        # 2) initialized notification
        self.send("initialized", {})

    def list_threads_for_workspace(self, workspace_path, limit=100, sort_key="updated_at", archived=False):
        """
        현재 workspace(cwd)와 정확히 일치하는 thread/session들을 전부 가져와
        Python list[dict] 로 반환
        """
        workspace_path = self._normalize_workspace_path(workspace_path)
        all_threads = []
        cursor = None

        while True:
            result = self.request(
                "thread/list",
                {
                    "cursor": cursor,
                    "limit": limit,
                    "sortKey": sort_key,   # "created_at" or "updated_at"
                    "archived": archived,
                    "cwd": workspace_path,
                    # 필요하면 sourceKinds: ["cli", "vscode", "appServer"] 등 추가 가능
                },
            )
            print(result)

            data = result.get("data", [])
            all_threads.extend(data)

            cursor = result.get("nextCursor")
            if not cursor:
                break

        return all_threads

    def close(self):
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


if __name__ == "__main__":
    workspace = r"./"

    client = CodexAppServerClient("codex")
    try:
        client.initialize()

        sessions = client.list_threads_for_workspace(workspace)

        print(f"loaded {len(sessions)} sessions")
        for s in sessions:
            print(
                {
                    "id": s.get("id"),
                    "name": s.get("name"),
                    "preview": s.get("preview"),
                    "createdAt": s.get("createdAt"),
                    "updatedAt": s.get("updatedAt"),
                    "modelProvider": s.get("modelProvider"),
                    "status": s.get("status"),
                }
            )

        # 필요하면 파일 저장
        with open("codex_sessions.json", "w", encoding="utf-8") as f:
            json.dump(sessions, f, ensure_ascii=False, indent=2)

    finally:
        client.close()
