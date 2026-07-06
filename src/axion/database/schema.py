from __future__ import annotations

import sqlite3


def create_workspace_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            brand TEXT NOT NULL DEFAULT '',
            automaker TEXT NOT NULL DEFAULT '',
            vehicle TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT '',
            manufacturer_code TEXT NOT NULL DEFAULT '',
            image_path TEXT NOT NULL DEFAULT '',
            searchable TEXT NOT NULL DEFAULT ''
        )
        """
    )

    existing_columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(products)").fetchall()
    }
    migrations = {
        "year_group": "TEXT NOT NULL DEFAULT ''",
        "subtype": "TEXT NOT NULL DEFAULT ''",
        "modifiers": "TEXT NOT NULL DEFAULT ''",
        "parser_unknown_tokens": "TEXT NOT NULL DEFAULT ''",
        "parser_confidence": "INTEGER NOT NULL DEFAULT 0",
    }
    for column, definition in migrations.items():
        if column not in existing_columns:
            connection.execute(f"ALTER TABLE products ADD COLUMN {column} {definition}")

    connection.execute("CREATE INDEX IF NOT EXISTS idx_products_code ON products(code)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_products_searchable ON products(searchable)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_products_vehicle ON products(vehicle)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_products_year_group ON products(year_group)")
    connection.commit()
