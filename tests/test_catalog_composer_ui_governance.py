from __future__ import annotations

from pathlib import Path


def _source() -> str:
    return Path("src/axion/ui/editor/catalog_composition_studio.py").read_text(encoding="utf-8")


def test_catalog_composer_uses_scrollable_configuration_panel():
    source = _source()

    assert "QScrollArea" in source
    assert "setWidgetResizable(True)" in source
    assert "ScrollBarAlwaysOff" in source
    assert "body.addWidget(config_scroll" in source


def test_catalog_composer_applies_profile_changes_live_to_workspace():
    source = _source()

    assert "profile_changed = Signal(str)" in source
    assert "def _auto_apply_profile" in source
    assert "self.composer.apply_to_workspace(self.workspace)" in source
    assert "self.profile_changed.emit(self.composer.active_profile.id)" in source
    assert "✓ Aplicado automaticamente ao projeto" in source


def test_editor_shell_refreshes_preview_when_composer_changes_profile():
    source = Path("src/axion/ui/editor/editor_shell.py").read_text(encoding="utf-8")

    assert "def _toggle_composer_panel" in source
    assert "def _on_composer_controls_changed" in source
    assert "self._catalog_composer.apply_to_workspace(self.workspace)" in source
    assert "self._preview_service.invalidate()" in source
    assert "def _apply_composer_and_update_preview" in source
    assert "self._render_canvas()" in source


def test_editor_shell_preview_supports_direct_visual_selection():
    source = Path("src/axion/ui/editor/editor_shell.py").read_text(encoding="utf-8")

    assert "class InteractivePreviewLabel" in source
    assert "PreviewHitRegion" in source
    assert "def _preview_hit_regions" in source
    assert "def _on_preview_region_clicked" in source
    assert "vehicle_image" in source
    assert "kind=\"card\"" in source
    assert "panel=\"composer\"" in source
    assert "panel=\"inspector\"" in source


def test_editor_shell_composer_nav_is_fixed_and_stateful():
    source = Path("src/axion/ui/editor/editor_shell.py").read_text(encoding="utf-8")

    assert "self.composer_fixed_layout" in source
    assert "outer.addWidget(self.composer_fixed_content, stretch=0)" in source
    assert "target_layout = getattr(self, \"composer_fixed_layout\", self.composer_layout)" in source
    assert "def _capture_composer_view_state" in source
    assert "def _restore_composer_view_state" in source
    assert "\"scroll_value\"" in source
    assert "\"section_open_state\"" in source


def test_editor_shell_composer_accepts_image_drop_targets():
    source = Path("src/axion/ui/editor/editor_shell.py").read_text(encoding="utf-8")

    assert "class ComposerImageDropLabel" in source
    assert "path.suffix.lower() in ImageEngine.EXTENSIONS" in source
    assert "def _set_vehicle_image_from_path" in source
    assert "def _set_brand_logo_from_path" in source
    assert "self.composer_brand_logo_drop = self._image_preview_box" in source
    assert "self.composer_vehicle_image_drop = self._image_preview_box" in source
    assert "on_drop=lambda path, a=selected_brand" in source
    assert "on_drop=lambda path, a=automaker, v=vehicle" in source
