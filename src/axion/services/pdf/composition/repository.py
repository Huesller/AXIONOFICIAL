from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Iterable

from axion.config.settings import SETTINGS
from axion.services.pdf.composition.models import CompositionProfile
from axion.services.pdf.composition.registry import build_default_registry


_SAFE_ID_RE = re.compile(r"[^a-zA-Z0-9_.-]+")


def safe_profile_id(value: str) -> str:
    normalized = _SAFE_ID_RE.sub("_", (value or "").strip().lower()).strip("._-")
    return normalized or "composition_profile"


class CatalogCompositionProfileRepository:
    """File repository for user-editable PDF composition profiles.

    Profiles are stored outside the application package under DATA so
    client customizations survive app updates and do not require code changes.
    """

    def __init__(self, profiles_dir: Path | None = None) -> None:
        self.profiles_dir = profiles_dir or (SETTINGS.data_dir / "pdf" / "composition")
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self._seed_defaults()

    def list_profiles(self) -> tuple[CompositionProfile, ...]:
        profiles: dict[str, CompositionProfile] = {}
        for path in sorted(self.profiles_dir.glob("*.json")):
            try:
                profile = self.load(path.stem)
            except Exception:
                continue
            profiles[profile.id] = profile
        return tuple(profiles.values())

    def load(self, profile_id: str) -> CompositionProfile:
        safe_id = safe_profile_id(profile_id)
        path = self._path_for(safe_id)
        data = json.loads(path.read_text(encoding="utf-8"))
        profile = CompositionProfile.from_dict(data)
        if profile.id != safe_id:
            profile = profile.with_updates(id=safe_id)
        return profile

    def save(self, profile: CompositionProfile) -> Path:
        safe_id = safe_profile_id(profile.id)
        profile = profile.with_updates(id=safe_id)
        path = self._path_for(safe_id)
        temp_path = path.with_suffix(".json.tmp")
        temp_path.write_text(
            json.dumps(profile.to_dict(), indent=2, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
        temp_path.replace(path)
        return path

    def delete(self, profile_id: str) -> None:
        path = self._path_for(safe_profile_id(profile_id))
        if path.exists():
            path.unlink()

    def duplicate(self, profile_id: str, new_id: str, new_name: str | None = None) -> CompositionProfile:
        source = self.load(profile_id)
        duplicate = source.with_updates(
            id=safe_profile_id(new_id),
            name=(new_name or f"{source.name} - cópia").strip(),
            metadata={**dict(source.metadata), "duplicated_from": source.id},
        )
        self.save(duplicate)
        return duplicate

    def export_profile(self, profile_id: str, target_path: Path) -> Path:
        source = self._path_for(safe_profile_id(profile_id))
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target_path)
        return target_path

    def import_profile(self, source_path: Path, overwrite: bool = False) -> CompositionProfile:
        data = json.loads(source_path.read_text(encoding="utf-8"))
        profile = CompositionProfile.from_dict(data)
        path = self._path_for(profile.id)
        if path.exists() and not overwrite:
            profile = profile.with_updates(
                id=self._next_available_id(profile.id),
                name=f"{profile.name} importado",
                metadata={**dict(profile.metadata), "imported_from": str(source_path)},
            )
        self.save(profile)
        return profile

    def as_registry_profiles(self) -> Iterable[CompositionProfile]:
        return self.list_profiles()

    def _seed_defaults(self) -> None:
        registry = build_default_registry()
        for profile in registry.all():
            path = self._path_for(profile.id)
            if not path.exists():
                self.save(profile)

    def _path_for(self, profile_id: str) -> Path:
        return self.profiles_dir / f"{safe_profile_id(profile_id)}.json"

    def _next_available_id(self, profile_id: str) -> str:
        base = safe_profile_id(profile_id)
        candidate = base
        index = 2
        while self._path_for(candidate).exists():
            candidate = f"{base}_{index}"
            index += 1
        return candidate
