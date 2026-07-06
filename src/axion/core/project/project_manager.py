from __future__ import annotations

import json
from pathlib import Path

from axion.core.project.project import Project
from axion.core.workspace.workspace import Workspace
from axion.core.workspace.workspace_engine import WorkspaceEngine
from axion.database.connection import connect_database
from axion.database.schema import create_workspace_schema
from axion.config.settings import SETTINGS


class ProjectManager:
    def __init__(self, projects_dir: Path | None = None) -> None:
        self.root = SETTINGS.data_dir
        self.projects_dir = projects_dir or SETTINGS.projects_dir
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.recent_file = self.projects_dir / "recent_projects.json"
        self.workspace_engine = WorkspaceEngine()
        SETTINGS.product_thumbs_dir.mkdir(parents=True, exist_ok=True)

    def create_project(self, name: str, client_name: str = "", category: str = "Catalog") -> Path:
        safe_name = self._safe_filename(name)
        project_dir = self.projects_dir / safe_name
        project_dir.mkdir(parents=True, exist_ok=True)

        # Projetos V10 mantem apenas pastas operacionais locais; midias globais
        # vivem em DATA/assets.
        for folder in ("import",):
            (project_dir / folder).mkdir(parents=True, exist_ok=True)

        db_path = project_dir / "workspace.db"
        project = Project(
            name=name,
            client_name=client_name,
            category=category,
            database_path=str(db_path),
        )
        workspace = Workspace(project=project)

        with connect_database(db_path) as connection:
            create_workspace_schema(connection)

        path = project_dir / f"{safe_name}.axion"
        self.save_workspace(workspace, path)
        return path

    def save_workspace(self, workspace: Workspace, path: Path) -> None:
        self.workspace_engine.save(workspace, path)
        self._add_recent(path, workspace)

    def load_workspace(self, path: Path) -> Workspace:
        workspace = self.workspace_engine.load(path)

        db_path = Path(workspace.project.database_path or "workspace.db")
        if not db_path.is_absolute():
            db_path = path.parent / db_path
        workspace.project.database_path = str(db_path)

        with connect_database(db_path) as connection:
            create_workspace_schema(connection)

        self._add_recent(path, workspace)
        return workspace

    def list_recent_projects(self) -> list[dict]:
        if not self.recent_file.exists():
            return []

        try:
            raw = json.loads(self.recent_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

        cleaned: list[dict] = []
        seen: set[str] = set()
        for entry in raw:
            path = Path(entry.get("path", ""))
            if not path.exists():
                continue
            key = str(path.resolve()) if path.exists() else str(path)
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(entry)

        if cleaned != raw:
            self.recent_file.write_text(json.dumps(cleaned[:10], indent=2, ensure_ascii=False), encoding="utf-8")
        return cleaned[:10]

    def _add_recent(self, path: Path, workspace: Workspace) -> None:
        recent = [entry for entry in self.list_recent_projects() if entry.get("path") != str(path)]
        recent.insert(0, {
            "name": workspace.project.name,
            "client_name": workspace.project.client_name,
            "category": workspace.project.category,
            "path": str(path),
            "updated_at": workspace.project.updated_at,
        })
        self.recent_file.write_text(
            json.dumps(recent[:10], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @staticmethod
    def _safe_filename(value: str) -> str:
        safe = "".join(char for char in value.strip() if char.isalnum() or char in (" ", "-", "_"))
        return safe.replace(" ", "_") or "novo_projeto"
