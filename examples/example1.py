import json
import subprocess
from pathlib import Path


SECTION_PATH = Path(__file__).with_name("sections") / "mood_agent.json"


def ask_codex(prompt: str, cwd: str = ".") -> str:
    result = subprocess.run(
        [
            "codex",
            "exec",
            "--skip-git-repo-check",
            "--cd",
            cwd,
            prompt,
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


def create_section_with_first_reply() -> Path:
    SECTION_PATH.parent.mkdir(parents=True, exist_ok=True)

    section = {
        "name": "mood-agent",
        "instructions": (
            "You are an agent that reports your current mood. "
            "Always answer in Korean. "
            "Start with one mood word, then add one short sentence. "
            "Do not explain policies or mention being an AI unless asked."
        ),
        "conversation": [
            {
                "role": "user",
                "content": "Please tell me any mood you have right now.",
            }
        ],
    }

    first_prompt = (
        f"Role section name: {section['name']}\n"
        f"Instructions:\n{section['instructions']}\n\n"
        f"Conversation so far:\n"
        f"user: {section['conversation'][0]['content']}"
    )

    first_answer = ask_codex(first_prompt, cwd=".")
    section["conversation"].append(
        {
            "role": "assistant",
            "content": first_answer,
        }
    )

    SECTION_PATH.write_text(
        json.dumps(section, ensure_ascii=True, indent=2),
        encoding="utf-8",
    )

    return SECTION_PATH


if __name__ == "__main__":
    path = create_section_with_first_reply()
    print(f"Saved section with first reply to: {path}")
