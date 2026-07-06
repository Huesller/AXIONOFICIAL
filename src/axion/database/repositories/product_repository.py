from __future__ import annotations

import json
import sqlite3

from axion.core.models.product import Product


class ProductRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def replace_all(self, products: list[Product]) -> None:
        self.connection.execute("DELETE FROM products")
        self.connection.executemany(
            """
            INSERT INTO products (
                code, description, brand, automaker, vehicle, category,
                manufacturer_code, image_path, searchable, year_group, subtype,
                modifiers, parser_unknown_tokens, parser_confidence
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [self._values(product) for product in products],
        )
        self.connection.commit()

    def existing_codes(self) -> set[str]:
        rows = self.connection.execute("SELECT code FROM products WHERE code != ''").fetchall()
        return {str(row["code"]).strip().upper() for row in rows if str(row["code"]).strip()}

    def upsert_many(self, products: list[Product]) -> dict[str, int]:
        inserted = 0
        updated = 0
        ignored = 0
        seen_in_batch: set[str] = set()

        for product in products:
            code_key = str(product.code or "").strip().upper()
            if not code_key:
                ignored += 1
                continue
            if code_key in seen_in_batch:
                ignored += 1
                continue
            seen_in_batch.add(code_key)

            existing = self.connection.execute(
                "SELECT id FROM products WHERE UPPER(TRIM(code)) = ? ORDER BY id LIMIT 1",
                (code_key,),
            ).fetchone()

            values = self._values(product)

            if existing:
                self.connection.execute(
                    """
                    UPDATE products
                    SET code = ?, description = ?, brand = ?, automaker = ?, vehicle = ?,
                        category = ?, manufacturer_code = ?, image_path = ?, searchable = ?,
                        year_group = ?, subtype = ?, modifiers = ?,
                        parser_unknown_tokens = ?, parser_confidence = ?
                    WHERE id = ?
                    """,
                    (*values, existing["id"]),
                )
                updated += 1
            else:
                self.connection.execute(
                    """
                    INSERT INTO products (
                        code, description, brand, automaker, vehicle, category,
                        manufacturer_code, image_path, searchable, year_group, subtype,
                        modifiers, parser_unknown_tokens, parser_confidence
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    values,
                )
                inserted += 1

        self.connection.commit()
        return {"inserted": inserted, "updated": updated, "ignored": ignored}

    def list_all(self, limit: int = 100000) -> list[Product]:
        rows = self.connection.execute(
            "SELECT * FROM products ORDER BY automaker, vehicle, year_group, category, code LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._row_to_product(row) for row in rows]

    def count(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS total FROM products").fetchone()
        return int(row["total"])

    def summary(self) -> dict:
        return {
            "products": self.count(),
            "automakers": self._count_distinct("automaker"),
            "vehicles": self._count_distinct("vehicle"),
            "brands": self._count_distinct("brand"),
            "categories": self._count_distinct("category"),
        }

    def _count_distinct(self, field: str) -> int:
        row = self.connection.execute(
            f"SELECT COUNT(DISTINCT {field}) AS total FROM products WHERE {field} != ''"
        ).fetchone()
        return int(row["total"])

    @classmethod
    def _values(cls, product: Product) -> tuple:
        return (
            product.code,
            product.description,
            product.brand,
            product.automaker,
            product.vehicle,
            product.category,
            product.manufacturer_code,
            product.image_path,
            product.searchable_text(),
            product.year_group,
            product.subtype,
            json.dumps(list(product.modifiers), ensure_ascii=False),
            json.dumps(list(product.parser_unknown_tokens), ensure_ascii=False),
            int(product.parser_confidence or 0),
        )

    @staticmethod
    def _row_to_product(row) -> Product:
        return Product(
            code=row["code"],
            description=row["description"],
            brand=row["brand"],
            automaker=row["automaker"],
            vehicle=row["vehicle"],
            category=row["category"],
            manufacturer_code=row["manufacturer_code"],
            image_path=row["image_path"],
            year_group=row["year_group"] if "year_group" in row.keys() else "",
            subtype=row["subtype"] if "subtype" in row.keys() else "",
            modifiers=json.loads(row["modifiers"]) if "modifiers" in row.keys() and row["modifiers"] else [],
            parser_unknown_tokens=json.loads(row["parser_unknown_tokens"]) if "parser_unknown_tokens" in row.keys() and row["parser_unknown_tokens"] else [],
            parser_confidence=int(row["parser_confidence"] or 0) if "parser_confidence" in row.keys() else 0,
        )
