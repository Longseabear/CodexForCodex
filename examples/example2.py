import json
import subprocess
from pathlib import Path


SECTION_PATH = Path(__file__).with_name("sections") / "mood_agent.json"


def load_section() -> dict:
    return json.loads(SECTION_PATH.read_text(encoding="utf-8"))


def ask_codex_with_saved_section(user_prompt: str, cwd: str = ".") -> str:
    section = load_section()
    conversation_lines = [
        f"{message['role']}: {message['content']}"
        for message in section["conversation"]
    ]
    conversation_lines.append(f"user: {user_prompt}")

    full_prompt = (
        f"Role section name: {section['name']}\n"
        f"Instructions:\n{section['instructions']}\n\n"
        f"Conversation so far:\n" + "\n".join(conversation_lines)
    )

    result = subprocess.run(
        [
            "codex",
            "exec",
            "--skip-git-repo-check",
            "--cd",
            cwd,
            full_prompt,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "codex exec failed")

    return result.stdout.strip()


if __name__ == "__main__":
    if not SECTION_PATH.exists():
        raise FileNotFoundError(
            f"Section file not found: {SECTION_PATH}. Run example1.py first."
        )

    answer = ask_codex_with_saved_section("\uc9c0\uae08\uc740 \uc5b4\ub54c?", cwd=".")
    print("Codex response:\n")
    print(answer)
