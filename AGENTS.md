# AGENTS.md — Dash Captação de Leads · Giaco (A Sala do Conselho · FORM7)

> Contexto completo em **`CLAUDE.md`** (mesma pasta) — leia-o antes de mexer no
> projeto. Este arquivo é um resumo para agentes/ferramentas que seguem a
> convenção `AGENTS.md`.

## O essencial em 7 linhas

- **Repo:** `scale-ag/giaco---FORM7` · **Pages:** https://scale-ag.github.io/giaco---FORM7/
- **Fontes:** duas planilhas Google (Leads do Lead Ad + aba `Queries - FORM7` do Meta Ads), somente leitura. IDs/gids no topo de `build/build.py`.
- **Funil:** `Gasto → Impressões → Alcance → Cliques → Leads`. Termina no lead.
- **Formulário NATIVO (Lead Ad):** não há landing page, então não existem Visitas na LP/ConvLP/CPV. Entram Alcance (Reach) + Frequência; conversão = Leads/Cliques (Conv).
- **Lead válido:** `is_organic=false` **e** campanha começando com `SDC` **e** nome/e-mail/telefone preenchidos (`is_valid_lead`).
- **Casamento:** `campaign_name`/`adset_name`/`ad_name` iguais aos do Meta (`Campaign/Ad Set/Ad Name`). `platform` (ig/fb) = posicionamento.
- **Fuso:** `created_time` em America/Sao_Paulo; padrão sem deslocamento (`ACCOUNT_TZ == America/Sao_Paulo`). Trocar `ACCOUNT_TZ_NAME` em `build.py` se a conta usar outro fuso.
- **Imposto:** `TAX_FACTOR=1.13806`; toggle "Imposto Meta" **ligado por padrão** (todas as métricas já saem com imposto).
- **Não existe nesta conta:** MQL, compradores, vendas, faturamento, receita, CAC, ROAS. Não reintroduzir sem fonte de dados.
- **Build:** `python build/build.py --leads-file leads.csv --meta-file queries.csv --out dist/index.html` (sem os flags, busca os CSVs públicos — precisa alcançar `docs.google.com`).

## Onde mexer

| Quero mudar… | Arquivo |
|---|---|
| IDs/gids das planilhas, regra de lead válido, imposto, limiares de amostra, fuso | `build/build.py` (constantes no topo + `is_valid_lead`) |
| Só as cores (tema claro/escuro) | `build/identidade-visual.css` |
| Layout/componentes | `build/estilos.css` |
| KPIs, funil, tabelas, gráficos, filtro cruzado | `build/app.js` |
| Título, logo, textos fixos da página | `build/template.html` |
| Publicação | `.github/workflows/deploy.yml` · `SETUP-CRON.md` |

`build/build.py` **não agrega**: exporta as linhas cruas (`leads[]`/`meta[]`) e
TODA a lógica (filtros de data, filtro cruzado, KPIs, tabelas, gráficos, heatmap,
imposto) roda no navegador, em `app.js`. `render()` costura
`template.html` + `identidade-visual.css` + `estilos.css` + `app.js` nos
placeholders `__STYLES__`/`__APP_JS__`/`__DATA_JSON__`.

## Insights de Tráfego (aba Relatório) — inativos

`build/relatorios.json` e `build/relatorios_dados.json` estão vazios (`{}`) e o
`schedule` do `.github/workflows/briefing.yml` está **comentado**: a Routine do
Claude que redige os Insights não foi criada para este cliente. Instruções para
ativar no topo do `briefing.yml`.

## Antes de publicar

Testar local com CSVs de amostra: 3 páginas, tema claro/escuro, multi-seleção
(Ctrl) nas tabelas hierárquicas, filtro cruzado e seletor de período.
Ver `GUIA-REPLICACAO.md` para os detalhes de implementação (engine de tabela,
filtro cruzado, gráficos Chart.js).
