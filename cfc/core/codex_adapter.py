from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess


@dataclass(slots=True)
class CodexExecResult:
    command: list[str]
    returncode: int


class CodexAdapter:
    def __init__(self, name: str = "codex-cli", executable: str = "codex") -> None:
        self.name = name
        self.executable = executable

    def build_exec_command(self, *, prompt: str, profile: str | None = None) -> list[str]:
        command = [self.executable, "exec"]
        if profile:
            command.extend(["-c", f'profile="{profile}"'])
        command.append(prompt)
        return command

    def exec_prompt(
        self,
        *,
        prompt: str,
        cwd: Path,
        profile: str | None = None,
    ) -> CodexExecResult:
        command = self.build_exec_command(prompt=prompt, profile=profile)
        completed = subprocess.run(command, cwd=str(cwd), check=False)
        return CodexExecResult(command=command, returncode=completed.returncode)
