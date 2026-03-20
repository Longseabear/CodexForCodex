from __future__ import annotations

import argparse

from cfc.cli.commands.add import handle_add
from cfc.cli.commands.checkout import handle_checkout
from cfc.cli.commands.exec import handle_exec
from cfc.cli.commands.fork import handle_fork
from cfc.cli.commands.info import handle_info
from cfc.cli.commands.init import handle_init
from cfc.cli.commands.list import handle_list
from cfc.cli.commands.llm import handle_llm_list, handle_llm_set
from cfc.cli.commands.remove import handle_remove


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cfc",
        description="Windows-first session manager for Codex CLI.",
    )
    subparsers = parser.add_subparsers(dest="command")

    init_parser = subparsers.add_parser("init", help="Initialize CFC metadata.")
    init_parser.add_argument(
        "--force",
        action="store_true",
        help="Reinitialize the workspace metadata if it already exists.",
    )
    init_parser.set_defaults(handler=handle_init)

    list_parser = subparsers.add_parser("list", help="List sessions or Codex threads in the workspace.")
    list_parser.add_argument(
        "-t",
        "--threads",
        action="store_true",
        help="List Codex app-server threads for this workspace.",
    )
    list_parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="List CFC sessions across all workspaces from the global registry.",
    )
    list_parser.add_argument(
        "--refresh",
        action="store_true",
        help="Refresh thread status from Codex app-server when listing sessions.",
    )
    list_parser.set_defaults(handler=handle_list)

    info_parser = subparsers.add_parser("info", help="Show information about the active session or a named session.")
    info_parser.add_argument(
        "session_name",
        nargs="?",
        help="Optional session name override. If omitted, show the active session.",
    )
    info_parser.set_defaults(handler=handle_info)

    add_parser = subparsers.add_parser(
        "add",
        help="Create a CFC session from a new thread or by copying a Codex thread.",
    )
    add_parser.add_argument("session_name", help="CFC session name to create.")
    add_parser.add_argument(
        "thread_id",
        nargs="?",
        help="Optional source thread id to copy from. If omitted, a new thread is created.",
    )
    add_parser.add_argument(
        "--idx",
        type=int,
        dest="thread_index",
        help="Optional cached thread index from 'cfc list -t'.",
    )
    add_parser.set_defaults(handler=handle_add)

    remove_parser = subparsers.add_parser("remove", help="Remove a named session.")
    remove_parser.add_argument("session_name", help="Session name to remove.")
    remove_parser.add_argument(
        "--force",
        action="store_true",
        help="Allow removal of the active session.",
    )
    remove_parser.set_defaults(handler=handle_remove)

    checkout_parser = subparsers.add_parser("checkout", help="Set the active session.")
    checkout_parser.add_argument("session_name", help="Session name to activate.")
    checkout_parser.set_defaults(handler=handle_checkout)

    fork_parser = subparsers.add_parser("fork", help="Deprecated. Use 'cfc add'.")
    fork_parser.add_argument("legacy_args", nargs="*")
    fork_parser.set_defaults(handler=handle_fork)

    llm_parser = subparsers.add_parser("llm", help="Manage provider/model configuration.")
    llm_subparsers = llm_parser.add_subparsers(dest="llm_command")

    llm_set_parser = llm_subparsers.add_parser("set", help="Set a provider/model target.")
    llm_set_parser.add_argument("target", help="Provider/model value, e.g. openai/gpt-5.4.")
    llm_set_parser.add_argument(
        "--session",
        dest="session_name",
        help="Optional session name override.",
    )
    llm_set_parser.set_defaults(handler=handle_llm_set)

    llm_list_parser = llm_subparsers.add_parser("list", help="List available LLM targets.")
    llm_list_parser.set_defaults(handler=handle_llm_list)

    exec_parser = subparsers.add_parser("exec", help="Run a Codex action in the active session.")
    exec_parser.add_argument("prompt", help="Prompt or command to execute.")
    exec_parser.set_defaults(handler=handle_exec)

    return parser
