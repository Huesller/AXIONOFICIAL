from __future__ import annotations


def test_container_supports_singletons_and_transients():
    from axion.application.container import AxionContainer

    container = AxionContainer()
    container.register_singleton("singleton_value", lambda _: object())
    container.register_transient("transient_value", lambda _: object())

    assert container.resolve("singleton_value") is container.resolve("singleton_value")
    assert container.resolve("transient_value") is not container.resolve("transient_value")


def test_default_providers_register_core_engines_and_services():
    from axion.application.bootstrap import register_default_providers
    from axion.application.container import AxionContainer

    container = register_default_providers(AxionContainer())

    expected = [
        "settings",
        "event_bus",
        "logger_factory",
        "asset_engine",
        "render_engine",
        "theme_registry",
        "catalog_pdf_builder",
        "observation_engine",
        "suggestion_engine",
        "pdf_composition_repository",
        "pdf_composition_profiles",
        "project_service",
        "catalog_service",
        "catalog_diagnostics",
        "import_service",
        "pdf_service",
        "suggestion_report_writer",
    ]

    for name in expected:
        assert container.has(name), name


def test_engine_factory_resolves_registered_engines():
    from axion.application.bootstrap import register_default_providers
    from axion.application.container import AxionContainer
    from axion.application.factories import EngineFactory

    container = register_default_providers(AxionContainer())
    factory = EngineFactory(container)

    assert factory.asset_engine() is container.resolve("asset_engine")
    assert factory.render_engine() is container.resolve("render_engine")
    assert factory.theme_registry() is container.resolve("theme_registry")
    assert factory.observation_engine() is container.resolve("observation_engine")
    assert factory.suggestion_engine() is container.resolve("suggestion_engine")


def test_main_controller_uses_injected_container():
    import pytest

    pytest.importorskip("PySide6")

    from axion.application.bootstrap import register_default_providers
    from axion.application.container import AxionContainer
    from axion.controllers.main_controller import MainController

    container = register_default_providers(AxionContainer())
    controller = MainController(container)

    assert controller.container is container
    assert controller.projects is container.resolve("project_service")
    assert controller.observation is container.resolve("observation_engine")
    assert controller.suggestions is container.resolve("suggestion_engine")
