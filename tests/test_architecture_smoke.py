from __future__ import annotations

from pathlib import Path


def test_settings_prepares_axion_data(monkeypatch, tmp_path):
    monkeypatch.setenv("AXION_DATA_DIR", str(tmp_path / "AXION_DATA"))

    from axion.config.settings import SETTINGS

    assert SETTINGS.data_dir == tmp_path / "AXION_DATA"
    assert SETTINGS.projects_dir.exists()
    assert SETTINGS.asset_library_dir.exists()
    assert SETTINGS.knowledge_dir.exists()
    assert SETTINGS.logs_dir.exists()


def test_default_knowledge_is_packaged():
    from axion.config.settings import SETTINGS

    required_files = {
        "aliases.json",
        "brands.json",
        "categories.json",
        "vehicles.json",
        "part_terms.json",
    }

    packaged_files = {path.name for path in SETTINGS.default_knowledge_dir.glob("*.json")}
    assert required_files.issubset(packaged_files)


def test_v10_engine_imports_are_available():
    from axion.engines.asset_engine.image_engine import ImageEngine
    from axion.engines.render_engine.pdf.engine.pdf_engine import PdfEngine
    from axion.engines.theme_engine.design.registry import DESIGN_REGISTRY
    from axion.engines.worker_engine import TaskStatus, WorkerTask

    assert ImageEngine is not None
    assert PdfEngine is not None
    assert DESIGN_REGISTRY is not None
    assert TaskStatus.PENDING.value == "pending"

    task = WorkerTask(name="smoke", action=lambda: "ok")
    assert task.run() == "ok"
    assert task.status is TaskStatus.DONE


def test_legacy_import_shims_still_work():
    from axion.core.image_engine.image_engine import ImageEngine
    from axion.pdf.engine.pdf_engine import PdfEngine
    from axion.design.registry import DESIGN_REGISTRY

    assert ImageEngine is not None
    assert PdfEngine is not None
    assert DESIGN_REGISTRY is not None


def test_structure_parser_uses_packaged_knowledge():
    from axion.core.parser.structure_parser import StructureParser

    parser = StructureParser()
    parsed = parser.parse("PARACHOQUE DIANTEIRO GOL 2010 A 2015")
    assert parsed.category is not None
