from __future__ import annotations

from argparse import Namespace

from cfc.core.codex_adapter import CodexAdapter
from cfc.core.codex_config import CodexConfigService
from cfc.core.workspace import WorkspaceService
from cfc.utils.output import print_status


def handle_exec(args: Namespace) -> int:
    service = WorkspaceService.for_current_directory()
    service.require_initialized()

    adapter = CodexAdapter()
    config_service = CodexConfigService(service.root)
    profile_info = config_service.read_profiles()

    if profile_info.effective_profile:
        print_status(f"Using Codex profile: {profile_info.effective_profile}")
    else:
        print_status("Using Codex profile: -")

    result = adapter.exec_prompt(
        prompt=args.prompt,
        cwd=service.root,
        profile=profile_info.effective_profile,
    )
    return result.returncode
