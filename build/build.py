#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gera a dashboard estatica (index.html) do funil de Captacao de Leads do funil
"A Sala do Conselho" (SDC · FORM7) a partir de DUAS planilhas publicas do Google
Sheets (somente leitura):

  - "SDC FORM 7 NOVOOO" (aba unica, gid 0): fonte PRINCIPAL de leads — cada linha
    e uma submissao do FORMULARIO NATIVO (Lead Ad) do Meta, ja com a atribuicao
    de campanha/conjunto/anuncio e a plataforma (Instagram/Facebook). Usada em
    TODOS os graficos/cards/tabelas/conversoes.
  - "Giaco | SDC | Planilha Central" (aba "Queries - FORM7", gid 1320534268):
    investimento/impressoes/cliques/alcance do gerenciador de midia (Meta Ads),
    linha por dia x campanha x conjunto x anuncio.

LEAD VALIDO (decisao do cliente): so entra na dashboard o lead que veio de
MIDIA PAGA (nao organico) E esta completo. As tres condicoes sao obrigatorias —
ver is_valid_lead():
  1. is_organic == false  (veio de anuncio, nao de alcance organico);
  2. campaign_name comeca com MAIN_PRODUCT_PREFIX ("SDC");
  3. nome, email e telefone preenchidos.
Isso descarta os leads de teste e os cadastros organicos sem atribuicao de
anuncio. Consequencia: 100% dos leads da dash sao de midia paga, entao a Visao
Geral e a pagina de midia paga olham para o mesmo universo, mudando so as quebras.

O casamento com o Meta Ads e EXATO, sem heuristica (os nomes do gerenciador ja
vem iguais nos dois lados):
    campaign_name == Campaign Name · adset_name == Ad Set Name · ad_name == Ad Name

FUNIL DESTA CONTA: Gasto -> Impressoes -> Alcance -> Cliques -> Leads, com
CPM · Frequencia · CTR · CPC · Conv (Leads/Cliques) · CPL.

FORA DE ESCOPO NESTA CONTA (decisao do cliente — nao ha fonte de dados):
MQL/qualificacao, compradores, vendas, faturamento, receita, CAC e ROAS. Nada
disso e calculado aqui nem aparece na interface; o funil termina em Leads/CPL.
Como o formulario e NATIVO do Meta (Lead Ad), NAO existe "landing page" — por
isso nao ha "Visitas na LP", ConvLP nem CPV (o modelo deste template, feito para
funis de LP, foi adaptado: a etapa da LP deu lugar a Alcance, e a conversao
passou a ser Leads/Cliques). A planilha de Queries tambem traz uma coluna
"Leads" (contagem do proprio Meta); a dash NAO a usa — a fonte de verdade dos
leads e a lista de leads (contagem de cadastros validos), igual ao template.

Este script apenas LE as planilhas (export CSV publico) e emite os REGISTROS
BRUTOS (leads[] e meta[]) dentro do HTML. Todos os filtros, agregacoes, KPIs,
tabelas e graficos sao calculados no navegador (client-side). Nunca escreve
nada de volta.

Teste local: --leads-file / --meta-file apontando para CSVs baixados.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

# Planilha de Leads ("SDC FORM 7 NOVOOO") — fonte principal (formulario nativo do Meta).
SPREADSHEET_ID_LEADS = "1a-bUrbN8fuJWPBSEIc24Kp-h--xHeQLTFOLljS50NkQ"
GID_LEADS = "0"
# Planilha central ("Giaco | SDC | Planilha Central"), aba "Queries - FORM7" — midia paga.
SPREADSHEET_ID_META = "1Uep5K2-fJqBxNX-j8rDa-7V-Q2-iCRlz9S6KzR37VsQ"
GID_META = "1320534268"
EXPORT_URL = "https://docs.google.com/spreadsheets/d/{sid}/export?format=csv&gid={gid}"

# Identificação do cliente/conta (usada só em textos/relatórios — não afeta o cruzamento de dados).
CLIENT_NAME = "Giaco"
MAIN_PRODUCT = "A Sala do Conselho · FORM7"
# Sigla do funil / prefixo comum a TODAS as campanhas da conta. Extraída do
# padrão de nomenclatura do gerenciador:
#   SDC | E2-CAP | P1-FRIO | | 2026-07-22 | PFRIO|  FORM7
#   ^^^   ^^^^^^   ^^^^^^^   .............  estrutura/data
#   sigla etapa    público
# Só existe UMA sigla nesta conta (SDC = "Sala do Conselho"); é ela que valida o
# lead como sendo desta operação (ver is_valid_lead).
MAIN_PRODUCT_PREFIX = "SDC"

# --------------------------------------------------------------------------- #
# Fusos horarios — a planilha de Leads grava "created_time" em America/Sao_Paulo
# (vem com o offset -03:00 explicito), e o campo "Day" do Meta Ads e' um dia ja
# fechado. Diferente do template de LP (cuja conta de anuncios estava em Noronha,
# UTC-2), NAO ha confirmacao de que esta conta use um fuso diferente de Sao Paulo,
# entao o padrao e NAO deslocar o dia do lead: ACCOUNT_TZ == LEADS_TZ. Se a conta
# de anuncios desta operacao estiver em outro fuso (ex.: America/Noronha), basta
# trocar ACCOUNT_TZ_NAME abaixo que parse_lead_date() passa a converter a hora do
# lead antes de decidir o dia (o "Day" do Meta entra como esta).
LEADS_TZ_NAME = "America/Sao_Paulo"    # fuso em que a planilha de Leads grava a hora
ACCOUNT_TZ_NAME = "America/Sao_Paulo"  # fuso da conta de anuncios (dia de referencia da dash)
try:                                    # tzdata do sistema (runner do Actions tem)
    from zoneinfo import ZoneInfo
    LEADS_TZ = ZoneInfo(LEADS_TZ_NAME)
    ACCOUNT_TZ = ZoneInfo(ACCOUNT_TZ_NAME)
except Exception:                       # sem tz database: offset fixo equivalente
    LEADS_TZ = timezone(timedelta(hours=-3))
    ACCOUNT_TZ = timezone(timedelta(hours=-3))

BRT = timezone(timedelta(hours=-3))   # horario de Brasilia (so p/ o carimbo "ultima atualizacao")
TAX_FACTOR = 1.13806   # fator de imposto/taxa sobre o gasto de mídia paga (Meta Ads) = 13,806%.
                       # O toggle "Imposto Meta" ja vem LIGADO (app.js STATE.tax=true): todas as
                       # metricas (gasto, CPM, CPC, CPL) ja saem com o imposto aplicado. Desligar
                       # o toggle mostra o gasto bruto. Ajuste apenas se o cliente tiver outro fator.

# --------------------------------------------------------------------------- #
# Regras da aba Relatório (Top anúncios)
# --------------------------------------------------------------------------- #
# Amostra mínima para julgar um anúncio como "vencedor". Abaixo disso ele entra
# como "Em observação" (dado insuficiente) — nunca é classificado só porque teve
# 1 resultado com pouco investimento.
SAMPLE_MIN_SPEND = 100.0   # gasto mínimo (R$) para amostra relevante
SAMPLE_MIN_LEADS = 3       # leads mínimos para julgar o anúncio
TOP_ADS_N = 10             # nº de linhas em Top anúncios

# Metas & parâmetros da conta (DEFAULTS do painel editável da aba Relatório).
# São só o valor inicial: o usuário edita no navegador (persistido em
# localStorage) e as tabelas de anúncios recolorem o CPL e reavaliam a amostra
# ao vivo. None = "meta não definida" (métrica aparece sem cor até o gestor
# preencher).
META_CPL = None            # meta de CPL (R$/lead); None = não definida
VOLUME_MIN_AMOSTRAL = SAMPLE_MIN_LEADS  # conversões (leads) mínimas p/ amostra confiável
N_DIAS_CORTE = 5           # dias consecutivos acima do teto p/ considerar corte


# --------------------------------------------------------------------------- #
# Leitura
# --------------------------------------------------------------------------- #
FETCH_RETRIES = 3       # tentativas totais em caso de timeout/erro de rede no export CSV
FETCH_RETRY_DELAY = 15  # segundos entre tentativas (o Google Sheets às vezes trava a resposta)


def fetch_csv(url: str) -> list[list[str]]:
    req = urllib.request.Request(url, headers={"User-Agent": "dash-sdc-form7-bot/1.0"})
    last_err: Exception | None = None
    for attempt in range(1, FETCH_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            return list(csv.reader(io.StringIO(raw)))
        except (TimeoutError, urllib.error.URLError) as exc:
            last_err = exc
            if attempt < FETCH_RETRIES:
                print(f"[fetch_csv] tentativa {attempt}/{FETCH_RETRIES} falhou ({exc!r}); "
                      f"tentando de novo em {FETCH_RETRY_DELAY}s...", file=sys.stderr)
                time.sleep(FETCH_RETRY_DELAY)
    raise last_err


def read_csv_file(path: str) -> list[list[str]]:
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        return list(csv.reader(f))


def load_rows(url: str, local: str | None) -> list[list[str]]:
    return read_csv_file(local) if local else fetch_csv(url)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm(s: str | None) -> str:
    return strip_accents((s or "").strip().lower())


def to_float(v) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d,.\-]", "", str(v).strip())
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def parse_date(v: str) -> str | None:
    """Dia SEM conversao de fuso — usado no "Day" do Meta Ads, que ja vem fechado
    (o fuso de referencia da dash). Para os leads use parse_lead_date()."""
    if not v:
        return None
    s = str(v).strip()
    if not s:
        return None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    s = s.split()[0]          # "08/09/2026 15:15" -> "08/09/2026"
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y", "%b %d, %Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


# --------------------------------------------------------------------------- #
# Regra de LEAD VÁLIDO
# --------------------------------------------------------------------------- #
# Rede de segurança para o caso de um cadastro de teste chegar COM atribuição de
# anúncio. Bate só em nome/e-mail que são literalmente "teste"/"test"
# (opcionalmente numerados) ou em e-mail de domínio de teste — nunca em nome real
# que apenas contenha essas letras.
_TEST_NAME_RE = re.compile(r"^(teste?\d*)(\s+teste?\d*)*$")
_TEST_EMAIL_DOMAINS = ("teste.com", "test.com", "example.com", "meta.com")


def parse_lead_date(v: str) -> str | None:
    """Dia do lead no fuso da conta de anuncios.

    created_time vem em ISO com offset, ex.: "2026-08-31T07:56:55-03:00"
    (America/Sao_Paulo). Convertemos para ACCOUNT_TZ antes de extrair o dia — com
    o padrao ACCOUNT_TZ == America/Sao_Paulo isso NAO desloca nada (o dia e' o
    mesmo); se um dia a conta de anuncios estiver noutro fuso, basta trocar
    ACCOUNT_TZ_NAME em cima e a conversao passa a valer. Devolve "YYYY-MM-DD"."""
    if not v:
        return None
    s = str(v).strip()
    if not s:
        return None
    # ISO 8601 com offset (formato do export do Lead Ad do Meta)
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is not None:
            return dt.astimezone(ACCOUNT_TZ).strftime("%Y-%m-%d")
        return dt.replace(tzinfo=LEADS_TZ).astimezone(ACCOUNT_TZ).strftime("%Y-%m-%d")
    except ValueError:
        pass
    # formatos sem "T"/offset
    s2 = re.sub(r"\s+", " ", s)
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s2, fmt)
        except ValueError:
            continue
        return dt.replace(tzinfo=LEADS_TZ).astimezone(ACCOUNT_TZ).strftime("%Y-%m-%d")
    return parse_date(s)


def is_organic(v: str) -> bool:
    return norm(v) in ("true", "1", "sim", "yes", "verdadeiro")


def is_test_lead(name: str, email: str) -> bool:
    if _TEST_NAME_RE.match(norm(name)):
        return True
    e = norm(email)
    if "@" in e:
        local, _, domain = e.partition("@")
        if domain in _TEST_EMAIL_DOMAINS or _TEST_NAME_RE.match(local):
            return True
    return False


def is_valid_lead(organic: str, campaign: str, name: str, email: str, phone: str) -> bool:
    """Lead que entra na dashboard (decisao do cliente): veio de MIDIA PAGA (nao
    organico), e' da campanha desta operacao (prefixo SDC) e esta com o cadastro
    completo. Qualquer uma das tres condicoes falhando descarta a linha — e' assim
    que os leads de teste e os cadastros organicos ficam de fora da contagem."""
    if is_organic(organic):
        return False
    if not norm(campaign).startswith(norm(MAIN_PRODUCT_PREFIX)):
        return False
    if not (name.strip() and email.strip() and phone.strip()):
        return False
    return not is_test_lead(name, email)


def first_last_initial(name: str) -> str:
    parts = (name or "").strip().split()
    if not parts:
        return "—"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][:1]}."


def mask_email(e: str) -> str:
    e = (e or "").strip()
    if "@" not in e:
        return "—"
    user, dom = e.split("@", 1)
    keep = user[:2] if len(user) > 2 else user[:1]
    return f"{keep}****@{dom}"


def mask_phone(p: str) -> str:
    digits = re.sub(r"\D", "", p or "")   # tira o prefixo "p:" e o "+", sobra só dígito
    return f"…{digits[-4:]}" if len(digits) >= 4 else "—"


# Plataforma (coluna "platform" do Lead Ad) -> rótulo legível para o gráfico
# "Leads por posicionamento". É o que esta conta tem no lugar do posicionamento
# detalhado (Feed/Stories/Reels) de um funil de LP.
PLACEMENT_LABELS = {
    "ig": "Instagram",
    "instagram": "Instagram",
    "fb": "Facebook",
    "facebook": "Facebook",
    "msg": "Messenger",
    "an": "Audience Network",
    "audience_network": "Audience Network",
}


def pretty_placement(v: str) -> str:
    s = (v or "").strip()
    if not s:
        return "Não informado"
    return PLACEMENT_LABELS.get(norm(s), s)


# --------------------------------------------------------------------------- #
# Indexacao das colunas
# --------------------------------------------------------------------------- #
def header_index(header, wanted, fallback):
    idx = {}
    hn = [norm(h) for h in header]
    for key, aliases in wanted.items():
        found = None
        for a in aliases:
            a = norm(a)
            for i, h in enumerate(hn):
                if h == a or (a and a in h):
                    found = i
                    break
            if found is not None:
                break
        idx[key] = found if found is not None else fallback.get(key)
    return idx


def cell(row, i):
    if i is None or i < 0 or i >= len(row):
        return ""
    return (row[i] or "").strip()


# --------------------------------------------------------------------------- #
# Processamento -> registros brutos
# --------------------------------------------------------------------------- #
def load_ajustes_manuais(meta_existente):
    """Gasto lançado à mão (build/ajustes_manuais.json) p/ campanhas que ainda não
    aparecem na aba Queries. Valores vêm COM imposto (como no Gerenciador) e são
    convertidos p/ "sem imposto" (÷ TAX_FACTOR) — o toggle da dash reaplica o fator.
    Ajuste é ignorado se a campanha já existir na aba Queries (evita duplicar)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ajustes_manuais.json")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            ajustes = (json.load(f) or {}).get("ajustes") or []
    except (OSError, ValueError) as e:
        print(f"AVISO: ajustes_manuais.json ilegível ({e}) — ignorado", file=sys.stderr)
        return []
    camps = {norm(m["camp"]) for m in meta_existente}
    out = []
    for a in ajustes:
        camp = (a.get("campanha") or "").strip()
        day = parse_date(str(a.get("dia") or ""))
        if not camp or not day:
            print(f"AVISO: ajuste manual sem campanha/dia válido: {a}", file=sys.stderr)
            continue
        if norm(camp) in camps:
            print(f"  ajuste manual ignorado (campanha já está na aba Queries): {camp}", file=sys.stderr)
            continue
        out.append({
            "d": day,
            "camp": camp,
            "adset": (a.get("conjunto") or "").strip() or "(sem conjunto)",
            "ad": (a.get("anuncio") or "").strip() or "(sem anúncio)",
            "sp": round(to_float(a.get("gasto_com_imposto")) / TAX_FACTOR, 4),
            "im": to_float(a.get("impressoes")),
            "cl": to_float(a.get("cliques")),
            "rc": to_float(a.get("alcance")),
        })
        print(f"  ajuste manual aplicado: {camp} · {day} · R$ {to_float(a.get('gasto_com_imposto')):,.2f} (com imposto)",
              file=sys.stderr)
    return out


def process(leads_rows, meta_rows):
    lheader = leads_rows[0] if leads_rows else []
    lidx = header_index(
        lheader,
        {"created": ["created_time", "data_inscricao", "data"], "name": ["full_name", "nome", "name"],
         "email": ["email", "e-mail"], "phone": ["phone_number", "telefone", "phone"],
         "organic": ["is_organic", "organic"], "campaign": ["campaign_name", "campaign"],
         "adset": ["adset_name", "ad set name", "adset"], "ad": ["ad_name", "ad name"],
         "placement": ["platform", "plataforma"]},
        {"created": 1, "name": 22, "email": 21, "phone": 23, "organic": 10,
         "campaign": 7, "adset": 5, "ad": 3, "placement": 11},
    )

    leads = []
    descartados = {"organico": 0, "fora_da_campanha": 0, "incompleto": 0, "teste": 0}
    for row in leads_rows[1:]:
        if not any((c or "").strip() for c in row):
            continue
        organic = cell(row, lidx["organic"])
        campaign = cell(row, lidx["campaign"])
        name = cell(row, lidx["name"])
        email = cell(row, lidx["email"])
        phone = cell(row, lidx["phone"])
        if not is_valid_lead(organic, campaign, name, email, phone):
            if is_organic(organic):
                descartados["organico"] += 1
            elif not norm(campaign).startswith(norm(MAIN_PRODUCT_PREFIX)):
                descartados["fora_da_campanha"] += 1
            elif not (name.strip() and email.strip() and phone.strip()):
                descartados["incompleto"] += 1
            else:
                descartados["teste"] += 1
            continue
        leads.append({
            "d": parse_lead_date(cell(row, lidx["created"])),
            # Todo lead que chega aqui é, por definição, de mídia paga.
            "src": "meta",
            "plat": pretty_placement(cell(row, lidx["placement"])),
            "camp": campaign,
            "adset": cell(row, lidx["adset"]) or "(sem conjunto)",
            "ad": cell(row, lidx["ad"]) or "(sem anúncio)",
            "nm": first_last_initial(name),
            "em": mask_email(email),
            "ph": mask_phone(phone),
        })

    mheader = meta_rows[0] if meta_rows else []
    midx = header_index(
        mheader,
        {"day": ["day", "data"], "campaign": ["campaign name", "campaign"],
         "adset": ["ad set name", "adset"], "ad": ["ad name"],
         "spent": ["amount spent", "valor gasto", "gasto"], "impr": ["impressions", "impress"],
         "clicks": ["link clicks", "clicks", "cliques"], "reach": ["reach", "alcance"]},
        {"day": 0, "campaign": 1, "adset": 2, "ad": 3, "spent": 4, "impr": 5, "clicks": 6, "reach": 8},
    )

    meta = []
    for row in meta_rows[1:]:
        if not any((c or "").strip() for c in row):
            continue
        day = parse_date(cell(row, midx["day"]))
        camp = cell(row, midx["campaign"])
        if not day and not camp:
            continue
        meta.append({
            "d": day,
            "camp": camp or "(sem campanha)",
            "adset": cell(row, midx["adset"]) or "(sem conjunto)",
            "ad": cell(row, midx["ad"]) or "(sem anúncio)",
            "sp": round(to_float(cell(row, midx["spent"])), 4),
            "im": to_float(cell(row, midx["impr"])),
            "cl": to_float(cell(row, midx["clicks"])),
            "rc": to_float(cell(row, midx["reach"])),
        })

    meta.extend(load_ajustes_manuais(meta))

    dates = sorted({d for d in ([l["d"] for l in leads if l["d"]] + [m["d"] for m in meta if m["d"]])})
    now_brt = datetime.now(BRT)              # carimbo "ultima atualizacao" (hora local do gestor)
    hoje_conta = datetime.now(ACCOUNT_TZ)    # "hoje" do funil = dia no fuso da conta de anuncios
    return {
        "build": {
            "generated_at_brt": now_brt.strftime("%d/%m/%Y %H:%M"),
            "build_id": datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
            "today": hoje_conta.strftime("%Y-%m-%d"),
            "date_min": dates[0] if dates else None,
            "date_max": dates[-1] if dates else None,
            "tax_factor": TAX_FACTOR,
            "leads_tz": LEADS_TZ_NAME,
            "account_tz": ACCOUNT_TZ_NAME,
            "client_name": CLIENT_NAME,
            "main_product": MAIN_PRODUCT,
            # config da aba Relatório (lida pelo front)
            "sample_min_spend": SAMPLE_MIN_SPEND,
            "sample_min_leads": SAMPLE_MIN_LEADS,
            "top_ads_n": TOP_ADS_N,
            # metas & parâmetros (defaults do painel editável; None = não definida)
            "meta_cpl": META_CPL,
            "volume_min_amostral": VOLUME_MIN_AMOSTRAL,
            "n_dias_corte": N_DIAS_CORTE,
            # diagnóstico da regra de lead válido (exibido no rodapé da dash)
            "leads_descartados": descartados,
        },
        "leads": leads,
        "meta": meta,
        # Insights de Tráfego (texto pré-escrito, lido de relatorios.json). Preenchido
        # em main() via load_briefings(); fica {} se relatorios.json não existir.
        "briefings": {},
    }


# --------------------------------------------------------------------------- #
# Insights de Tráfego (aba Relatório)
# --------------------------------------------------------------------------- #
def load_briefings(path: str) -> dict:
    """Lê build/relatorios.json. Estrutura:
        {"generated_at": "...", "periodos": {"<preset>": {...}, ...}}
    Retorna o dict inteiro (ou {} se o arquivo não existir/for inválido).
    A geração NÃO acontece aqui — este build só lê o texto já pronto, sem
    chamar nenhuma API (custo zero no build/no navegador)."""
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else {}
    except (ValueError, OSError):
        return {}


# --------------------------------------------------------------------------- #
# Render
# --------------------------------------------------------------------------- #
def render(data, template_path):
    # A dashboard e montada a partir de arquivos separados (visual x logica):
    #   template.html          -> esqueleto HTML (placeholders __STYLES__/__APP_JS__)
    #   identidade-visual.css  -> TODAS as cores (edite aqui p/ mexer so em cor)
    #   estilos.css            -> layout/componentes
    #   app.js                 -> logica + renderizacao
    # Esta funcao so COSTURA os arquivos e injeta os dados; nao altera nada deles.
    base = os.path.dirname(os.path.abspath(template_path))

    def readf(name):
        with open(os.path.join(base, name), "r", encoding="utf-8") as f:
            return f.read()

    with open(template_path, "r", encoding="utf-8") as f:
        tpl = f.read()
    styles = readf("identidade-visual.css") + "\n" + readf("estilos.css")
    tpl = tpl.replace("__STYLES__", styles)
    tpl = tpl.replace("__APP_JS__", readf("app.js"))
    tpl = tpl.replace("__DATA_JSON__", json.dumps(data, ensure_ascii=False))
    tpl = tpl.replace("__BUILD_ID__", data["build"]["build_id"])
    tpl = tpl.replace("__GENERATED_BRT__", data["build"]["generated_at_brt"])
    return tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads-file", help="CSV local da planilha de Leads (fonte principal)")
    ap.add_argument("--meta-file", help="CSV local da aba Queries - FORM7 (Meta Ads)")
    ap.add_argument("--template", default="build/template.html")
    ap.add_argument("--out", default="dist/index.html")
    args = ap.parse_args()

    leads_rows = load_rows(EXPORT_URL.format(sid=SPREADSHEET_ID_LEADS, gid=GID_LEADS), args.leads_file)
    meta_rows = load_rows(EXPORT_URL.format(sid=SPREADSHEET_ID_META, gid=GID_META), args.meta_file)

    data = process(leads_rows, meta_rows)

    # Insights de Tráfego (texto pré-escrito) — lidos do arquivo versionado ao
    # lado do template. Sem chamada de API no build.
    briefings_path = os.path.join(os.path.dirname(os.path.abspath(args.template)), "relatorios.json")
    data["briefings"] = load_briefings(briefings_path)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(render(data, args.template))

    b = data["build"]
    d = b["leads_descartados"]
    sp = sum(m["sp"] for m in data["meta"])
    print("== build ok ==", file=sys.stderr)
    print(f"  periodo   : {b['date_min']} -> {b['date_max']}", file=sys.stderr)
    print(f"  leads     : {len(data['leads'])} válidos "
          f"(mídia paga + campanha {MAIN_PRODUCT_PREFIX} + cadastro completo)", file=sys.stderr)
    print(f"  descartados: {d['organico']} orgânicos · "
          f"{d['fora_da_campanha']} fora da campanha · {d['incompleto']} incompletos · "
          f"{d['teste']} de teste", file=sys.stderr)
    print(f"  meta      : {len(data['meta'])} linhas · gasto R$ {sp:,.2f} "
          f"(sem imposto; fator {TAX_FACTOR})", file=sys.stderr)
    print(f"  out       : {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
