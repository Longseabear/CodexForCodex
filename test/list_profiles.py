from __future__ import annotations

from pathlib import Path
import argparse
import tomllib


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect profile names from global Codex config and workspace configs."
    )
    parser.add_argument(
        "--start",
        type=Path,
        default=Path.cwd(),
        help="Directory to start walking upward from. Defaults to the current working directory.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start = args.start.resolve()

    config_paths = unique_paths(
        [Path.home() / ".codex" / "config.toml", *iter_workspace_config_paths(start)]
    )

    collected: list[tuple[Path, list[str]]] = []
    unique_profiles: list[str] = []
    seen_profiles: set[str] = set()

    for config_path in config_paths:
        profiles = load_profile_names(config_path)
        if not profiles:
            continue
        collected.append((config_path, profiles))
        for profile in profiles:
            if profile in seen_profiles:
                continue
            seen_profiles.add(profile)
            unique_profiles.append(profile)

    print(f"Start path: {start}")
    print("")

    if not collected:
        print("No profile definitions were found.")
        return 0

    for config_path, profiles in collected:
        print(str(config_path))
        for profile in profiles:
            print(f"  - {profile}")
        print("")

    print("Unique profiles")
    for profile in unique_profiles:
        print(f"  - {profile}")
    return 0


def iter_workspace_config_paths(start: Path) -> list[Path]:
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


def unique_paths(paths: list[Path]) -> list[Path]:
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(resolved)
    return unique


def load_profile_names(config_path: Path) -> list[str]:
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


if __name__ == "__main__":
    raise SystemExit(main())
