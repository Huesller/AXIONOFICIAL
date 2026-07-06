# AXION Theme Pack V1

Esta build adiciona a fundação segura para temas premium sem decompor UI, sem alterar
Render Engine e sem reescrever Preview/PDF.

## Temas disponíveis

- AXION Premium
- Classic Pro
- Corporate Blue
- Executive Dark
- Minimal Luxury
- Performance Red
- Catalog Magazine

## Contrato

Cada tema é definido por um `ThemeManifest` em:

```text
src/axion/engines/theme_engine/themes/builtin.py
```

O manifesto declara:

- tokens visuais do cliente;
- tokens do PDF;
- aliases legados;
- métricas seguras de grid.

## Fluxo preservado

```text
UI existente
  -> DESIGN_REGISTRY
  -> LayoutContext
  -> Preview/PDF existentes
```

Nenhuma refatoração pesada foi aplicada nesta rodada.
