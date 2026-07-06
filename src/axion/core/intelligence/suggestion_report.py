from __future__ import annotations

from pathlib import Path

from axion.core.intelligence.suggestion_models import SuggestionAnalysis
from axion.core.workspace.workspace import Workspace


class SuggestionReportWriter:
    def write(self, workspace: Workspace, analysis: SuggestionAnalysis, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        lines: list[str] = []
        lines.append("AXION - SUGGESTION ENGINE")
        lines.append("=" * 58)
        lines.append("BUILD 4.3.4.1")
        lines.append("Modo: sugestoes agrupadas")
        lines.append("Fonte: Knowledge Base local")
        lines.append("IA: nao utilizada")
        lines.append("Apply All: correcoes seguras limitadas a Alias 100%")
        lines.append("")
        lines.append(f"Projeto: {workspace.project.name}")
        lines.append(f"Produtos analisados: {analysis.total_products}")
        lines.append(f"Oportunidades encontradas: {len(analysis.grouped_suggestions)}")
        if analysis.safe_corrections_available > 0:
            lines.append(f"Correcoes seguras disponiveis: {analysis.safe_corrections_available}")
        lines.append(f"Sugestoes automaticas: {analysis.automatic_suggestions}")
        lines.append(f"Sugestoes para revisao: {analysis.review_suggestions}")
        lines.append(f"Revisoes acionaveis: {analysis.manual_suggestions}")
        lines.append(f"Tempo estimado economizado: {analysis.estimated_minutes_saved} min")
        lines.append("")
        lines.append("SUGESTOES AGRUPADAS")
        lines.append("-" * 58)
        if not analysis.suggestions:
            lines.append("Nenhuma sugestao automatica encontrada.")
        for group in analysis.grouped_suggestions:
            lines.append(
                f"{group.kind}: {group.current_value} -> {group.suggested_value} | "
                f"{group.confidence}% | Itens afetados: {group.affected_count}"
            )
            lines.append(f"Campo: {group.field}")
            lines.append(f"Fonte: {group.source}")
            lines.append(f"Codigos: {', '.join(group.codes)}")
            lines.append("")

        lines.append("REVISOES ACIONAVEIS")
        lines.append("-" * 58)
        if not analysis.manual_reviews:
            lines.append("Nenhuma revisao acionavel encontrada.")
        for review in analysis.manual_reviews:
            lines.append(
                f"{review.kind}: {review.current_value} | Campo: {review.field} | "
                f"Produto: {review.product_label} | Codigo: {review.code}"
            )
            lines.append(f"Motivo: {review.reason}")
            lines.append("")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path
