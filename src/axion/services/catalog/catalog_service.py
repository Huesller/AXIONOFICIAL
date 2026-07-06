from __future__ import annotations

from pathlib import Path

from axion.core.catalog.catalog_engine import CatalogEngine
from axion.core.models.product import Product
from axion.core.workspace.workspace import Workspace
from axion.database.connection import connect_database
from axion.database.repositories.product_repository import ProductRepository


class CatalogService:
    """Orquestra persistência e geração de catálogo sem acoplar UI ao SQLite."""

    def __init__(self, catalog_engine: CatalogEngine | None = None) -> None:
        self.catalog_engine = catalog_engine or CatalogEngine()

    def replace_products_and_generate(self, workspace: Workspace, products: list[Product]) -> Workspace:
        db_path = Path(workspace.project.database_path)
        with connect_database(db_path) as connection:
            repository = ProductRepository(connection)
            repository.replace_all(products)
        return self.catalog_engine.generate(workspace, products)

    def upsert_products_and_generate(self, workspace: Workspace, products: list[Product]) -> tuple[Workspace, dict[str, int]]:
        db_path = Path(workspace.project.database_path)
        with connect_database(db_path) as connection:
            repository = ProductRepository(connection)
            stats = repository.upsert_many(products)
            all_products = repository.list_all()
        workspace = self.catalog_engine.generate(workspace, all_products)
        workspace.settings["last_import_stats"] = stats
        return workspace, stats

    def summary(self, workspace: Workspace) -> dict:
        with connect_database(Path(workspace.project.database_path)) as connection:
            return ProductRepository(connection).summary()
