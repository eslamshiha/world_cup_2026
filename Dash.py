from datetime import datetime
from html import escape
from itertools import groupby
import json
import os
from pathlib import Path
import re
import tempfile

import pandas as pd
import plotly.express as px
import streamlit as st

from api import get_dashboard_data


st.set_page_config(
    page_title="World Cup 2026 Live Analytics",
    page_icon="WC",
    layout="wide",
)

CARDS_REFRESH_MINUTES = 15
PLOT_TEMPLATE   = "plotly_dark"
COLORWAY = ["#0B7A53","#D9A441","#0B3D91","#D72638","#2A9D8F","#6D597A"]
CACHE_DIR = Path(__file__).resolve().parent
BUNDLED_CARDS_CACHE_FILE = CACHE_DIR / "cards_cache.json"
CARDS_CACHE_FILE = Path(
    os.getenv(
        "CARDS_CACHE_FILE",
        str((Path(os.getenv("SPACE_STORAGE_DIR", tempfile.gettempdir())) / "cards_cache.json")
            if os.getenv("SPACE_ID")
            else BUNDLED_CARDS_CACHE_FILE),
    )
)
FIFA_FIXTURES_URL = "https://www.fifa.com/ar/tournaments/mens/worldcup/canadamexicousa2026/scores-fixtures?country=EG&wtw-filter=ALL"
FIFA_CARDS_FALLBACK = {
    "yellow_cards": 75,
    "red_cards": 7,
    "matches_counted": 32,
    "updated_at": "2026-06-20 14:54",
    "last_checked": "2026-06-20 14:54",
    "last_added": 0,
    "last_needed": 0,
    "last_checked_pages": 0,
}
HERO_IMAGE  = "https://images.unsplash.com/photo-1574629810360-7efbbe195018?auto=format&fit=crop&w=1800&q=85"
BALL_IMAGE  = "https://images.unsplash.com/photo-1431324155629-1a6deb1dec8d?auto=format&fit=crop&w=900&q=85"
FANS_IMAGE  = "https://images.unsplash.com/photo-1517927033932-b3d18e61fb3a?auto=format&fit=crop&w=900&q=85"
PITCH_IMAGE = "https://images.unsplash.com/photo-1522778119026-d647f0596c20?auto=format&fit=crop&w=900&q=85"

# Round display order
ROUND_ORDER = [
    "Group Stage – Matchday 1",
    "Group Stage – Matchday 2",
    "Group Stage – Matchday 3",
    "Round of 32",
    "Round of 16",
    "Quarter-finals",
    "Semi-finals",
    "Third Place Play-off",
    "Final",
]
EXPECTED_ROUND_COUNTS = {
    "Group Stage – Matchday 1": 24,
    "Group Stage – Matchday 2": 24,
    "Group Stage – Matchday 3": 24,
    "Round of 32": 16,
    "Round of 16": 8,
    "Quarter-finals": 4,
    "Semi-finals": 2,
    "Third Place Play-off": 1,
    "Final": 1,
}
GROUP_ROUND_SEQUENCE = [
    "Group Stage – Matchday 1",
    "Group Stage – Matchday 2",
    "Group Stage – Matchday 3",
]


def apply_theme():
    st.markdown(
        """
<style>
:root {
    --night:#03111F; --blue:#0B3D91; --pitch:#0B7A53;
    --mint:#2A9D8F; --gold:#D9A441; --red:#D72638;
    --ink:#14213D; --muted:#637083;
}
.stApp {
    background:
        radial-gradient(circle at 12% 6%,rgba(42,157,143,.18),transparent 28%),
        radial-gradient(circle at 88% 2%,rgba(217,164,65,.16),transparent 24%),
        linear-gradient(180deg,#F8FBFC 0%,#EEF4F7 44%,#E7EEF3 100%);
    color:var(--ink);
}
.block-container{padding-top:1.2rem;padding-bottom:2.5rem}
h2,h3{background:linear-gradient(90deg,var(--night),var(--blue),var(--pitch));-webkit-background-clip:text;background-clip:text;color:transparent;font-weight:850}
[data-testid="stCaptionContainer"]{background:linear-gradient(90deg,rgba(11,61,145,.78),rgba(11,122,83,.72));-webkit-background-clip:text;background-clip:text;color:transparent;font-weight:750}
[data-testid="stExpander"]{background:linear-gradient(135deg,rgba(255,255,255,.86),rgba(42,157,143,.12));border:1px solid rgba(11,122,83,.18);border-radius:8px}

/* HERO */
.wc-hero{min-height:285px;border-radius:8px;background:linear-gradient(90deg,rgba(3,17,31,.97) 0%,rgba(6,25,39,.88) 46%,rgba(11,122,83,.48) 100%),url("HERO");background-size:cover;background-position:center;padding:2rem;display:flex;flex-direction:column;justify-content:flex-end;border:1px solid rgba(255,255,255,.12);box-shadow:0 18px 42px rgba(6,25,39,.22);margin-bottom:1rem}
.wc-kicker{color:var(--gold);font-size:.78rem;font-weight:900;text-transform:uppercase;margin-bottom:.45rem}
.wc-title{color:#FFF!important;font-size:clamp(2rem,4vw,4.2rem);line-height:1.02;font-weight:950;max-width:820px;margin:0}
.wc-subtitle{color:#F2F7FA;font-size:1.02rem;max-width:760px;margin-top:.8rem}

/* IMAGE STRIP */
.image-strip{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.8rem;margin:.7rem 0 1.2rem}
.image-tile{min-height:112px;border-radius:8px;background-size:cover;background-position:center;position:relative;overflow:hidden;box-shadow:0 10px 26px rgba(20,33,61,.12)}
.image-tile::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,transparent 0%,rgba(6,25,39,.82) 100%)}
.image-tile span{position:absolute;z-index:1;left:.9rem;bottom:.75rem;color:#FFF;font-weight:850;font-size:.92rem}

/* METRIC CARDS */
.metric-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.9rem;margin:1.1rem 0 .55rem}
.metric-grid-disc{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.9rem;margin:.55rem 0 .55rem}
.metric-card{min-height:126px;border-radius:8px;padding:1rem;color:#FFF;position:relative;overflow:hidden;border:1px solid rgba(255,255,255,.16);box-shadow:0 18px 34px rgba(20,33,61,.16)}
.metric-card::before{content:"";position:absolute;width:118px;height:118px;right:-38px;top:-34px;border-radius:999px;background:rgba(255,255,255,.15)}
.metric-card::after{content:"";position:absolute;inset:0;background-image:var(--metric-bg);background-size:cover;background-position:center;opacity:.18;mix-blend-mode:screen}
.metric-played {background:linear-gradient(135deg,#0B7A53 0%,#063D2B 100%)}
.metric-goals  {background:linear-gradient(135deg,#D9A441 0%,#9C5B00 100%)}
.metric-attack {background:linear-gradient(135deg,#D72638 0%,#5B1020 100%)}
.metric-defense{background:linear-gradient(135deg,#2A9D8F 0%,#14213D 100%)}
.metric-pen    {background:linear-gradient(135deg,#6D597A 0%,#2D1B3D 100%)}
.metric-yellow {background:linear-gradient(135deg,#C8860A 0%,#7A5200 100%)}
.metric-red    {background:linear-gradient(135deg,#D72638 0%,#5B1020 100%)}
.metric-og     {background:linear-gradient(135deg,#2A9D8F 0%,#06393C 100%)}
.metric-head{position:relative;z-index:1;display:flex;align-items:center;justify-content:space-between;gap:.7rem}
.metric-icon{width:42px;height:42px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;color:#FFF;background:linear-gradient(135deg,rgba(255,255,255,.28),rgba(255,255,255,.06));border:1px solid rgba(255,255,255,.32);box-shadow:inset 0 1px 0 rgba(255,255,255,.3),0 10px 22px rgba(0,0,0,.18)}
.metric-icon svg{width:22px;height:22px;stroke:currentColor;stroke-width:2.4;fill:none}
.metric-label{position:relative;z-index:1;color:rgba(255,255,255,.78);font-size:.82rem;font-weight:800}
.metric-value{position:relative;z-index:1;margin-top:.3rem;color:#FFF;font-size:clamp(1.55rem,2.7vw,2.55rem);line-height:1.05;font-weight:950;overflow-wrap:anywhere}
.metric-sub{position:relative;z-index:1;color:rgba(255,255,255,.62);font-size:.75rem;font-weight:700;margin-top:.15rem}

/* STRIPS */
.top-scorer-strip{background:linear-gradient(90deg,rgba(217,164,65,.22),rgba(11,122,83,.18),rgba(11,61,145,.14));border:1px solid rgba(217,164,65,.28);border-radius:8px;padding:.7rem .9rem;color:var(--ink);font-weight:800;margin-bottom:.7rem;box-shadow:0 12px 24px rgba(20,33,61,.08)}
.source-strip{min-height:50px;display:flex;align-items:center;background:linear-gradient(90deg,rgba(3,17,31,.95),rgba(11,122,83,.86));border:1px solid rgba(255,255,255,.14);border-radius:8px;padding:.8rem 1rem;color:#EAF2F6;font-weight:750;box-shadow:0 12px 26px rgba(20,33,61,.13)}
.source-strip b{color:var(--gold)}
.empty-state{background:linear-gradient(135deg,rgba(255,255,255,.94),rgba(217,164,65,.18));border:1px solid rgba(217,164,65,.32);border-left:5px solid var(--gold);border-radius:8px;padding:1rem 1.1rem;color:var(--ink);box-shadow:0 8px 24px rgba(20,33,61,.06)}

/* TABLES */
.stat-table{width:100%;min-width:560px;border-collapse:separate;border-spacing:0;overflow:hidden;border-radius:8px;background:linear-gradient(180deg,rgba(6,25,39,.98),rgba(10,42,58,.98));box-shadow:0 14px 28px rgba(20,33,61,.14);margin:.45rem 0 1.1rem}
.table-wrap{width:100%;max-width:100%;overflow-x:auto;overflow-y:hidden;border-radius:8px;border:1px solid rgba(255,255,255,.10);box-shadow:0 14px 28px rgba(20,33,61,.14);margin:.7rem 0 1rem}
.table-wrap .stat-table{margin:0;box-shadow:none;border-radius:0}
.stat-table th{background:linear-gradient(90deg,rgba(11,122,83,.92),rgba(11,61,145,.92));color:#FFF;padding:.78rem .8rem;text-align:left;font-size:.82rem}
.stat-table td{color:#EAF2F6;padding:.74rem .8rem;border-bottom:1px solid rgba(255,255,255,.08);font-size:.9rem}
.stat-table tr:last-child td{border-bottom:0}
.stat-table tr:nth-child(even) td{background:rgba(255,255,255,.035)}

/* CHART */
.chart-panel{background:linear-gradient(135deg,rgba(3,17,31,.97),rgba(9,54,56,.94)),radial-gradient(circle at 92% 0%,rgba(217,164,65,.22),transparent 38%);border:1px solid rgba(255,255,255,.12);border-radius:8px;padding:.95rem;margin:1rem 0 1.15rem;box-shadow:0 16px 32px rgba(20,33,61,.16)}
[data-testid="stPlotlyChart"]{background:linear-gradient(135deg,rgba(3,17,31,.96),rgba(9,54,56,.92)),radial-gradient(circle at 100% 0%,rgba(217,164,65,.20),transparent 36%);border:1px solid rgba(255,255,255,.12);border-radius:8px;padding:.85rem;margin:1rem 0 1.2rem;box-shadow:0 16px 32px rgba(20,33,61,.16);overflow:hidden}

/* SECTION CARD */
.section-card{min-width:0;background:linear-gradient(180deg,rgba(255,255,255,.78),rgba(232,243,246,.74)),radial-gradient(circle at 100% 0%,rgba(42,157,143,.18),transparent 35%);border:1px solid rgba(11,122,83,.16);border-radius:8px;padding:1rem;box-shadow:0 16px 34px rgba(20,33,61,.10)}
.section-card h3{margin-top:0}

/* STANDINGS BLOCK */
.standings-wrap{min-width:0;overflow:hidden;background:linear-gradient(180deg,rgba(3,17,31,.97),rgba(10,42,58,.97));border:1px solid rgba(255,255,255,.12);border-radius:8px;padding:1rem;box-shadow:0 16px 32px rgba(20,33,61,.16);margin-bottom:1rem}
.standings-group-header{background:linear-gradient(90deg,rgba(11,61,145,.90),rgba(11,122,83,.82));color:#FFF;font-weight:900;font-size:.88rem;padding:.5rem .9rem;border-radius:6px;margin:.9rem 0 .4rem;letter-spacing:.02em}
.standings-table{width:100%;border-collapse:separate;border-spacing:0;table-layout:fixed}
.standings-table th{color:rgba(255,255,255,.6);font-size:.7rem;font-weight:800;padding:.4rem .28rem;text-transform:uppercase;letter-spacing:0;border-bottom:1px solid rgba(255,255,255,.12);text-align:center}
.standings-table td{color:#EAF2F6;font-size:.84rem;padding:.5rem .28rem;border-bottom:1px solid rgba(255,255,255,.07);text-align:center}
.standings-table th:nth-child(1),.standings-table td:nth-child(1){width:38px}
.standings-table th:nth-child(2),.standings-table td:nth-child(2){width:auto;text-align:left;overflow:hidden;text-overflow:ellipsis}
.standings-table th:nth-child(n+3),.standings-table td:nth-child(n+3){width:34px}
.standings-table th:last-child,.standings-table td:last-child{width:40px;font-weight:900;color:#FFF}
.standings-table tr:last-child td{border-bottom:0}
.standings-table .pos-1,.standings-table .pos-2{background:rgba(11,122,83,.18)}
.standings-table .pos-1 td:first-child::before{content:"🥇 "}
.standings-table .pos-2 td:first-child::before{content:"🥈 "}

/* MATCH RESULTS */
.round-header{background:linear-gradient(90deg,rgba(11,61,145,.90),rgba(11,122,83,.82));color:#FFF;font-weight:900;font-size:.92rem;padding:.55rem 1rem;border-radius:6px;margin:1.2rem 0 .6rem;letter-spacing:.02em}
.matches-scroll{max-height:640px;overflow-y:auto;padding-right:4px;scrollbar-width:thin;scrollbar-color:rgba(11,122,83,.5) rgba(255,255,255,.08)}
.matches-scroll::-webkit-scrollbar{width:6px}
.matches-scroll::-webkit-scrollbar-track{background:rgba(255,255,255,.06);border-radius:3px}
.matches-scroll::-webkit-scrollbar-thumb{background:rgba(11,122,83,.55);border-radius:3px}
.match-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;margin-top:.6rem}
.match-card{position:relative;overflow:hidden;min-height:220px;border-radius:8px;padding:1.1rem;color:#FFF;background:linear-gradient(135deg,rgba(3,17,31,.95),rgba(11,61,145,.82)),url("PITCH");background-size:cover;background-position:center;border:1px solid rgba(255,255,255,.14);box-shadow:0 18px 34px rgba(20,33,61,.16)}
.match-grid .match-card:nth-child(even){background:linear-gradient(135deg,rgba(6,25,39,.94),rgba(11,122,83,.82)),url("BALL");background-size:cover;background-position:center}
.match-card::after{content:"";position:absolute;inset:0;background:radial-gradient(circle at 90% 8%,rgba(217,164,65,.22),transparent 35%);pointer-events:none}
.match-top{position:relative;z-index:1;display:grid;grid-template-columns:1fr auto 1fr;align-items:start;gap:.8rem}
.match-team{color:#FFF;font-weight:900;font-size:1.05rem;line-height:1.25}
.match-team.right{text-align:right}
.match-score{color:#FFF;font-weight:950;font-size:clamp(2rem,3vw,3rem);line-height:1;text-shadow:0 8px 20px rgba(0,0,0,.28)}
.match-meta{position:relative;z-index:1;margin-top:1.1rem;color:rgba(255,255,255,.78);font-weight:700;font-size:.88rem}
.status-pill{display:inline-flex;align-items:center;border-radius:999px;padding:.2rem .55rem;background:linear-gradient(135deg,rgba(42,157,143,.95),rgba(217,164,65,.85));color:#03111F;font-size:.8rem;font-weight:800;box-shadow:0 8px 18px rgba(0,0,0,.14)}
.prob-label{position:relative;z-index:1;margin-top:1rem;color:#FFF;font-size:.92rem;font-weight:800}
.prob-track{position:relative;z-index:1;height:10px;border-radius:999px;background:rgba(255,255,255,.16);overflow:hidden;margin:.55rem 0 .75rem}
.prob-fill{height:100%;border-radius:inherit;background:linear-gradient(90deg,var(--gold),var(--mint),#66E3FF);box-shadow:0 0 18px rgba(102,227,255,.35)}
.prob-foot{position:relative;z-index:1;color:rgba(255,255,255,.76);font-size:.86rem;font-weight:700}
.match-pending{margin-top:1.2rem;color:rgba(255,255,255,.82);font-size:.92rem}

div.stButton>button{border-radius:8px;border:1px solid var(--pitch);background:linear-gradient(135deg,var(--pitch),var(--blue));color:#FFF;font-weight:800;box-shadow:0 12px 24px rgba(11,61,145,.18)}
div.stButton>button:hover{border-color:var(--gold);background:linear-gradient(135deg,var(--blue),var(--red));color:#FFF}
[data-testid="stVerticalBlockBorderWrapper"]{background:linear-gradient(180deg,rgba(255,255,255,.94),rgba(246,250,251,.94));border-color:rgba(20,33,61,.12);border-radius:8px;box-shadow:0 10px 24px rgba(20,33,61,.07)}

@media(max-width:760px){
.wc-hero{min-height:250px;padding:1.25rem}
.image-strip,.metric-grid,.metric-grid-disc,.match-grid{grid-template-columns:1fr}
}
</style>""".replace("HERO", HERO_IMAGE).replace("PITCH", PITCH_IMAGE).replace("BALL", BALL_IMAGE),
        unsafe_allow_html=True,
    )


# ── HERO ──────────────────────────────────────────────────────

def render_hero():
    st.markdown(
        f"""<section class="wc-hero">
            <div class="wc-kicker">FIFA World Cup 2026 Analytics</div>
            <h1 class="wc-title">World Cup Live Intelligence</h1>
            <div class="wc-subtitle">Match results · standings · top scorers · attack · defense · discipline</div>
        </section>
        <div class="image-strip">
            <div class="image-tile" style="background-image:url('{BALL_IMAGE}')"><span>Match Results</span></div>
            <div class="image-tile" style="background-image:url('{FANS_IMAGE}')"><span>Tournament Momentum</span></div>
            <div class="image-tile" style="background-image:url('{PITCH_IMAGE}')"><span>Team Performance</span></div>
        </div>""",
        unsafe_allow_html=True,
    )


# ── HELPERS ───────────────────────────────────────────────────

def status_badge(status):
    return {"IN_PLAY":"Live","LIVE":"Live","PAUSED":"Half-time",
            "TIMED":"Scheduled","SCHEDULED":"Scheduled",
            "FINISHED":"Finished","AWARDED":"Awarded"}.get(status, status.replace("_"," ").title())

def format_match_time(utc_date):
    if not utc_date:
        return "Kickoff TBD"
    try:
        p = datetime.fromisoformat(utc_date.replace("Z","+00:00"))
        return p.strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        return utc_date

def render_empty_state(data):
    diag = "".join(f"<li>{d}</li>" for d in data.get("diagnostics",[]))
    diag_html = f"<br><b>Diagnostics</b><ul>{diag}</ul>" if diag else ""
    st.markdown(
        f"""<div class="empty-state"><b>World Cup data could not be scraped yet.</b><br>
        {data["message"]}<br><br>Check your internet connection and try Refresh Now.{diag_html}</div>""",
        unsafe_allow_html=True,
    )

def render_html_table(df, columns=None, limit=None):
    v = df.copy()
    if columns: v = v[columns]
    if limit:   v = v.head(limit)
    html = v.to_html(index=False, classes="stat-table", border=0, escape=True)
    st.markdown(f"<div class='table-wrap'>{html}</div>", unsafe_allow_html=True)

def polish_chart(fig):
    fig.update_layout(
        paper_bgcolor="rgba(3,17,31,0)", plot_bgcolor="rgba(3,17,31,0)",
        font=dict(color="#EAF2F6",size=13), title_font=dict(color="#B5BAC4",size=18),
        xaxis=dict(gridcolor="rgba(255,255,255,.10)",zerolinecolor="rgba(255,255,255,.10)"),
        yaxis=dict(gridcolor="rgba(255,255,255,.10)",zerolinecolor="rgba(255,255,255,.10)"),
        legend=dict(font=dict(color="#EAF2F6")),
        margin=dict(l=18,r=18,t=56,b=28),
    )
    return fig

def render_chart_panel(fig):
    st.markdown("<div class='chart-panel'>", unsafe_allow_html=True)
    st.plotly_chart(polish_chart(fig), width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

def read_cards_cache_data():
    paths = []
    for path in (CARDS_CACHE_FILE, BUNDLED_CARDS_CACHE_FILE):
        if path not in paths:
            paths.append(path)

    for path in paths:
        if not path.exists():
            continue
        try:
            with path.open("r", encoding="utf-8-sig") as f:
                data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("matches", {})
                return data, path
        except (OSError, json.JSONDecodeError):
            continue

    return None, None

def load_cards_cache():
    data, source_path = read_cards_cache_data()
    if data is None or source_path is None:
        return None

    updated_at = datetime.fromtimestamp(source_path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    return {
        "yellow_cards": int(data.get("total_yellow", 0) or 0),
        "red_cards": int(data.get("total_red", 0) or 0),
        "matches_counted": len(data.get("matches", {})),
        "updated_at": updated_at,
        "last_checked": data.get("last_checked"),
        "last_added": int(data.get("last_added", 0) or 0),
        "last_needed": data.get("last_needed"),
        "last_checked_pages": data.get("last_checked_pages"),
    }

def save_cards_cache(data, added=0, needed=None, checked_pages=0):
    data.setdefault("matches", {})
    data["total_yellow"] = sum(match.get("yellow", 0) for match in data["matches"].values())
    data["total_red"] = sum(match.get("red", 0) for match in data["matches"].values())
    data["last_checked"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    data["last_added"] = added
    data["last_needed"] = needed
    data["last_checked_pages"] = checked_pages
    CARDS_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_file = CARDS_CACHE_FILE.with_name(f"{CARDS_CACHE_FILE.name}.tmp")
    with temp_file.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    os.replace(temp_file, CARDS_CACHE_FILE)

def get_hf_repo_id():
    repo_id = os.getenv("HF_REPO_ID")
    if repo_id:
        return repo_id

    space_id = os.getenv("SPACE_ID")
    if space_id:
        return space_id

    return None

def commit_cards_cache_to_hf():
    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    repo_id = get_hf_repo_id()
    if not token or not repo_id:
        return False, "HF_TOKEN and repo id are not configured."

    try:
        from huggingface_hub import HfApi
        api = HfApi(token=token)
        api.upload_file(
            path_or_fileobj=str(CARDS_CACHE_FILE),
            path_in_repo="cards_cache.json",
            repo_id=repo_id,
            repo_type="space",
            commit_message="Update FIFA cards cache",
        )
        return True, f"Committed cards_cache.json to {repo_id}."
    except Exception as exc:
        return False, str(exc)

def extract_fifa_cards(text):
    def get(title):
        match = re.search(title + r"\s*(\d+)\s*(\d+)", text)
        if match:
            return int(match.group(1)) + int(match.group(2))
        return 0

    return (
        get("بطاقات صفراء"),
        get("بطاقات حمراء"),
    )

def scrape_finished_fifa_match_cards(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)
    text = page.locator("body").inner_text()

    if "انتهت" not in text and "FT" not in text:
        return None

    return extract_fifa_cards(text)

def scrape_fifa_match_urls_with_requests():
    import requests
    from bs4 import BeautifulSoup

    response = requests.get(
        FIFA_FIXTURES_URL,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    urls = []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "/match-centre/match/" not in href:
            continue
        if href.startswith("/"):
            href = f"https://www.fifa.com{href}"
        if href not in urls:
            urls.append(href)
    return urls

def scrape_finished_fifa_match_cards_with_requests(url):
    import requests
    from bs4 import BeautifulSoup

    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30,
    )
    response.raise_for_status()
    text = BeautifulSoup(response.text, "html.parser").get_text(" ", strip=True)

    if "انتهت" not in text and "FT" not in text:
        return None

    return extract_fifa_cards(text)

def refresh_fifa_cards_cache(played_count=None):
    cache = {
        "matches": {},
        "total_yellow": 0,
        "total_red": 0,
    }
    cached_data, _ = read_cards_cache_data()
    if cached_data:
        cache = cached_data
        cache.setdefault("matches", {})

    cached_count = len(cache.get("matches", {}))
    target_new = None
    if played_count is not None:
        target_new = max(0, int(played_count) - cached_count)
        if target_new == 0:
            save_cards_cache(cache, added=0, needed=0, checked_pages=0)
            return cache, 0, 0, 0

    use_playwright = can_sync_fifa_cards()
    page = None
    browser = None
    playwright_context = None
    try:
        if use_playwright:
            from playwright.sync_api import sync_playwright

            playwright_context = sync_playwright().start()
            browser = playwright_context.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(FIFA_FIXTURES_URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(5000)

            match_urls = page.locator("a").evaluate_all(
                """
                els => [...new Set(
                    els.map(e => e.href)
                    .filter(x => x.includes('/match-centre/match/'))
                )]
                """
            )
        else:
            match_urls = scrape_fifa_match_urls_with_requests()

        if not match_urls:
            raise RuntimeError("FIFA match links were not found in the fixtures page.")

        if target_new is None:
            urls_to_check = match_urls
        else:
            urls_to_check = match_urls[cached_count:int(played_count)]
            if len(urls_to_check) < target_new:
                known_ids = set(cache["matches"])
                extra_urls = [
                    url for url in match_urls
                    if url.rstrip("/").split("/")[-1] not in known_ids
                    and url not in urls_to_check
                ]
                urls_to_check.extend(extra_urls[:target_new - len(urls_to_check)])

        added = 0
        checked_pages = 0
        for match_url in urls_to_check:
            match_id = match_url.rstrip("/").split("/")[-1]
            if match_id in cache["matches"]:
                continue

            checked_pages += 1
            if use_playwright:
                result = scrape_finished_fifa_match_cards(page, match_url)
            else:
                result = scrape_finished_fifa_match_cards_with_requests(match_url)
            if result is None:
                continue

            yellow, red = result
            cache["matches"][match_id] = {
                "yellow": yellow,
                "red": red,
            }
            added += 1
            if target_new is not None and added >= target_new:
                break
    finally:
        if browser is not None:
            browser.close()
        if playwright_context is not None:
            playwright_context.stop()

    save_cards_cache(cache, added=added, needed=target_new, checked_pages=checked_pages)
    return cache, added, checked_pages, target_new

def merge_cards_cache(discipline):
    merged = discipline.copy()
    cards_cache = load_cards_cache()
    if cards_cache is None:
        cards_cache = FIFA_CARDS_FALLBACK

    merged["yellow_cards"] = cards_cache["yellow_cards"]
    merged["red_cards"] = cards_cache["red_cards"]
    merged["cards_matches_counted"] = cards_cache["matches_counted"]
    merged["cards_updated_at"] = cards_cache["updated_at"]
    merged["cards_last_checked"] = cards_cache["last_checked"]
    merged["cards_last_added"] = cards_cache["last_added"]
    merged["cards_last_needed"] = cards_cache["last_needed"]
    merged["cards_last_checked_pages"] = cards_cache["last_checked_pages"]
    return merged

def refresh_cards_cache_from_dash(played_count=None):
    try:
        cache, added, checked_pages, target_new = refresh_fifa_cards_cache(played_count=played_count)

        committed, commit_message = commit_cards_cache_to_hf()
        return {
            "error": None,
            "added": added,
            "needed": target_new,
            "checked_pages": checked_pages,
            "matches_counted": len(cache.get("matches", {})),
            "committed": committed,
            "commit_message": commit_message,
        }
    except Exception as exc:
        return {
            "error": str(exc),
            "added": 0,
            "needed": None,
            "checked_pages": 0,
            "matches_counted": None,
            "committed": False,
            "commit_message": "",
        }

def can_sync_fifa_cards():
    try:
        import playwright  # noqa: F401
        return True
    except ImportError:
        return False

def ensure_cards_cache_matches_played_count(played_count):
    cards_cache = load_cards_cache()
    cached_count = cards_cache["matches_counted"] if cards_cache else 0
    if cached_count >= played_count:
        return None

    result = refresh_cards_cache_from_dash(played_count=played_count)
    if result["error"]:
        st.session_state["cards_refresh_error"] = result["error"]
    else:
        st.session_state.pop("cards_refresh_error", None)
        st.session_state["cards_refresh_result"] = result
    return result

def maybe_auto_refresh_cards_cache(played_count):
    now = datetime.now()
    last_auto = st.session_state.get("cards_last_auto_refresh")
    if last_auto and (now - last_auto).total_seconds() < CARDS_REFRESH_MINUTES * 60:
        return

    st.session_state["cards_last_auto_refresh"] = now
    result = refresh_cards_cache_from_dash(played_count=played_count)
    if result["error"]:
        st.session_state["cards_refresh_error"] = result["error"]
    else:
        st.session_state.pop("cards_refresh_error", None)
        st.session_state["cards_refresh_result"] = result


# ── METRIC ROW ────────────────────────────────────────────────

ICON_PLAYED  = """<svg viewBox="0 0 24 24"><path d="m5 12 4 4L19 6"></path></svg>"""
ICON_GOALS   = """<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"></circle><path d="m12 3 3 6-3 3-3-3 3-6Z"></path></svg>"""
ICON_ATTACK  = """<svg viewBox="0 0 24 24"><path d="M13 2 4 14h7l-1 8 10-13h-7l0-7Z"></path></svg>"""
ICON_DEFENSE = """<svg viewBox="0 0 24 24"><path d="M12 3 5 6v5c0 4.5 2.8 8.5 7 10 4.2-1.5 7-5.5 7-10V6l-7-3Z"></path></svg>"""
ICON_PEN     = """<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"></circle><line x1="12" y1="8" x2="12" y2="16"></line><line x1="8" y1="12" x2="16" y2="12"></line></svg>"""
ICON_YELLOW  = """<svg viewBox="0 0 24 24"><rect x="7" y="3" width="10" height="14" rx="2" fill="#D9A441" stroke="none"></rect></svg>"""
ICON_RED     = """<svg viewBox="0 0 24 24"><rect x="7" y="3" width="10" height="14" rx="2" fill="#D72638" stroke="none"></rect></svg>"""
ICON_OG      = """<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"></circle><path d="M9 12l2 2 4-4"></path></svg>"""

def _metric_card(cls, label, value, icon, img, sub=""):
    sub_html = f"<div class='metric-sub'>{escape(sub)}</div>" if sub else ""
    return (
        f"<div class='metric-card {cls}' style=\"--metric-bg:url('{img}')\">"
        f"<div class='metric-head'><div class='metric-label'>{escape(label)}</div>"
        f"<div class='metric-icon'>{icon}</div></div>"
        f"<div class='metric-value'>{value}</div>{sub_html}</div>"
    )

def render_discipline_table(discipline):
    counted = discipline.get("cards_matches_counted", 0)
    yellow = discipline.get("yellow_cards", 0)
    red = discipline.get("red_cards", 0)
    avg_yellow = round(yellow / counted, 2) if counted else 0
    df = pd.DataFrame([{
        "matches_counted": counted,
        "yellow_cards": yellow,
        "red_cards": red,
        "avg_yellow_per_match": avg_yellow,
    }])
    render_html_table(df)

def default_dashboard_data():
    return {
        "source": "local_cache",
        "message": "Loaded from bundled cache. Click Refresh Now to scrape live Wikipedia data.",
        "diagnostics": [],
        "matches": [],
        "played_matches": [],
        "upcoming_matches": [],
        "standings": [],
        "top_scorers": [],
        "team_stats": [],
        "discipline": {
            "yellow_cards": 0,
            "red_cards": 0,
            "penalties_total": 0,
            "penalties_scored": 0,
            "penalties_missed": 0,
            "own_goals": 0,
        },
    }


def render_metric_row(matches, standings, scorers, team_stats, discipline):
    total_goals = sum(m["home_score"]+m["away_score"] for m in matches)
    completed   = sum(m["status"] in {"FINISHED","AWARDED"} for m in matches)
    ba_team  = team_stats[0]["team"]     if team_stats else "—"
    ba_goals = team_stats[0]["goals_for"] if team_stats else "—"
    bd_data  = sorted(team_stats, key=lambda x:(x["goals_against"],-x["played"],x["team"]))[0] if team_stats else None
    bd_team  = bd_data["team"]          if bd_data else "—"
    bd_ga    = bd_data["goals_against"] if bd_data else "—"
    top_s    = scorers[0]["player"]     if scorers else "—"

    cards = [
        _metric_card("metric-played",  "Played Matches",   completed, ICON_PLAYED,  HERO_IMAGE),
        _metric_card("metric-goals",   "Tournament Goals",  total_goals, ICON_GOALS, BALL_IMAGE),
        _metric_card("metric-attack",  "Best Attack",
            f"{escape(ba_team)}<br><span style='font-size:.75rem;opacity:.8'>{ba_goals} goals</span>",
            ICON_ATTACK, FANS_IMAGE),
        _metric_card("metric-defense", "Best Defense",
            f"{escape(bd_team)}<br><span style='font-size:.75rem;opacity:.8'>{bd_ga} conceded</span>",
            ICON_DEFENSE, PITCH_IMAGE),
    ]
    st.markdown(f"<div class='metric-grid'>{''.join(cards)}</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='top-scorer-strip'>⚽ Golden Boot leader: {escape(str(top_s))}</div>", unsafe_allow_html=True)

    # Discipline row
    d = discipline
    pen_sub = f"{d['penalties_scored']} scored · {d['penalties_missed']} missed"
    yc = d["yellow_cards"] if d["yellow_cards"] else "—"
    rc = d["red_cards"]    if d["red_cards"]    else "—"
    og = d["own_goals"]
    cards_sub = (
        f"{d['cards_matches_counted']} matches counted"
        if d.get("cards_matches_counted")
        else "Tournament total"
    )
    checked_at = d.get("cards_last_checked") or d.get("cards_updated_at")
    if checked_at:
        cards_sub = f"{cards_sub} · checked {checked_at}"
    if d.get("cards_last_needed") is not None:
        cards_sub = f"{cards_sub} · needed {d['cards_last_needed']}"
    if d.get("cards_last_checked_pages"):
        cards_sub = f"{cards_sub} · opened {d['cards_last_checked_pages']}"
    if d.get("cards_last_added"):
        cards_sub = f"{cards_sub} · +{d['cards_last_added']} new"

    disc = [
        _metric_card("metric-pen",    "Penalties",     d["penalties_total"] or og*0 or d["penalties_scored"],
                     ICON_PEN,    BALL_IMAGE,  pen_sub),
        _metric_card("metric-yellow", "Yellow Cards",  yc, ICON_YELLOW, FANS_IMAGE, cards_sub),
        _metric_card("metric-red",    "Red Cards",     rc, ICON_RED,    PITCH_IMAGE, cards_sub),
        _metric_card("metric-og",     "Own Goals",     og, ICON_OG,     HERO_IMAGE, "Own goals this tournament"),
    ]
    st.markdown(f"<div class='metric-grid-disc'>{''.join(disc)}</div>", unsafe_allow_html=True)


# ── GROUP STANDINGS ───────────────────────────────────────────

def render_group_standings(standings):
    st.subheader("Group Standings")
    if not standings:
        st.info("Group standings will appear after group pages are scraped.")
        return

    # Group by group name
    from collections import OrderedDict
    groups = OrderedDict()
    for row in standings:
        g = row["group"]
        groups.setdefault(g, []).append(row)

    # Sort groups alphabetically and display in 2-col grid
    group_keys = sorted(groups.keys())
    cols = st.columns(2, gap="medium")

    st.markdown("<div class='standings-wrap'>", unsafe_allow_html=True)
    group_html_parts = []
    for gk in group_keys:
        rows = sorted(groups[gk], key=lambda r: r["position"])
        header = f"<div class='standings-group-header'>🏟 {escape(gk)}</div>"
        th = "<thead><tr><th>#</th><th>Team</th><th>P</th><th>W</th><th>D</th><th>L</th><th>GF</th><th>GA</th><th>GD</th><th>Pts</th></tr></thead>"
        tbody_rows = []
        for r in rows:
            pos_cls = f"pos-{r['position']}" if r["position"] <= 2 else ""
            tbody_rows.append(
                f"<tr class='{pos_cls}'>"
                f"<td>{r['position']}</td><td>{escape(r['team'])}</td>"
                f"<td>{r['played']}</td><td>{r['wins']}</td><td>{r['draws']}</td><td>{r['losses']}</td>"
                f"<td>{r['goals_for']}</td><td>{r['goals_against']}</td><td>{r['goal_difference']}</td>"
                f"<td><b>{r['points']}</b></td></tr>"
            )
        tbody = f"<tbody>{''.join(tbody_rows)}</tbody>"
        group_html_parts.append(f"{header}<table class='standings-table'>{th}{tbody}</table>")

    # Show two columns of groups
    half = (len(group_html_parts) + 1) // 2
    left  = "".join(group_html_parts[:half])
    right = "".join(group_html_parts[half:])

    st.markdown("</div>", unsafe_allow_html=True)

    lc, rc = st.columns(2, gap="large")
    with lc:
        st.markdown(f"<div class='standings-wrap'>{left}</div>", unsafe_allow_html=True)
    with rc:
        st.markdown(f"<div class='standings-wrap'>{right}</div>", unsafe_allow_html=True)


# ── MATCH RESULTS (scrollable, grouped by round) ──────────────

def is_round_open_for_results(round_label, round_buckets):
    if round_label not in GROUP_ROUND_SEQUENCE:
        return True
    idx = GROUP_ROUND_SEQUENCE.index(round_label)
    for previous_round in GROUP_ROUND_SEQUENCE[:idx]:
        completed = sum(
            1 for match in round_buckets.get(previous_round, [])
            if match.get("status") in {"FINISHED", "AWARDED"}
        )
        if completed < EXPECTED_ROUND_COUNTS[previous_round]:
            return False
    return True

def as_unplayed_match(match):
    copy = match.copy()
    copy["status"] = "SCHEDULED"
    copy["home_score"] = 0
    copy["away_score"] = 0
    copy["win_probability"] = None
    return copy

def missing_fixture_card(round_label, index):
    return {
        "round": round_label,
        "status": "SCHEDULED",
        "home_team": "Fixture",
        "away_team": f"Pending {index}",
        "home_score": 0,
        "away_score": 0,
        "utc_date": None,
        "stage": "World Cup 2026",
        "venue": "Waiting for fixture source",
        "win_probability": None,
    }

def match_date_value(match):
    value = match.get("match_date") or match.get("utc_date")
    if not value:
        return None
    return str(value)[:10]

def match_date_label(value):
    if value is None:
        return "Date TBD"
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.strftime("%Y-%m-%d")
    except ValueError:
        return value

def sorted_matches(matches):
    def key(match):
        date_value = match_date_value(match) or "9999-99-99"
        status_rank = 0 if match.get("status") in {"FINISHED", "AWARDED"} else 1
        return (date_value, status_rank, match.get("round", ""), match.get("home_team", ""))

    return sorted(matches, key=key)

def _match_card_html(match):
    status = match.get("status", "SCHEDULED")
    is_played = status in {"FINISHED", "AWARDED", "IN_PLAY", "LIVE", "PAUSED"}
    probability = match.get("win_probability") or {}
    ph = int(probability.get("home", 0) * 100)
    pd_ = int(probability.get("draw", 0) * 100)
    pa  = 100 - ph - pd_ if probability else 0
    stage = match.get("stage","World Cup 2026").replace("_"," ").title()
    score = (
        f"{escape(str(match.get('home_score', 0)))} – {escape(str(match.get('away_score', 0)))}"
        if is_played
        else "vs"
    )
    prob_html = (
        f"<div class='prob-label'>{escape(match['home_team'])} win: {ph}%</div>"
        f"<div class='prob-track'><div class='prob-fill' style='width:{ph}%'></div></div>"
        f"<div class='prob-foot'>Draw {pd_}% | {escape(match['away_team'])} {pa}%</div>"
        if probability and is_played
        else "<div class='prob-foot match-pending'>Not played yet</div>"
    )
    return (
        "<article class='match-card'>"
        "<div class='match-top'>"
        f"<div class='match-team'>{escape(match['home_team'])}</div>"
        f"<div class='match-score'>{score}</div>"
        f"<div class='match-team right'>{escape(match['away_team'])}</div>"
        "</div>"
        f"<div class='match-meta'><span class='status-pill'>{escape(status_badge(status))}</span>"
        f"&nbsp;&nbsp;{escape(format_match_time(match.get('utc_date')))}<br>"
        f"{escape(match.get('group', stage))}</div>"
        f"{prob_html}"
        "</article>"
    )


def render_match_cards(matches):
    st.subheader("Match Results")

    visible = sorted_matches([
        match for match in matches
        if match.get("status") in {"FINISHED", "AWARDED"}
    ])

    if not visible:
        st.info("No finished matches found yet.")
        return

    team_query = st.text_input("Search team", placeholder="Type a team name...", key="match_team_search")
    if team_query.strip():
        q = team_query.strip().lower()
        visible = [
            match for match in visible
            if q in match.get("home_team", "").lower()
            or q in match.get("away_team", "").lower()
        ]

    st.caption(f"Showing {len(visible)} finished matches.")
    if not visible:
        st.info("No finished matches match this search.")
        return

    cards = "".join(_match_card_html(m) for m in visible)
    st.markdown(
        f"<div class='matches-scroll'><div class='match-grid'>{cards}</div></div>",
        unsafe_allow_html=True,
    )


# ── TOURNAMENT PROGRESSION ────────────────────────────────────

def render_cumulative_progression(matches):
    st.markdown("<div class='section-card'>", unsafe_allow_html=True)
    st.subheader("Tournament Progression")
    if not matches:
        st.info("Tournament progression will appear after match results are scraped.")
        st.markdown("</div>", unsafe_allow_html=True)
        return
    df = pd.DataFrame(matches)
    df["match_index"] = range(1, len(df)+1)
    df["cumulative_goals"] = (df["home_score"]+df["away_score"]).cumsum()
    fig = px.line(df, x="match_index", y="cumulative_goals",
                  title="Cumulative Goals Over Tournament",
                  template=PLOT_TEMPLATE, markers=True, color_discrete_sequence=["#D9A441"])
    fig.update_layout(height=320, xaxis_title="Match Number", yaxis_title="Total Goals")
    fig.update_traces(line=dict(width=3), marker=dict(size=6))
    render_chart_panel(fig)
    st.markdown("</div>", unsafe_allow_html=True)


# ── ATTACK & DEFENSE ──────────────────────────────────────────

def render_team_strength(team_stats):
    st.markdown("<div class='section-card'>", unsafe_allow_html=True)
    st.subheader("Attack & Defense")
    if not team_stats:
        st.info("Stats appear after matches are scraped.")
        st.markdown("</div>", unsafe_allow_html=True)
        return
    df = pd.DataFrame(team_stats)
    render_html_table(df, ["team","played","goals_for","goals_against","goal_difference"], limit=12)

    at = df.sort_values(["goals_for","goal_difference","team"], ascending=[True,True,False]).tail(10)
    fig = px.bar(at, x="goals_for", y="team", orientation="h", color="goals_for",
                 title="Strongest Attack", template=PLOT_TEMPLATE,
                 color_continuous_scale=["#DCE3EA","#0B7A53"], text="goals_for")
    fig.update_layout(height=360); fig.update_traces(textposition="auto")
    render_chart_panel(fig)

    dt = df[df["played"]>0].sort_values(["goals_against","played","team"],ascending=[False,True,False]).tail(10)
    fig2 = px.bar(dt, x="goals_against", y="team", orientation="h", color="goals_against",
                  title="Strongest Defense (fewest conceded)", template=PLOT_TEMPLATE,
                  color_continuous_scale=["#D9A441","#D72638"], text="goals_against")
    fig2.update_layout(height=360); fig2.update_traces(textposition="auto")
    render_chart_panel(fig2)
    st.markdown("</div>", unsafe_allow_html=True)


# ── TOP SCORERS ───────────────────────────────────────────────

def render_top_scorers(scorers):
    st.markdown("<div class='section-card'>", unsafe_allow_html=True)
    st.subheader("Top Scorers")
    if not scorers:
        st.info("Scorers appear after match data is scraped.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    from api import get_player_image
    top10 = sorted(scorers, key=lambda x:(-x.get("total_goals",x["goals"]),x["player"]))[:10]
    colors = [("#FFD700","#FFA500"),("#C0C0C0","#808080"),("#CD7F32","#8B4513"),
              ("#D9A441","#9C5B00"),("#2A9D8F","#14213D"),("#D72638","#5B1020"),
              ("#0B7A53","#063D2B"),("#0B3D91","#03111F"),("#6D597A","#3D2D47"),("#E76F51","#8B4513")]

    rows = []
    for s, (c1,c2) in zip(top10, colors):
        nm  = escape(str(s["player"]))
        tm  = escape(str(s["team"]))
        g   = s.get("total_goals", s["goals"])
        pen = s.get("penalties",0)
        ini = nm[0].upper() if nm else "?"
        img = get_player_image(s["player"], s["team"])
        av  = (f"<img src='{img}' style='width:45px;height:45px;border-radius:50%;object-fit:cover;box-shadow:0 4px 12px rgba(0,0,0,.3)' alt='{nm}' loading='lazy'>"
               if img else
               f"<div style='width:45px;height:45px;border-radius:50%;background:linear-gradient(135deg,{c1},{c2});display:flex;align-items:center;justify-content:center;color:#fff;font-weight:900;font-size:1.2rem;box-shadow:0 4px 12px rgba(0,0,0,.3)'>{ini}</div>")
        pen_note = f" <span style='color:rgba(255,255,255,.45);font-size:.72rem'>incl. {pen} pen</span>" if pen else ""
        rows.append(
            f"<div style='display:flex;align-items:center;gap:.8rem;padding:.8rem .6rem;border-bottom:1px solid rgba(255,255,255,.08)'>"
            f"{av}<div style='flex:1'><div style='color:#FFF;font-weight:800;font-size:.95rem'>{nm}</div>"
            f"<div style='color:rgba(255,255,255,.6);font-size:.8rem'>{tm}</div></div>"
            f"<div style='text-align:right'><div style='color:#D9A441;font-weight:900;font-size:1.4rem'>{g}{pen_note}</div>"
            f"<div style='color:rgba(255,255,255,.5);font-size:.7rem;margin-top:-2px'>goals</div></div></div>"
        )

    st.markdown(
        f"<div style='background:rgba(3,17,31,.5);border-radius:8px;padding:.8rem;border:1px solid rgba(255,255,255,.08)'>{''.join(rows)}</div>",
        unsafe_allow_html=True,
    )

    sc = pd.DataFrame(top10)
    goal_col = "total_goals" if "total_goals" in sc.columns else "goals"
    fig = px.bar(sc.sort_values(goal_col,ascending=True), x=goal_col, y="player",
                 orientation="h", color="team", title="Golden Boot Race",
                 template=PLOT_TEMPLATE, color_discrete_sequence=COLORWAY)
    fig.update_layout(height=390)
    render_chart_panel(fig)
    st.markdown("</div>", unsafe_allow_html=True)


# ── MAIN ──────────────────────────────────────────────────────

def main():
    apply_theme()
    render_hero()

    lc, rc, cc = st.columns([2.4, .9, .9])
    lc.markdown("<div class='source-strip'><b>Live World Cup 2026 Analytics</b></div>", unsafe_allow_html=True)
    if rc.button("Refresh Now", width="stretch"):
        st.cache_data.clear()
        st.session_state["dashboard_data"] = get_dashboard_data()
        st.rerun()

    data = st.session_state.get("dashboard_data", default_dashboard_data())
    played   = data.get("played_matches", data["matches"])

    if cc.button("Sync FIFA Cards", width="stretch"):
        cards_result = refresh_cards_cache_from_dash(played_count=len(played))
        if cards_result["error"]:
            st.session_state["cards_refresh_error"] = cards_result["error"]
        else:
            st.session_state.pop("cards_refresh_error", None)
            st.session_state["cards_refresh_result"] = cards_result
        st.rerun()

    if st.session_state.get("cards_refresh_error"):
        st.warning(f"FIFA cards sync failed: {st.session_state['cards_refresh_error']}")

    if data["source"] == "not_connected":
        render_empty_state(data)

    disc     = data.get("discipline", {"yellow_cards":0,"red_cards":0,"penalties_total":0,"penalties_scored":0,"penalties_missed":0,"own_goals":0})
    disc     = merge_cards_cache(disc)

    render_metric_row(played, data["standings"], data["top_scorers"], data.get("team_stats",[]), disc)
    render_discipline_table(disc)

    st.markdown("<br>", unsafe_allow_html=True)
    render_group_standings(data["standings"])

    st.markdown("<br>", unsafe_allow_html=True)
    render_match_cards(played)

    st.markdown("<br>", unsafe_allow_html=True)
    render_cumulative_progression(played)

    c1, c2 = st.columns([1.12,1], gap="large")
    with c1:
        render_team_strength(data.get("team_stats",[]))
    with c2:
        render_top_scorers(data["top_scorers"])


if __name__ == "__main__":
    main()


