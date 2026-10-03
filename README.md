# Dashboard de Captação de Leads · A Sala do Conselho (SDC · FORM7)

Dashboard **100% na nuvem** do funil **A Sala do Conselho · FORM7**, cruzando a
mídia paga (Meta Ads) com os leads capturados pelo **formulário nativo (Lead Ad)**
do Meta. Build estático (HTML/CSS/JS puro + Chart.js via CDN) publicado no
**GitHub Pages** e reconstruído a cada ~30 min pelo GitHub Actions (disparado
externamente pelo cron-job.org).

**URL pública:** https://scale-ag.github.io/giaco---FORM7/

Somente leitura das planilhas. O build **nunca** escreve de volta.

---

## O que a dash mostra

Funil: **Gasto → Impressões → Alcance → Cliques → Leads**, com CPM, Frequência,
CTR, CPC, Conv (Leads/Cliques) e CPL. Três páginas:

1. **Visão Geral de Leads** — funil + KPIs secundários, evolução diária,
   tabela diária com heatmap e 4 quebras (por anúncio, por plataforma, por
   conjunto e CPL por anúncio).
2. **Captura Meta Ads** — mesmo funil + donut de conversão (clique → lead),
   compilado de anúncios por CPL, tabela diária e as 3 tabelas hierárquicas
   (Campanha → Conjunto → Anúncio) com filtro cruzado bidirecional.
3. **Relatório** — espelha a Visão Geral, mais o painel editável de metas e a
   tabela de anúncios com status de amostra. O bloco "Insights de Tráfego"
   aparece vazio até a Routine do Claude ser criada (ver abaixo).

### Por que não há "Visitas na LP"/ConvLP
O formulário é **nativo do Meta (Lead Ad)**, não uma landing page. Logo não
existe `Landing Page Views` e a dash não mostra Visitas na LP, ConvLP nem CPV.
No lugar entram **Alcance** (Reach) e **Frequência** (Impressões ÷ Alcance), e a
conversão passa a ser **Conv = Leads ÷ Cliques**.

### Regra de LEAD VÁLIDO
Só entra na dashboard o lead que satisfaz **as três** condições
(`build/build.py` → `is_valid_lead`):

1. `is_organic` == `false` (veio de mídia paga, não de alcance orgânico);
2. `campaign_name` começa com `SDC` (sigla do funil "A Sala do Conselho");
3. `full_name`, `email` e `phone_number` preenchidos.

Isso descarta os cadastros de teste e os leads orgânicos. **Consequência:** 100%
dos leads da dash são de mídia paga. O build imprime no log quantos leads foram
descartados e por quê.

### O que NÃO existe nesta conta
Não há MQL/qualificação, compradores, vendas, faturamento, receita, CAC nem
ROAS — não existe fonte de dados para nada disso, então nenhuma dessas métricas
é calculada ou exibida. O funil termina em **Leads/CPL**.

### Fuso horário
`created_time` vem em **America/Sao_Paulo** (com offset `-03:00`). O padrão
(`ACCOUNT_TZ == America/Sao_Paulo`) **não desloca** o dia do lead; o `Day` do
Meta entra como está. Se a conta de anúncios usar outro fuso, basta trocar
`ACCOUNT_TZ_NAME` em `build.py` que `parse_lead_date()` passa a converter a hora
do lead antes de decidir o dia.

### Imposto da mídia paga
`TAX_FACTOR = 1.13806` (13,806%) em `build/build.py`, aplicado **somente** ao
gasto do Meta Ads. O toggle "Imposto Meta" **já vem ligado** — todas as métricas
(gasto, CPM, CPC, CPL) já saem com o imposto. Desligá-lo mostra o gasto bruto.

## Fontes de dados (Google Sheets, somente leitura)

São **duas planilhas separadas**:

| Planilha | ID | Aba (gid) | Colunas usadas |
|---|---|---|---|
| Leads (Lead Ad) — `SDC FORM 7 NOVOOO` | `1a-bUrbN8fuJWPBSEIc24Kp-h--xHeQLTFOLljS50NkQ` | `0` | `created_time` · `campaign_name` · `adset_name` · `ad_name` · `platform` · `is_organic` · `full_name` · `email` · `phone_number` |
| Meta Ads — `Giaco \| SDC \| Planilha Central`, aba `Queries - FORM7` | `1Uep5K2-fJqBxNX-j8rDa-7V-Q2-iCRlz9S6KzR37VsQ` | `1320534268` | `Day` · `Campaign Name` · `Ad Set Name` · `Ad Name` · `Amount Spent` · `Impressions` · `Link Clicks` · `Reach` |

O casamento entre as duas é **exato**, sem heurística:
`campaign_name` = `Campaign Name` · `adset_name` = `Ad Set Name` · `ad_name` = `Ad Name`.

URL de export CSV: `https://docs.google.com/spreadsheets/d/<ID>/export?format=csv&gid=<GID>`

## Rodar/testar local

```bash
python build/build.py --leads-file leads.csv --meta-file queries.csv --out dist/index.html
```

Sem `--leads-file`/`--meta-file` o script busca os CSVs públicos direto do
Google Sheets — o runner do GitHub Actions alcança `docs.google.com`, a maioria
dos sandboxes de agente não.

## Automação

- `.github/workflows/deploy.yml` — roda `build/build.py` e publica no Pages.
  Dispara por `workflow_dispatch` (usado pelo cron-job.org a cada 30 min),
  `schedule` de backup e `push` na `main`.
- `.github/workflows/briefing.yml` — coleta os números do Relatório. **Com o
  agendamento desligado**, porque a Routine do Claude que consome esse JSON
  ainda não existe. Ver o comentário no topo do arquivo para ativar.

Valores exatos para o cron-job.org: **`SETUP-CRON.md`**.
