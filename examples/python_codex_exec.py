import subprocess
import sys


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


if __name__ == "__main__":
    user_prompt = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "Summarize this repository in one short paragraph."
    )

    answer = ask_codex(user_prompt, cwd=".")
    print("Codex response:\n")
    print(answer)
