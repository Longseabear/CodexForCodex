from __future__ import annotations

import argparse

from cfc.cli.commands.add import handle_add
from cfc.cli.commands.checkout import handle_checkout
from cfc.cli.commands.clone import handle_clone
from cfc.cli.commands.delete import handle_delete
from cfc.cli.commands.exec import handle_exec
from cfc.cli.commands.fetch import handle_fetch
from cfc.cli.commands.fork import handle_fork
from cfc.cli.commands.gc import handle_gc
from cfc.cli.commands.info import handle_info
from cfc.cli.commands.init import handle_init
from cfc.cli.commands.list import handle_list, handle_status
from cfc.cli.commands.profile import handle_profile_list
from cfc.cli.commands.remove import handle_remove
from cfc.cli.commands.resume import handle_resume
from cfc.cli.commands.template import handle_template
from cfc.cli.commands.system_prompt import handle_system_prompt
from cfc.cli.commands.system_format import handle_system_format
from cfc.cli.commands.worker import handle_worker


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

    fetch_parser = subparsers.add_parser("fetch", help="Index Codex rollout files into the CFC session store.")
    fetch_parser.add_argument(
        "--full",
        action="store_true",
        help="Ignore the saved last search time and rescan all rollout files.",
    )
    fetch_parser.set_defaults(handler=handle_fetch)

    gc_parser = subparsers.add_parser("gc", help="Find and optionally clean stale CFC index and rollout data.")
    gc_parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the cleanup instead of reporting candidates only.",
    )
    gc_parser.set_defaults(handler=handle_gc)

    prune_parser = subparsers.add_parser("prune", help="Alias for 'cfc gc'.")
    prune_parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the cleanup instead of reporting candidates only.",
    )
    prune_parser.set_defaults(handler=handle_gc)

    list_parser = subparsers.add_parser("list", help="List sessions or Codex threads in the workspace.")
    list_parser.add_argument(
        "-t",
        "--threads",
        action="store_true",
        help="List indexed Codex rollout threads for this workspace.",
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
    list_parser.add_argument(
        "--detailed",
        action="store_true",
        help="Show the older multi-line detailed session list output.",
    )
    list_parser.set_defaults(handler=handle_list)

    status_parser = subparsers.add_parser(
        "status",
        help="Show the detailed multi-line session status view.",
    )
    status_parser.add_argument(
        "-t",
        "--threads",
        action="store_true",
        help="List indexed Codex rollout threads for this workspace.",
    )
    status_parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="List CFC sessions across all workspaces from the global registry.",
    )
    status_parser.add_argument(
        "--refresh",
        action="store_true",
        help="Refresh thread status from Codex app-server when listing sessions.",
    )
    status_parser.set_defaults(handler=handle_status)

    info_parser = subparsers.add_parser(
        "info",
        help="Show information about the active session, a named session, or a thread id.",
    )
    info_parser.add_argument(
        "subject",
        nargs="?",
        help="Optional session name or thread id. If omitted, show the active session.",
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

    clone_parser = subparsers.add_parser(
        "clone",
        help="Clone an existing session by forking its thread and copying its session workspace data.",
    )
    clone_parser.add_argument("source", help="Source session name or thread id to clone.")
    clone_parser.add_argument("session_name", help="New session name to create.")
    clone_parser.set_defaults(handler=handle_clone)

    remove_parser = subparsers.add_parser("remove", help="Remove a named session.")
    remove_parser.add_argument("session_name", help="Session name to remove.")
    remove_parser.add_argument(
        "--force",
        action="store_true",
        help="Allow removal of the active session.",
    )
    remove_parser.set_defaults(handler=handle_remove)

    delete_parser = subparsers.add_parser(
        "delete",
        help="Delete a cached indexed thread by thread-list index.",
    )
    delete_parser.add_argument(
        "--idx",
        type=int,
        dest="thread_index",
        required=True,
        help="Cached thread index from 'cfc list -t'.",
    )
    delete_parser.set_defaults(handler=handle_delete)

    checkout_parser = subparsers.add_parser("checkout", help="Set the active session or thread.")
    checkout_parser.add_argument("subject", help="Session name or thread id to activate.")
    checkout_parser.add_argument(
        "--profile",
        help="Optional profile override stored in the session runtime metadata.",
    )
    checkout_parser.set_defaults(handler=handle_checkout)

    fork_parser = subparsers.add_parser("fork", help="Deprecated. Use 'cfc add'.")
    fork_parser.add_argument("legacy_args", nargs="*")
    fork_parser.set_defaults(handler=handle_fork)

    profile_parser = subparsers.add_parser("profile", help="Inspect Codex profile definitions.")
    profile_parser.add_argument(
        "--list",
        action="store_true",
        help="Collect profile names from global and workspace Codex config files.",
    )
    profile_parser.set_defaults(handler=handle_profile_list)

    exec_parser = subparsers.add_parser("exec", help="Run a Codex action in the active session.")
    exec_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print the underlying codex command before execution.",
    )
    exec_parser.add_argument("prompt", help="Prompt or command to execute.")
    exec_parser.set_defaults(handler=handle_exec)

    resume_parser = subparsers.add_parser(
        "resume",
        help="Resume an indexed thread directly without changing the active session.",
    )
    resume_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print the underlying codex command before execution.",
    )
    resume_parser.add_argument("thread_id", help="Indexed thread id to resume.")
    resume_parser.add_argument("prompt", help="Prompt or command to execute.")
    resume_parser.set_defaults(handler=handle_resume)

    system_prompt_parser = subparsers.add_parser(
        "system_prompt",
        help="Manage AGENTS.md inside the active session meta workspace.",
    )
    system_prompt_parser.set_defaults(handler=handle_system_prompt)
    system_prompt_parser.add_argument(
        "--mode",
        choices=("sync", "manual"),
        help="Set AGENTS.md sync mode for the active session.",
    )
    system_prompt_subparsers = system_prompt_parser.add_subparsers(dest="system_prompt_action")

    system_prompt_init_parser = system_prompt_subparsers.add_parser(
        "init",
        help="Create or load AGENTS.md in the active session meta workspace.",
    )
    system_prompt_init_parser.set_defaults(handler=handle_system_prompt)

    system_prompt_clear_parser = system_prompt_subparsers.add_parser(
        "clear",
        help="Remove AGENTS.md from the active session meta workspace.",
    )
    system_prompt_clear_parser.set_defaults(handler=handle_system_prompt)

    system_prompt_clone_parser = system_prompt_subparsers.add_parser(
        "clone",
        help="Copy a file into the active session meta workspace as AGENTS.md.",
    )
    system_prompt_clone_parser.add_argument("source_path", help="Source file path to clone from.")
    system_prompt_clone_parser.set_defaults(handler=handle_system_prompt)

    system_format_parser = subparsers.add_parser(
        "system_format",
        help="Manage rollout overwrite formatting inside the active session meta workspace.",
    )
    system_format_parser.set_defaults(handler=handle_system_format)
    system_format_parser.add_argument(
        "--mode",
        choices=("auto", "manual"),
        help="Set rollout overwrite mode for the active session.",
    )
    system_format_subparsers = system_format_parser.add_subparsers(dest="system_format_action")

    system_format_init_parser = system_format_subparsers.add_parser(
        "init",
        help="Create or load system_format.toml in the active session meta workspace.",
    )
    system_format_init_parser.set_defaults(handler=handle_system_format)

    system_format_clear_parser = system_format_subparsers.add_parser(
        "clear",
        help="Remove system_format.toml from the active session meta workspace.",
    )
    system_format_clear_parser.set_defaults(handler=handle_system_format)

    system_format_clone_parser = system_format_subparsers.add_parser(
        "clone",
        help="Copy a file into the active session meta workspace as system_format.toml.",
    )
    system_format_clone_parser.add_argument("source_path", help="Source file path to clone from.")
    system_format_clone_parser.set_defaults(handler=handle_system_format)

    system_format_apply_parser = system_format_subparsers.add_parser(
        "apply",
        help="Apply system_format.toml to the current session rollout.",
    )
    system_format_apply_parser.add_argument(
        "--reset",
        action="store_true",
        help="Keep only the regenerated first session_meta line and remove later rollout lines.",
    )
    system_format_apply_parser.set_defaults(handler=handle_system_format)

    template_parser = subparsers.add_parser(
        "template",
        help="Mark or unmark a session as a reusable template.",
    )
    template_subparsers = template_parser.add_subparsers(dest="template_action")

    template_mark_parser = template_subparsers.add_parser(
        "mark",
        help="Mark a session or thread as a template.",
    )
    template_mark_parser.add_argument("subject", help="Session name or thread id to mark.")
    template_mark_parser.set_defaults(handler=handle_template)

    template_unmark_parser = template_subparsers.add_parser(
        "unmark",
        help="Remove the template role from a session or thread.",
    )
    template_unmark_parser.add_argument("subject", help="Session name or thread id to unmark.")
    template_unmark_parser.set_defaults(handler=handle_template)

    worker_parser = subparsers.add_parser(
        "worker",
        help="Manage worker sessions created from template sessions.",
    )
    worker_subparsers = worker_parser.add_subparsers(dest="worker_action")

    worker_spawn_parser = worker_subparsers.add_parser(
        "spawn",
        help="Create a worker by cloning a template session.",
    )
    worker_spawn_parser.add_argument("template_subject", help="Template session name or thread id.")
    worker_spawn_parser.add_argument("--name", help="Optional worker session name.")
    worker_spawn_parser.set_defaults(handler=handle_worker)

    worker_list_parser = worker_subparsers.add_parser(
        "list",
        help="List worker sessions in the current workspace.",
    )
    worker_list_parser.add_argument(
        "--template",
        dest="template_subject",
        help="Optional template session name or thread id filter.",
    )
    worker_list_parser.set_defaults(handler=handle_worker)

    worker_exec_parser = worker_subparsers.add_parser(
        "exec",
        help="Execute a prompt using a worker session.",
    )
    worker_exec_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print the underlying codex command before execution.",
    )
    worker_exec_parser.add_argument("worker_subject", help="Worker session name or thread id.")
    worker_exec_parser.add_argument("prompt", help="Prompt or command to execute.")
    worker_exec_parser.set_defaults(handler=handle_worker)

    worker_reset_parser = worker_subparsers.add_parser(
        "reset",
        help="Reset a worker rollout back to a single session_meta line and mark it idle.",
    )
    worker_reset_parser.add_argument("worker_subject", help="Worker session name or thread id.")
    worker_reset_parser.set_defaults(handler=handle_worker)

    worker_cleanup_parser = worker_subparsers.add_parser(
        "cleanup",
        help="Remove a worker session, its workspace, and its rollout.",
    )
    worker_cleanup_parser.add_argument("worker_subject", help="Worker session name or thread id.")
    worker_cleanup_parser.set_defaults(handler=handle_worker)

    return parser
