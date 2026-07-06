from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4


@dataclass(slots=True)
class Project:
    name: str
    client_name: str = ""
    category: str = "Catalog"
    database_path: str = ""
    project_id: str = field(default_factory=lambda: str(uuid4()))
    version: str = "AXION V10"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def touch(self) -> None:
        self.updated_at = datetime.now().isoformat(timespec="seconds")

    def to_dict(self) -> dict:
        return {
            "project_id": self.project_id,
            "name": self.name,
            "client_name": self.client_name,
            "category": self.category,
            "database_path": self.database_path,
            "version": self.version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        return cls(
            project_id=data.get("project_id", str(uuid4())),
            name=data.get("name", "Projeto AXION"),
            client_name=data.get("client_name", ""),
            category=data.get("category", "Catalog"),
            database_path=data.get("database_path", ""),
            version=data.get("version", "AXION V10"),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
        )
