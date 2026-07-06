from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import re
from typing import Iterable

from axion.core.workspace.workspace import Workspace


class CatalogDiagnostics:
    """Gera um diagnóstico técnico simples para o catálogo aberto.

    A intenção é dar ao usuário leigo uma lista objetiva do que precisa ser
    revisado antes de exportar/publicar: imagens ausentes, campos vazios,
    códigos duplicados e pares Direita/Esquerda que ainda parecem separados.
    """

    def collect_cards(self, workspace: Workspace) -> list[dict]:
        cards: list[dict] = []
        seen: set[int] = set()
        for page in workspace.pages:
            for card in page.get("cards", []):
                if id(card) not in seen:
                    cards.append(card)
                    seen.add(id(card))
        return cards

    def analyze(self, workspace: Workspace) -> dict:
        cards = self.collect_cards(workspace)
        codes = [self._clean_code(card.get("code")) for card in cards if self._clean_code(card.get("code"))]
        code_counts = Counter(codes)

        missing_image = [c for c in cards if not self._has_valid_image(c)]
        missing_automaker = [c for c in cards if not str(c.get("automaker") or "").strip()]
        missing_vehicle = [c for c in cards if not str(c.get("vehicle") or "").strip()]
        missing_category = [c for c in cards if not str(c.get("category") or "").strip()]
        duplicates = {code: total for code, total in code_counts.items() if total > 1}
        side_pairs = self._side_pair_candidates(cards)

        automakers = Counter(str(c.get("automaker") or "Sem montadora").strip().upper() for c in cards)
        vehicles = Counter(str(c.get("vehicle") or "Sem veículo").strip().upper() for c in cards)

        return {
            "total_products": len(cards),
            "total_pages": len(workspace.pages),
            "missing_image": missing_image,
            "missing_automaker": missing_automaker,
            "missing_vehicle": missing_vehicle,
            "missing_category": missing_category,
            "duplicate_codes": duplicates,
            "side_pair_candidates": side_pairs,
            "automakers": automakers,
            "vehicles": vehicles,
        }

    def write_report(self, workspace: Workspace, output_path: Path) -> Path:
        report = self.analyze(workspace)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        lines: list[str] = []
        lines.append("AXION — DIAGNÓSTICO DO CATÁLOGO")
        lines.append("=" * 58)
        lines.append(f"Projeto: {workspace.project.name}")
        lines.append(f"Produtos: {report['total_products']}")
        lines.append(f"Páginas internas: {report['total_pages']}")
        lines.append("")
        lines.append("RESUMO")
        lines.append(f"- Sem imagem válida: {len(report['missing_image'])}")
        lines.append(f"- Sem montadora: {len(report['missing_automaker'])}")
        lines.append(f"- Sem veículo: {len(report['missing_vehicle'])}")
        lines.append(f"- Sem categoria: {len(report['missing_category'])}")
        lines.append(f"- Códigos duplicados: {len(report['duplicate_codes'])}")
        lines.append(f"- Possíveis pares LD/LE ainda separados: {len(report['side_pair_candidates'])}")
        lines.append("")

        self._append_cards(lines, "PRODUTOS SEM IMAGEM", report["missing_image"], limit=250)
        self._append_cards(lines, "PRODUTOS SEM MONTADORA", report["missing_automaker"], limit=120)
        self._append_cards(lines, "PRODUTOS SEM VEÍCULO", report["missing_vehicle"], limit=120)
        self._append_duplicates(lines, report["duplicate_codes"])
        self._append_side_pairs(lines, report["side_pair_candidates"])

        lines.append("")
        lines.append("TOP MONTADORAS")
        for name, total in report["automakers"].most_common(30):
            lines.append(f"- {name}: {total}")
        lines.append("")
        lines.append("TOP VEÍCULOS")
        for name, total in report["vehicles"].most_common(50):
            lines.append(f"- {name}: {total}")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def summary_text(self, workspace: Workspace) -> str:
        report = self.analyze(workspace)
        return (
            f"Produtos: {report['total_products']}\n"
            f"Sem imagem válida: {len(report['missing_image'])}\n"
            f"Sem montadora: {len(report['missing_automaker'])}\n"
            f"Sem veículo: {len(report['missing_vehicle'])}\n"
            f"Sem categoria: {len(report['missing_category'])}\n"
            f"Códigos duplicados: {len(report['duplicate_codes'])}\n"
            f"Possíveis pares LD/LE separados: {len(report['side_pair_candidates'])}"
        )

    def _append_cards(self, lines: list[str], title: str, cards: list[dict], limit: int) -> None:
        lines.append("")
        lines.append(title)
        lines.append("-" * len(title))
        if not cards:
            lines.append("Nenhum item encontrado.")
            return
        for card in cards[:limit]:
            lines.append(self._card_line(card))
        if len(cards) > limit:
            lines.append(f"... +{len(cards) - limit} itens")

    def _append_duplicates(self, lines: list[str], duplicates: dict[str, int]) -> None:
        lines.append("")
        lines.append("CÓDIGOS DUPLICADOS")
        lines.append("------------------")
        if not duplicates:
            lines.append("Nenhum código duplicado encontrado.")
            return
        for code, total in sorted(duplicates.items()):
            lines.append(f"- {code}: {total} ocorrências")

    def _append_side_pairs(self, lines: list[str], pairs: list[tuple[str, list[dict]]]) -> None:
        lines.append("")
        lines.append("POSSÍVEIS PARES DIREITA/ESQUERDA A REVISAR")
        lines.append("------------------------------------------")
        if not pairs:
            lines.append("Nenhum candidato encontrado.")
            return
        for key, cards in pairs[:160]:
            lines.append(f"Grupo: {key}")
            for card in cards:
                lines.append(f"  {self._card_line(card)}")

    def _side_pair_candidates(self, cards: list[dict]) -> list[tuple[str, list[dict]]]:
        buckets: dict[str, list[dict]] = defaultdict(list)
        for card in cards:
            desc = str(card.get("description") or "")
            side = self._detect_side(desc)
            if not side:
                continue
            key = " | ".join([
                self._clean_side_text(desc),
                str(card.get("brand") or "").upper().strip(),
                str(card.get("automaker") or "").upper().strip(),
                str(card.get("vehicle") or "").upper().strip(),
                str(card.get("category") or "").upper().strip(),
            ])
            buckets[key].append(card)
        result = []
        for key, group in buckets.items():
            sides = {self._detect_side(str(c.get("description") or "")) for c in group}
            if "D" in sides and "E" in sides:
                result.append((key, group))
        return sorted(result, key=lambda item: item[0])

    @staticmethod
    def _has_valid_image(card: dict) -> bool:
        path = str(card.get("image_path") or "").strip()
        return bool(path and Path(path).exists() and Path(path).is_file())

    @staticmethod
    def _clean_code(value) -> str:
        return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())

    @staticmethod
    def _detect_side(description: str) -> str | None:
        text = f" {description.upper()} "
        if re.search(r"\b(DIREITO|DIREITA|DIANTEIRO DIREITO|TRASEIRO DIREITO|LD|LADO DIREITO)\b", text):
            return "D"
        if re.search(r"\b(ESQUERDO|ESQUERDA|DIANTEIRO ESQUERDO|TRASEIRO ESQUERDO|LE|LADO ESQUERDO)\b", text):
            return "E"
        return None

    @staticmethod
    def _clean_side_text(description: str) -> str:
        text = description.upper()
        replacements = [
            r"\bDIANTEIR[OA]\s+DIREIT[OA]\b",
            r"\bDIANTEIR[OA]\s+ESQUERD[OA]\b",
            r"\bTRASEIR[OA]\s+DIREIT[OA]\b",
            r"\bTRASEIR[OA]\s+ESQUERD[OA]\b",
            r"\b(LADO\s+)?DIREIT[OA]\b",
            r"\b(LADO\s+)?ESQUERD[OA]\b",
            r"\bLD\b|\bLE\b",
        ]
        for pattern in replacements:
            text = re.sub(pattern, "", text)
        return re.sub(r"\s+", " ", text).strip(" -/")

    @staticmethod
    def _card_line(card: dict) -> str:
        code = str(card.get("code") or "SEM CÓDIGO").strip()
        desc = str(card.get("description") or "").strip()
        automaker = str(card.get("automaker") or "").strip()
        vehicle = str(card.get("vehicle") or "").strip()
        return f"- Codigo interno {code} | {automaker} | {vehicle} | {desc[:120]}"
