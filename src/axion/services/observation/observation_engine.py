from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import json
import re
import unicodedata

from axion.core.workspace.workspace import Workspace
from axion.config.settings import SETTINGS


@dataclass(frozen=True, slots=True)
class KnowledgeBase:
    brands: set[str]
    vehicles_by_brand: dict[str, set[str]]
    aliases: dict[str, str]
    categories: set[str]
    generations: dict[str, dict[str, list[str]]]


class ObservationEngine:
    """Observa inconsistencias usando somente a Knowledge Base local."""

    def __init__(self, knowledge_dir: Path | None = None) -> None:
        self.knowledge_dir = knowledge_dir or self._default_knowledge_dir()

    def analyze(self, workspace: Workspace) -> dict:
        kb = self._load_knowledge_base()
        cards = self._collect_cards(workspace)
        issues: list[dict] = []

        for index, card in enumerate(cards, start=1):
            issues.extend(self._analyze_card(index, card, kb))

        issue_counts = Counter(issue["type"] for issue in issues)
        issue_severity = Counter(issue["severity"] for issue in issues)
        affected_codes = {
            issue["code"]
            for issue in issues
            if issue.get("code") and issue.get("code") != "SEM CODIGO"
        }

        return {
            "total_products": len(cards),
            "total_issues": len(issues),
            "affected_products": len(affected_codes),
            "issue_counts": issue_counts,
            "issue_severity": issue_severity,
            "issues": issues,
            "knowledge": {
                "brands": len(kb.brands),
                "vehicles": sum(len(items) for items in kb.vehicles_by_brand.values()),
                "aliases": len(kb.aliases),
                "categories": len(kb.categories),
                "generations": len(kb.generations),
            },
        }

    def summary_text(self, workspace: Workspace) -> str:
        report = self.analyze(workspace)
        return (
            f"Produtos analisados: {report['total_products']}\n"
            f"Inconsistencias encontradas: {report['total_issues']}\n"
            f"Produtos afetados: {report['affected_products']}\n"
            f"Criticas: {report['issue_severity'].get('critica', 0)}\n"
            f"Atencao: {report['issue_severity'].get('atencao', 0)}\n"
            f"Informativas: {report['issue_severity'].get('info', 0)}"
        )

    def write_report(self, workspace: Workspace, output_path: Path) -> Path:
        report = self.analyze(workspace)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        lines: list[str] = []
        lines.append("AXION - OBSERVATION ENGINE")
        lines.append("=" * 58)
        lines.append("BUILD 4.3.2")
        lines.append("Modo: observacao somente leitura")
        lines.append("Fonte: Knowledge Base local")
        lines.append("IA: nao utilizada")
        lines.append("Produtos: nao alterados")
        lines.append("")
        lines.append(f"Projeto: {workspace.project.name}")
        lines.append(f"Produtos analisados: {report['total_products']}")
        lines.append(f"Inconsistencias encontradas: {report['total_issues']}")
        lines.append(f"Produtos afetados: {report['affected_products']}")
        lines.append("")
        lines.append("KNOWLEDGE BASE UTILIZADA")
        lines.append(f"- Montadoras canonicas: {report['knowledge']['brands']}")
        lines.append(f"- Veiculos canonicos: {report['knowledge']['vehicles']}")
        lines.append(f"- Aliases conhecidos: {report['knowledge']['aliases']}")
        lines.append(f"- Categorias canonicas: {report['knowledge']['categories']}")
        lines.append(f"- Veiculos com geracoes: {report['knowledge']['generations']}")
        lines.append("")
        lines.append("RESUMO POR TIPO")
        if report["issue_counts"]:
            for issue_type, total in sorted(report["issue_counts"].items()):
                lines.append(f"- {issue_type}: {total}")
        else:
            lines.append("- Nenhuma inconsistencia encontrada.")
        lines.append("")
        lines.append("DETALHES")
        lines.append("-" * 58)
        if not report["issues"]:
            lines.append("Nenhum item para revisar.")
        else:
            for issue in report["issues"]:
                lines.append(
                    f"[{issue['severity'].upper()}] Produto {issue['index']} | "
                    f"Codigo {issue['code']} | {issue['type']}"
                )
                lines.append(f"Campo: {issue['field']}")
                lines.append(f"Valor observado: {issue['value']}")
                lines.append(f"Base KB: {issue['kb_reference']}")
                lines.append(f"Contexto: {issue['context']}")
                lines.append("")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def _analyze_card(self, index: int, card: dict, kb: KnowledgeBase) -> list[dict]:
        issues: list[dict] = []
        code = self._display(card.get("code")) or "SEM CODIGO"
        automaker = self._display(card.get("automaker"))
        vehicle = self._display(card.get("vehicle"))
        category = self._display(card.get("category"))
        description = self._display(card.get("description"))

        normalized_automaker = self._normalize(automaker)
        canonical_automaker = self._canonical_from_kb(normalized_automaker, kb.aliases)
        automaker_in_kb = canonical_automaker in kb.brands

        if not normalized_automaker:
            issues.append(self._issue(index, code, "montadora_ausente", "critica", "automaker", automaker, "brands.json", description))
        elif normalized_automaker not in kb.brands and canonical_automaker in kb.brands:
            issues.append(self._issue(index, code, "montadora_alias_kb", "atencao", "automaker", automaker, f"aliases.json -> {canonical_automaker}", description))
        elif normalized_automaker not in kb.brands:
            issues.append(self._issue(index, code, "montadora_fora_da_kb", "critica", "automaker", automaker, "brands.json", description))

        normalized_vehicle = self._normalize(vehicle)
        canonical_vehicle = self._canonical_from_kb(normalized_vehicle, kb.aliases)
        brand_vehicles = kb.vehicles_by_brand.get(canonical_automaker, set()) if automaker_in_kb else set()
        vehicle_in_brand = canonical_vehicle in brand_vehicles
        vehicle_known_elsewhere = self._vehicle_known_brands(canonical_vehicle, kb)

        if not normalized_vehicle:
            issues.append(self._issue(index, code, "veiculo_ausente", "critica", "vehicle", vehicle, "vehicles.json", description))
        elif automaker_in_kb and normalized_vehicle not in brand_vehicles and vehicle_in_brand:
            issues.append(self._issue(index, code, "veiculo_alias_kb", "atencao", "vehicle", vehicle, f"aliases.json -> {canonical_vehicle}", description))
        elif automaker_in_kb and not vehicle_in_brand and vehicle_known_elsewhere:
            brands = ", ".join(vehicle_known_elsewhere)
            issues.append(self._issue(index, code, "veiculo_incompativel_com_montadora_kb", "critica", "vehicle", vehicle, f"vehicles.json em: {brands}", f"Montadora observada: {automaker}"))
        elif automaker_in_kb and not vehicle_in_brand:
            issues.append(self._issue(index, code, "veiculo_fora_da_kb_para_montadora", "critica", "vehicle", vehicle, f"vehicles.json -> {canonical_automaker}", description))
        elif not automaker_in_kb and normalized_vehicle and vehicle_known_elsewhere:
            brands = ", ".join(vehicle_known_elsewhere)
            issues.append(self._issue(index, code, "veiculo_existe_em_outra_montadora_kb", "info", "vehicle", vehicle, f"vehicles.json em: {brands}", "Montadora observada nao canonica na KB"))

        normalized_category = self._normalize(category)
        if not normalized_category:
            issues.append(self._issue(index, code, "categoria_ausente", "critica", "category", category, "categories.json", description))
        elif normalized_category not in kb.categories:
            issues.append(self._issue(index, code, "categoria_fora_da_kb", "atencao", "category", category, "categories.json", description))

        issues.extend(self._generation_observations(index, code, description, canonical_vehicle, kb))
        return issues

    def _generation_observations(self, index: int, code: str, description: str, canonical_vehicle: str, kb: KnowledgeBase) -> list[dict]:
        if not description:
            return []
        vehicle_generations = kb.generations.get(canonical_vehicle)
        if not vehicle_generations:
            return []
        normalized_description = self._normalize(description)
        issues = []
        for generation, aliases in vehicle_generations.items():
            terms = [generation, *aliases]
            for term in terms:
                normalized_term = self._normalize(term)
                if normalized_term and re.search(rf"\b{re.escape(normalized_term)}\b", normalized_description):
                    if normalized_term != self._normalize(generation):
                        issues.append(
                            self._issue(
                                index,
                                code,
                                "geracao_alias_kb",
                                "info",
                                "description",
                                term,
                                f"generations.json -> {canonical_vehicle} -> {generation}",
                                description,
                            )
                        )
                    return issues
        return issues

    def _load_knowledge_base(self) -> KnowledgeBase:
        brands = {self._normalize(item) for item in self._read_json("brands.json", [])}
        raw_vehicles = self._read_json("vehicles.json", {})
        vehicles_by_brand = {
            self._normalize(brand): {self._normalize(vehicle) for vehicle in vehicles}
            for brand, vehicles in raw_vehicles.items()
        }
        aliases = {
            self._normalize(alias): self._normalize(canonical)
            for alias, canonical in self._read_json("aliases.json", {}).items()
        }
        categories = {self._normalize(item) for item in self._read_json("categories.json", [])}
        raw_generations = self._read_json("generations.json", {})
        generations = {
            self._normalize(vehicle): {
                self._normalize(generation): [self._normalize(alias) for alias in aliases]
                for generation, aliases in generation_groups.items()
            }
            for vehicle, generation_groups in raw_generations.items()
        }
        return KnowledgeBase(
            brands=brands,
            vehicles_by_brand=vehicles_by_brand,
            aliases=aliases,
            categories=categories,
            generations=generations,
        )

    def _read_json(self, name: str, fallback):
        path = self.knowledge_dir / name
        if not path.exists():
            return fallback
        return json.loads(path.read_text(encoding="utf-8"))

    def _collect_cards(self, workspace: Workspace) -> list[dict]:
        cards: list[dict] = []
        seen: set[int] = set()
        for page in workspace.pages:
            for card in page.get("cards", []):
                if id(card) in seen:
                    continue
                seen.add(id(card))
                cards.append(card)
        return cards

    @staticmethod
    def _canonical_from_kb(value: str, aliases: dict[str, str]) -> str:
        return aliases.get(value, value)

    @staticmethod
    def _display(value: object) -> str:
        return str(value or "").strip()

    @staticmethod
    def _issue(index: int, code: str, issue_type: str, severity: str, field: str, value: str, kb_reference: str, context: str) -> dict:
        return {
            "index": index,
            "code": code,
            "type": issue_type,
            "severity": severity,
            "field": field,
            "value": value or "<vazio>",
            "kb_reference": kb_reference,
            "context": context or "-",
        }

    @staticmethod
    def _normalize(value: object) -> str:
        text = str(value or "").strip().upper()
        text = unicodedata.normalize("NFKD", text)
        text = "".join(ch for ch in text if not unicodedata.combining(ch))
        text = re.sub(r"\s+", " ", text)
        return text

    @staticmethod
    def _vehicle_known_brands(vehicle: str, kb: KnowledgeBase) -> list[str]:
        return sorted(brand for brand, vehicles in kb.vehicles_by_brand.items() if vehicle in vehicles)

    @staticmethod
    def _default_knowledge_dir() -> Path:
        return SETTINGS.default_knowledge_dir
