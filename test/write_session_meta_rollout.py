from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Write a minimal rollout JSONL containing a session_meta item.",
    )
    parser.add_argument("--thread-id", required=True, help="Thread/session id to store in session_meta.payload.id")
    parser.add_argument("--path", required=True, help="Target rollout JSONL path to write")
    parser.add_argument("--cwd", required=True, help="Workspace cwd to store in session_meta.payload.cwd")
    parser.add_argument("--forked-from-id", help="Optional fork source thread id")
    parser.add_argument("--originator", default="cfc", help="Originator value")
    parser.add_argument("--cli-version", default="0.116.0-alpha.10", help="CLI version value")
    parser.add_argument("--source", default="cli", help="Source value")
    parser.add_argument("--model-provider", default="openai", help="Model provider value")
    parser.add_argument(
        "--base-instructions-file",
        help="Optional text file to load into payload.base_instructions.text",
    )
    parser.add_argument(
        "--timestamp",
        help="Optional ISO timestamp. Defaults to current UTC time.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    timestamp = args.timestamp or datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    base_instructions_text = ""
    if args.base_instructions_file:
        base_instructions_text = Path(args.base_instructions_file).read_text(encoding="utf-8")

    payload = {
        "id": args.thread_id,
        "timestamp": timestamp,
        "cwd": str(Path(args.cwd).resolve()),
        "originator": args.originator,
        "cli_version": args.cli_version,
        "source": args.source,
        "model_provider": args.model_provider,
        "base_instructions": {
            "text": base_instructions_text,
        },
    }
    if args.forked_from_id:
        payload["forked_from_id"] = args.forked_from_id

    item = {
        "timestamp": timestamp,
        "type": "session_meta",
        "payload": payload,
    }

    target_path = Path(args.path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(item, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Wrote rollout: {target_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
