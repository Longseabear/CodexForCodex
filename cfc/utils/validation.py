from __future__ import annotations

import re


SESSION_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def is_valid_session_name(name: str) -> bool:
    return bool(SESSION_NAME_RE.fullmatch(name))
