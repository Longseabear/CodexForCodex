from __future__ import annotations

from argparse import Namespace
from pathlib import Path
import tomllib

from cfc.utils.output import accent, emphasize, print_heading, print_status


def handle_profile_list(args: Namespace) -> int:
    if not getattr(args, "list", False):
        raise SystemExit("Use 'cfc profile --list' to show available Codex profiles.")

    start = Path.cwd().resolve()
    config_paths = _unique_paths(
        [Path.home() / ".codex" / "config.toml", *_iter_workspace_config_paths(start)]
    )

    collected: list[tuple[Path, list[str]]] = []
    unique_profiles: list[str] = []
    seen_profiles: set[str] = set()

    for config_path in config_paths:
        profiles = _load_profile_names(config_path)
        if not profiles:
            continue
        collected.append((config_path, profiles))
        for profile in profiles:
            if profile in seen_profiles:
                continue
            seen_profiles.add(profile)
            unique_profiles.append(profile)

    print_status(f"Start path: {accent(str(start))}")
    print_status("")

    if not collected:
        print_status("No profile definitions were found.")
        return 0

    for config_path, profiles in collected:
        print_heading(str(config_path))
        for profile in profiles:
            print_status(f"  - {profile}")
        print_status("")

    print_heading("Unique profiles")
    for profile in unique_profiles:
        print_status(f"  - {emphasize(profile)}")
    return 0


def _iter_workspace_config_paths(start: Path) -> list[Path]:
    paths: list[Path] = []
    current = start

    while True:
        config_path = current / ".codex" / "config.toml"
        if config_path.exists():
            paths.append(config_path)
        if current.parent == current:
            break
        current = current.parent

    return paths


def _unique_paths(paths: list[Path]) -> list[Path]:
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(resolved)
    return unique


def _load_profile_names(config_path: Path) -> list[str]:
    if not config_path.exists():
        return []

    with config_path.open("rb") as handle:
        data = tomllib.load(handle)

    profiles = data.get("profiles")
    if not isinstance(profiles, dict):
        return []

    names = [name for name in profiles.keys() if isinstance(name, str) and name.strip()]
    names.sort()
    return names
