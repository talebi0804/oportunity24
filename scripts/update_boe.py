"""Download only official BOE summary metadata; never claim an application is open."""
import datetime as dt
import json
import html
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo
import unicodedata

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "data" / "boe.json"
BASE = "https://www.boe.es/datosabiertos/api/boe/sumario/"
HOME = ROOT / "index.html"
START = "<!-- BOE:START -->"
END = "<!-- BOE:END -->"
LABELS = {"empleo": "Empleo público", "ayudas": "Ayudas y subvenciones", "becas": "Becas"}
LICENSE = "https://www.boe.es/informacion/aviso_legal/"
LIMIT = 7_000_000

def normal(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))

def category(section, title):
    t = normal(title)
    if re.search(r"\b(?:sin efecto|se anulan?|se revocan?|se suspenden?|anulacion de la convocatoria)\b", t):
        return None
    # Only new notices (not outcomes, corrections or internal personnel moves).
    if re.search(r"\b(modificacion|correccion|rectificacion|adjudicacion|se modifica|se corrige|se rectifica|se adjudica|se resuelve|promocion interna|libre designacion|lista de|nombramiento)\b", t):
        return None
    if section == "2B" and (re.search(r"convocatoria para proveer (?:una|varias|\d+) plazas?\b", t) or
                            re.search(r"se convoca[n]? (?:un )?proceso[s]? selectivo[s]?.*\b(?:acceso libre|turno libre)\b", t)):
        return "empleo"
    if section in ("3","5B") and re.search(r"\b(?:se convoca[n]?|convocatoria de|convocatoria para)\b",t):
        if "beca" in t:
            return "becas"
        if re.search(r"\b(ayudas?|subvenciones?)\b",t):
            return "ayudas"
    return None

def parse(xml, expected_day):
    root = ET.fromstring(xml)
    code = root.findtext("./status/code")
    if code == "404": return []
    if code != "200": raise ValueError(f"Unexpected API status: {code}")
    summary = root.find("./data/sumario")
    if summary is None or summary.findtext("metadatos/fecha_publicacion") != expected_day.strftime("%Y%m%d"):
        raise ValueError("Missing or mismatched summary date")
    rows = []
    for section in summary.findall(".//seccion"):
        for item in section.findall(".//item"):
            title = item.findtext("titulo","").strip()
            ident = item.findtext("identificador","")
            url = item.findtext("url_html","")
            cat = category(section.get("codigo"),title)
            # Gines, resolution of 10 December, withdrawn in BOE-A-2026-26847.
            if ident == "BOE-A-2026-26448":
                continue
            if not cat or not title or len(title)>1500 or not re.fullmatch(r"BOE-[AB]-\d{4}-\d+",ident):
                continue
            if url != f"https://www.boe.es/diario_boe/txt.php?id={ident}":
                continue
            rows.append({"id":ident,"title":title,"url":url,"category":cat,"published":expected_day.isoformat()})
    return rows

def fetch(day):
    """Retry a temporary network timeout once without skipping a day."""
    try:
        return _fetch_once(day)
    except urllib.error.URLError as error:
        if not isinstance(error.reason, TimeoutError):
            raise
    except TimeoutError:
        pass
    print(f"BOE timeout for {day}; retrying once after 3 seconds", file=sys.stderr)
    time.sleep(3)
    return _fetch_once(day)

def _fetch_once(day):
    request = urllib.request.Request(BASE+day.strftime("%Y%m%d"), headers={"Accept":"application/xml","User-Agent":"OPORTUNITY24/1.0 (public metadata directory)"})
    try:
        with urllib.request.urlopen(request,timeout=25) as response:
            payload=response.read(LIMIT+1)
            if len(payload)>LIMIT: raise ValueError("Response exceeds limit")
            return parse(payload,day)
    except urllib.error.HTTPError as error:
        if error.code==404: return []
        raise

def render_home(data):
    """Replace only the marked, generated HTML block, escaping all source fields."""
    esc = html.escape
    checked = data["checked_at"]
    cards = [f'<div class="boe-grid" id="boe-results" data-checked="{esc(checked)}">']
    for row in data["entries"]:
        cat = row["category"]
        source_date=dt.date.fromisoformat(row["published"]).strftime("%d/%m/%Y")
        cards.append(
            f'<article class="boe-card" data-category="{esc(cat)}">'
            f'<span class="boe-cat">{esc(LABELS[cat])} · España</span>'
            f'<h3>{esc(row["title"])}</h3>'
            f'<small>Publicado el {source_date} · {esc(row["id"])}</small>'
            f'<a href="{esc(row["url"],quote=True)}" rel="noreferrer">Consultar anuncio oficial →</a>'
            '</article>'
        )
    cards.append('</div>')
    source = HOME.read_text(encoding="utf-8")
    if source.count(START)!=1 or source.count(END)!=1:
        raise ValueError("Missing or duplicated homepage block")
    before, tail = source.split(START)
    _, after = tail.split(END)
    new = before + START + "".join(cards) + END + after
    if new != source:
        tmp=HOME.with_suffix(".tmp")
        tmp.write_text(new,encoding="utf-8")
        tmp.replace(HOME)

def refresh():
    today=dt.datetime.now(ZoneInfo("Europe/Madrid")).date()
    entries={}
    for delta in range(7):
        day=today-dt.timedelta(days=delta)
        for item in fetch(day):
            entries[item["id"]]=item
        time.sleep(.5)
    rows=sorted(entries.values(),key=lambda e:(e["published"],e["id"]),reverse=True)
    if not rows:
        raise RuntimeError("No selected notices in the last week; leaving previous snapshot unchanged")
    new={"source":"Agencia Estatal Boletín Oficial del Estado","license":LICENSE,"checked_at":today.isoformat(),"partial":False,"entries":rows}
    text=json.dumps(new,ensure_ascii=False,indent=2)+"\n"
    if not TARGET.exists() or TARGET.read_text(encoding="utf-8")!=text:
        tmp=TARGET.with_suffix(".tmp")
        tmp.write_text(text,encoding="utf-8")
        tmp.replace(TARGET)
    render_home(new)
    print(f"{len(rows)} selected official notices; data checked {today}")

if __name__=="__main__":
    refresh()
