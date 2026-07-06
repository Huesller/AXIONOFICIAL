from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def _python_files(path: Path):
    for item in path.rglob("*.py"):
        if "__pycache__" not in item.parts:
            yield item


def test_core_locked_layers_exist():
    expected = [
        "application",
        "domain",
        "infrastructure",
        "engines",
        "events",
        "shared",
        "plugins",
        "config",
        "database",
        "services",
        "ui",
        "workers",
    ]
    for name in expected:
        assert (SRC / "axion" / name).exists(), name


def test_engine_layer_does_not_import_ui_or_controllers():
    forbidden = ("axion.ui", "axion.controllers")
    errors = []
    for path in _python_files(SRC / "axion" / "engines"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = path.relative_to(ROOT).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith(forbidden):
                    errors.append(f"{rel}: {node.module}")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith(forbidden):
                        errors.append(f"{rel}: {alias.name}")
    assert errors == []


def test_event_bus_publish_subscribe():
    from axion.shared.events import EventBus

    received = []
    bus = EventBus()
    bus.subscribe("smoke", received.append)
    event = bus.publish("smoke", value=42)

    assert event.name == "smoke"
    assert event.payload == {"value": 42}
    assert received == [event]


def test_container_registers_default_engine_providers():
    from axion.application.container import AxionContainer
    from axion.application.providers import register_engine_providers

    container = register_engine_providers(AxionContainer())
    assert container.resolve("asset_engine") is not None
    assert container.resolve("render_engine") is not None
    assert container.resolve("theme_registry") is not None


def test_axion_data_extended_tree(monkeypatch, tmp_path):
    monkeypatch.setenv("AXION_DATA_DIR", str(tmp_path / "AXION_DATA"))

    from axion.config.settings import AppSettings

    settings = AppSettings()
    assert settings.themes_dir.exists()
    assert settings.plugins_dir.exists()
    assert settings.exports_dir.exists()
    assert settings.imports_dir.exists()
    assert settings.temp_dir.exists()
