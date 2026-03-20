from __future__ import annotations

from argparse import Namespace


def handle_fork(args: Namespace) -> int:
    raise SystemExit("Deprecated command. Use 'cfc add <session_name> [thread_id|--idx N]'.")
