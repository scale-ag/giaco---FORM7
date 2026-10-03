# CLAUDE.md — Contexto do projeto (Giaco · A Sala do Conselho · FORM7)

> Este arquivo é lido automaticamente pelo Claude Code ao abrir o repositório.
> Ele carrega TODO o contexto necessário para continuar o trabalho sem depender
> de mensagens anteriores. Mantenha-o atualizado.
>
> Este repositório nasceu do template de dashboard de captação de leads
> (`scale-ag/dash-familia-aprovada-mtr-set26`) e **já está configurado para este
> cliente**. A principal diferença é que o formulário aqui é **nativo do Meta
> (Lead Ad)**, não uma landing page — ver "Por que não há Visitas na LP".

---

## O que é

Dashboard de **Captação de Leads** — um app de BI estático (HTML/CSS/JS
puro + Chart.js via CDN) publicado no **GitHub Pages**, que cruza a lista de
**Leads** do formulário nativo do Meta com o gerenciador de mídia paga (Meta
Ads) e se atualiza sozinho a cada ~30 min (build 100% na nuvem via GitHub
Actions, disparado externamente pelo cron-job.org).

- **Cliente:** Giaco · **Funil:** A Sala do Conselho (sigla **SDC**) · **FORM7**
- **Repo:** `scale-ag/giaco---FORM7`
- **URL pública:** https://scale-ag.github.io/giaco---FORM7/
- **Somente leitura** das planilhas. Nunca escrever de volta.

## Funil desta conta

`Gasto → Impressões → Alcance → Cliques → Leads`, com
**CPM · Frequência (impr/alcance) · CTR · CPC · Conv (Leads/Cliques) · CPL**.
Não há etapas depois do lead (ver "O que NÃO existe").

### Por que não há "Visitas na LP"/ConvLP/CPV
O formulário é **nativo do Meta (Lead Ad)** — não existe landing page nem
`Landing Page Views`. O template original (feito para funis de LP) foi adaptado:
a etapa da LP deu lugar a **Alcance** (coluna `Reach` do Meta), surgiu a
**Frequência** (Impressões ÷ Alcance) e a conversão passou a ser
**Conv = Leads ÷ Cliques** (no lugar de ConvLP = Leads ÷ Visitas na LP).

## O que NÃO existe nesta conta (importante)

Não há **MQL/qualificação, compradores, vendas, faturamento, receita, CAC nem
ROAS** — nenhuma fonte de dados alimenta isso, então nada disso é calculado nem
aparece na interface. O funil termina em **Leads/CPL**.

A planilha de Leads tem um questionário de aplicação (8 perguntas: papel
profissional, área de atuação, momento/interesse, desafio, objetivo, orçamento,
canal e período de contato). **Ele não é lido** — esta dash não marca MQL.

Se um dia chegarem compradores/vendas/qualificação, isso é **desenvolvimento
novo** — não há flag escondida.

## Fontes de dados (Google Sheets)

São **duas planilhas separadas**:

| Planilha | ID | Aba (gid) | Colunas usadas |
|---|---|---|---|
| **Leads (Lead Ad)** — `SDC FORM 7 NOVOOO` | `1a-bUrbN8fuJWPBSEIc24Kp-h--xHeQLTFOLljS50NkQ` | `0` | `created_time` · `campaign_name` · `adset_name` · `ad_name` · `platform` · `is_organic` · `full_name` · `email` · `phone_number` |
| **Meta Ads** — `Giaco \| SDC \| Planilha Central`, aba `Queries - FORM7` | `1Uep5K2-fJqBxNX-j8rDa-7V-Q2-iCRlz9S6KzR37VsQ` | `1320534268` | `Day` · `Campaign Name` · `Ad Set Name` · `Ad Name` · `Amount Spent` · `Impressions` · `Link Clicks` · `Reach` |

Constantes em `build.py`: `SPREADSHEET_ID_LEADS`/`GID_LEADS` e
`SPREADSHEET_ID_META`/`GID_META`.
URL de export CSV: `https://docs.google.com/spreadsheets/d/<ID>/export?format=csv&gid=<GID>`

> A aba `Queries - FORM7` traz também uma coluna `Leads` (contagem do próprio
> Meta). A dash **não a usa** — a fonte de verdade dos leads é a lista de leads
> (contagem de cadastros válidos), igual ao template.

### Casamento Leads × Meta Ads (exato, sem heurística)
```
campaign_name == Campaign Name
adset_name    == Ad Set Name
ad_name       == Ad Name
platform      -> posicionamento (ig=Instagram, fb=Facebook)
```
Verificado com os dados reais. Alguns poucos leads apontam para anúncios/campanhas
mais novos que ainda não aparecem na aba de Queries — eles contam como lead
mesmo assim; o gasto só é atribuído quando o nome existe nos dois lados.

### Regra de LEAD VÁLIDO (`build.py` → `is_valid_lead`)
Só entra na dashboard o lead que satisfaz **as três** condições:
1. `is_organic` == `false` (mídia paga, não orgânico);
2. `campaign_name` começa com `MAIN_PRODUCT_PREFIX` (`SDC`);
3. `full_name`, `email` e `phone_number` preenchidos.

`is_test_lead()` é uma rede de segurança extra (nome/e-mail literalmente
"teste"/"test" ou domínio de teste, incluindo `@meta.com`). O build imprime no
log quantos leads foram descartados e por qual condição.

### Fuso horário
`created_time` vem em **America/Sao_Paulo** (offset `-03:00` explícito). O padrão
é **não deslocar** o dia (`ACCOUNT_TZ_NAME == America/Sao_Paulo`): o dia do lead
é a data local de São Paulo e o `Day` do Meta entra como está. Se confirmar-se
que a conta de anúncios usa outro fuso (ex.: America/Noronha, UTC−2), troque
`ACCOUNT_TZ_NAME` em `build.py` e `parse_lead_date()` passa a converter a hora do
lead antes de decidir o dia.

### Imposto da mídia paga
`TAX_FACTOR = 1.13806` (13,806%) em `build.py`, aplicado **somente** ao gasto do
Meta Ads. O toggle "Imposto Meta" fica **ativo por padrão** (`STATE.tax=true` em
`app.js`) e aplica o fator no gasto e em todos os derivados (CPM, CPC, CPL) via
`taxf()`, que só multiplica `a.sp`. Desligar o toggle volta ao gasto sem imposto.

## Arquitetura / arquivos

```
build/build.py            # lê os 2 CSVs (read-only), aplica is_valid_lead(), emite REGISTROS BRUTOS (leads[]/meta[]); render() costura os arquivos abaixo
build/template.html       # esqueleto HTML. Placeholders __STYLES__, __APP_JS__, __DATA_JSON__, __BUILD_ID__, __GENERATED_BRT__
build/identidade-visual.css  # TODAS as cores (tema claro=padrão / escuro). Mexa AQUI p/ trocar só cor
build/estilos.css         # layout/componentes (sidebar, topbar, period-picker, funil, tabelas, gráficos, aba Relatório)
build/app.js              # lógica + renderização (KPIs, funil, tabelas, filtro cruzado, period-picker, heatmap, Relatório)
build/relatorios.json     # Insights de Tráfego por período (aba Relatório) — VERSIONADO; lido no build, sem API. Hoje {} (Routine não criada).
build/relatorios_dados.json      # números brutos por período (insumo p/ a Routine escrever relatorios.json) — não lido pelo site. Hoje {}.
build/relatorio_lib.py           # datas/agregação compartilhadas (usada por coletar_dados_relatorio.py)
build/coletar_dados_relatorio.py # gera relatorios_dados.json (só números, sem texto) — roda no briefing.yml (agendamento DESLIGADO)
build/GUIA-RELATORIOS.md            # formato/estrutura dos Insights da aba Relatório (os 7 blocos)
build/GUIA-INTERPRETACAO-METRICAS.md # regras de diagnóstico por métrica
.github/workflows/deploy.yml    # roda build.py e publica no Pages (workflow_dispatch + schedule + push)
.github/workflows/briefing.yml  # roda coletar_dados_relatorio.py e commita relatorios_dados.json na main (cron DESLIGADO)
dist/index.html           # saída gerada (gitignored; o Actions reconstrói)
GUIA-REPLICACAO.md        # como replicar este modelo para outros relatórios/clientes
SETUP-CRON.md             # valores exatos do cron-job.org (só o token fica como TOKEN_AQUI)
```

### Aba Relatório
Terceira página. **Espelha a Visão Geral** (mesmo funil/KPIs/gráficos/tabela
diária, via `renderGeralCore(REL_IDS)`) e, abaixo, acrescenta: painel de
**Metas & parâmetros** editável (Meta CPL, volume mín. amostral, N dias p/
corte; persiste em `localStorage['dm_metas']`), a tabela de **Anúncios** (com
Status "Avaliável"/"Em observação", ranqueada por volume de leads e, no empate,
menor CPL) e os **Insights de Tráfego** (texto por período, lido de
`build/relatorios.json`; hoje vazio).

### Briefing automático (Routine do Claude) — INATIVO
`build/relatorios.json` e `build/relatorios_dados.json` estão vazios (`{}`) e o
`schedule` do `briefing.yml` está comentado: a Routine do Claude que redige os
Insights não foi criada para este cliente. Instruções para ativar no topo do
`briefing.yml`.

O `build.py` **não agrega**: exporta as linhas cruas e TODA a lógica (filtros de
data, filtro cruzado, KPIs, tabelas, gráficos, heatmap, imposto) roda no navegador.

## Rodar/testar local

```bash
python build/build.py --leads-file leads.csv --meta-file queries.csv --out dist/index.html
# (o sandbox do agente NÃO alcança docs.google.com; use CSVs locais para testar.
#  O runner do GitHub Actions tem internet e busca os CSVs ao vivo.)
```

**Regras obrigatórias das tabelas** (ver `GUIA-REPLICACAO.md`): cabeçalho sticky;
ordenação tri‑state; colunas redimensionáveis (persist localStorage); linha
"Total Geral" fixa; dimensão nunca truncada; seleção com toggle + Ctrl multi;
filtro cruzado bidirecional; tabela diária com último dia no topo; heatmap de cor
fixa por métrica (**Gasto=vermelho · Leads=azul**).

## Publicação — problemas conhecidos
1. **Push:** se a integração GitHub da sessão for somente‑leitura (403), o caminho
   é `git push` direto para `github.com` com o **PAT do usuário**. Nunca gravar o
   token no `.git/config` (usar URL efêmera `https://x-access-token:<TOKEN>@github.com/...`).
2. **cron-job.org só funciona na `main`:** `workflow_dispatch` só existe na branch
   padrão. Levar `build/` + `.github/workflows/deploy.yml` para a `main`.
3. **Pages liga sozinho:** `actions/configure-pages` com `enablement: true`
   (precisa `permissions: pages: write, id-token: write`).
4. **Proxy do sandbox:** o ambiente do agente costuma NÃO alcançar `docs.google.com`,
   `*.github.io` nem a API REST de Actions/Pages — mas o runner do Actions alcança tudo.
5. **Token exposto:** se um token foi colado no chat, **revogar e gerar um novo**.

## Branch / git
- Desenvolvimento na branch designada da sessão (`claude/sala-conselho-dashboard-zpi4jo`);
  manter sincronizada com `main`.
