# AXION V10 Cleanstart Report

## Decisão

A V10 Cleanstart foi criada a partir da AXION V10 Foundation, porém removendo projetos, mídias, DATA legado, aliases de temas legados e arquivos de histórico pré-V10.

## O que foi zerado

- Projetos antigos e recentes.
- `workspace.db` antigo com 2.813 produtos.
- XLSX antigo de importação.
- Fotos de veículos antigas.
- Logos e thumbs antigos.
- Perfis PDF antigos.
- `docs/archive/pre_v10`.
- Aliases internos de temas legados.
- Referências visíveis a temas antigos.

## Estado do DATA

`DATA` contém apenas estrutura vazia para começar do zero:

```text
DATA/
  settings.json
  projects/
  imports/
  assets/
    product_thumbs/
    vehicle_media/
      media_index.json
      vehicles/
      thumbs/
    brand_logos/
  pdf/composition/
  cache/
  exports/
  logs/
```

## Temas

Nenhum tema visual final foi mantido como conteúdo de DATA.

No código, o DesignRegistry ainda possui somente os quatro slots técnicos oficiais para desenvolvimento futuro:

- Editorial
- Luxury
- Dark
- Minimal

Esses slots são estrutura técnica, não temas finais aprovados.

## Próximo passo

Criar do zero, em sprint separada:

1. Theme Engine real.
2. Hero Editorial compacto.
3. Cards premium.
4. PDF final.
5. Importação oficial de dados/imagens.
