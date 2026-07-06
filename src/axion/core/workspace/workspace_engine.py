from __future__ import annotations

import json
from pathlib import Path

from axion.core.workspace.workspace import Workspace


class WorkspaceEngine:
    def save(self, workspace: Workspace, path: Path) -> None:
        workspace.project.touch()
        path.parent.mkdir(parents=True, exist_ok=True)
        original_database_path = workspace.project.database_path
        try:
            database_path = Path(original_database_path)
            if database_path.is_absolute():
                try:
                    workspace.project.database_path = database_path.resolve().relative_to(path.parent.resolve()).as_posix()
                except ValueError:
                    workspace.project.database_path = str(database_path)
            path.write_text(
                json.dumps(workspace.to_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        finally:
            workspace.project.database_path = original_database_path

    def load(self, path: Path) -> Workspace:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Workspace.from_dict(data)
