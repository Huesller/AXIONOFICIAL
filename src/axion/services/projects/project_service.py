from __future__ import annotations

from pathlib import Path
import json
import shutil

from axion.config.settings import SETTINGS
from axion.core.project.project_manager import ProjectManager
from axion.core.workspace.workspace import Workspace
from axion.shared.events import AxionEvents, EventBus, GLOBAL_EVENT_BUS


class ProjectService:
    """Camada de negócio para projetos AXION.

    A UI chama este serviço, não o ProjectManager diretamente.
    """

    def __init__(self, project_manager: ProjectManager | None = None, event_bus: EventBus | None = None) -> None:
        self.project_manager = project_manager or ProjectManager(projects_dir=SETTINGS.projects_dir)
        self.event_bus = event_bus or GLOBAL_EVENT_BUS

    def create_project(self, name: str, client_name: str = "", category: str = "Catalog") -> tuple[Workspace, Path]:
        path = self.project_manager.create_project(name=name, client_name=client_name, category=category)
        workspace = self.project_manager.load_workspace(path)
        self._publish_project_event(AxionEvents.PROJECT_CREATED, workspace, path)
        return workspace, path

    def open_project(self, path: str | Path) -> tuple[Workspace, Path]:
        project_path = self._resolve_project_path(Path(path))
        workspace = self.project_manager.load_workspace(project_path)
        self._publish_project_event(AxionEvents.PROJECT_OPENED, workspace, project_path)
        return workspace, project_path

    def save_project(self, workspace: Workspace, path: Path) -> None:
        self.project_manager.save_workspace(workspace, path)
        self._publish_project_event(AxionEvents.PROJECT_SAVED, workspace, path)

    def recent_projects(self) -> list[dict]:
        return self.project_manager.list_recent_projects()

    def delete_project(self, path: str | Path) -> None:
        original = Path(path)
        project_path = self._resolve_project_path(original, allow_missing=True)
        project_dir = project_path.parent if project_path.suffix == ".axion" else project_path
        projects_dir = SETTINGS.projects_dir.resolve()
        try:
            resolved_dir = project_dir.resolve()
        except FileNotFoundError:
            resolved_dir = project_dir
        if project_dir.exists() and project_dir.is_dir() and projects_dir in resolved_dir.parents:
            shutil.rmtree(project_dir)
        self._remove_recent_entries({str(original), str(project_path), str(project_dir)})



    def _publish_project_event(self, event_name: str, workspace: Workspace, path: Path) -> None:
        self.event_bus.publish(
            event_name,
            project_id=workspace.project.project_id,
            project_name=workspace.project.name,
            client_name=workspace.project.client_name,
            category=workspace.project.category,
            path=str(path),
        )
    def _resolve_project_path(self, path: Path, allow_missing: bool = False) -> Path:
        if path.exists():
            if path.is_dir():
                axions = sorted(path.glob("*.axion"))
                if axions:
                    return axions[0]
            return path

        candidates: list[Path] = []
        projects_dir = SETTINGS.projects_dir
        if path.suffix == ".axion":
            candidates.append(projects_dir / path.parent.name / path.name)
            candidates.append(projects_dir / path.stem / path.name)
            candidates.extend(sorted((projects_dir / path.parent.name).glob("*.axion")) if (projects_dir / path.parent.name).exists() else [])
            candidates.extend(sorted((projects_dir / path.stem).glob("*.axion")) if (projects_dir / path.stem).exists() else [])
        else:
            candidates.append(projects_dir / path.name)
            candidates.extend(sorted((projects_dir / path.name).glob("*.axion")) if (projects_dir / path.name).exists() else [])

        for candidate in candidates:
            if candidate.exists():
                return candidate
        if allow_missing:
            return path
        raise FileNotFoundError(path)

    def _remove_recent_entries(self, values: set[str]) -> None:
        recent_file = self.project_manager.recent_file
        if not recent_file.exists():
            return
        try:
            recent = json.loads(recent_file.read_text(encoding="utf-8"))
        except Exception:
            return
        cleaned = [entry for entry in recent if entry.get("path") not in values and Path(entry.get("path", "")).exists()]
        recent_file.write_text(json.dumps(cleaned, indent=2, ensure_ascii=False), encoding="utf-8")
