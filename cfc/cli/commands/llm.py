from __future__ import annotations

from argparse import Namespace

from cfc.core.llm_registry import LlmRegistry
from cfc.utils.output import print_kv, print_status


def handle_llm_set(args: Namespace) -> int:
    scope = args.session_name or "active session"
    print_status(f"[stub] set llm target for {scope} to {args.target}")
    return 0


def handle_llm_list(args: Namespace) -> int:
    registry = LlmRegistry.default()
    print_status("[stub] known llm targets")
    for target in registry.list_targets():
        print_kv(target.provider, target.model)
    return 0
