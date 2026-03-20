from __future__ import annotations

import os
import sys


RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
RED = "\033[31m"
BLUE = "\033[34m"


def supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def colorize(text: str, *styles: str) -> str:
    if not supports_color() or not styles:
        return text
    return f"{''.join(styles)}{text}{RESET}"


def print_status(message: str) -> None:
    print(message)


def print_kv(key: str, value: str) -> None:
    print(f"{key}: {value}")


def print_warning(message: str) -> None:
    print(colorize(f"warning: {message}", YELLOW, BOLD))


def print_heading(message: str) -> None:
    print(colorize(message, CYAN, BOLD))


def print_success(message: str) -> None:
    print(colorize(message, GREEN, BOLD))


def emphasize(text: str) -> str:
    return colorize(text, GREEN, BOLD)


def dim(text: str) -> str:
    return colorize(text, DIM)


def success(text: str) -> str:
    return colorize(text, GREEN, BOLD)


def warning(text: str) -> str:
    return colorize(text, YELLOW, BOLD)


def info(text: str) -> str:
    return colorize(text, BLUE, BOLD)


def danger(text: str) -> str:
    return colorize(text, RED, BOLD)


def accent(text: str) -> str:
    return colorize(text, CYAN)
