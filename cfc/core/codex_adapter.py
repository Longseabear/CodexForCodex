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

    def build_resume_command(
        self,
        *,
        prompt: str,
        session_workspace: Path,
        workdirectory_path: Path,
        thread_id: str,
        profile: str | None = None,
        output_schema_path: str | None = None,
        additional_options: list[str] | None = None,
    ) -> list[str]:
        command = [
            self.executable,
            "exec",
            "--cd",
            str(session_workspace),
            "--add-dir",
            str(workdirectory_path),
        ]
        if profile:
            command.extend(["-p", profile])
        if output_schema_path:
            command.extend(["--output-schema", output_schema_path])
        command.extend(["--sandbox", "workspace-write", "resume", thread_id, prompt])
        if additional_options:
            command.extend(additional_options)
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

    def exec_resume(
        self,
        *,
        prompt: str,
        session_workspace: Path,
        workdirectory_path: Path,
        thread_id: str,
        profile: str | None = None,
        output_schema_path: str | None = None,
        additional_options: list[str] | None = None,
    ) -> CodexExecResult:
        command = self.build_resume_command(
            prompt=prompt,
            session_workspace=session_workspace,
            workdirectory_path=workdirectory_path,
            thread_id=thread_id,
            profile=profile,
            output_schema_path=output_schema_path,
            additional_options=additional_options,
        )
        completed = subprocess.run(command, check=False)
        return CodexExecResult(command=command, returncode=completed.returncode)
