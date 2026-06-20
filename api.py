import re
from collections import defaultdict
from datetime import datetime
from io import StringIO

import pandas as pd
import requests
import streamlit as st

WIKIPEDIA_BASE = "https://en.wikipedia.org/wiki"
MAIN_URL = f"{WIKIPEDIA_BASE}/2026_FIFA_World_Cup"
USER_AGENT = "world-cup-dashboard/1.0 (portfolio educational project)"

# Group sub-pages A through L (12 groups in 2026 WC)
GROUP_LETTERS = list("ABCDEFGHIJKL")
GROUP_URLS = {
    f"Group {letter}": f"{WIKIPEDIA_BASE}/2026_FIFA_World_Cup_Group_{letter}"
    for letter in GROUP_LETTERS
}


def _clean_text(value):
    text = "" if pd.isna(value) else str(value)
    text = re.sub(r"\[[^\]]+\]", "", text)
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def _clean_team(value):
    text = _clean_text(value)
    text = re.sub(r"\s+\((H|Q)\)$", "", text)
    return text.strip()


def _score_from_text(value):
    text = _clean_text(value).replace("-", "–")
    match = re.search(r"(\d+)\s*[–]\s*(\d+)", text)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _date_from_match_table(table):
    text = " ".join(
        [_clean_text(c) for c in table.columns]
        + [_clean_text(v) for v in table.to_numpy().flatten()]
    )
    iso_match = re.search(r"\((20\d{2}-\d{2}-\d{2})\)", text)
    if iso_match:
        return iso_match.group(1)

    date_match = re.search(
        r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
        r"\s+(\d{1,2}),\s+(20\d{2})\b",
        text,
        re.I,
    )
    if not date_match:
        return None

    try:
        parsed = datetime.strptime(date_match.group(0), "%B %d, %Y")
        return parsed.strftime("%Y-%m-%d")
    except ValueError:
        return None


def _strength_score(team_name):
    base_scores = {
        "Argentina": 0.88, "France": 0.87, "Brazil": 0.86,
        "England": 0.84, "Spain": 0.83, "Portugal": 0.81,
        "Netherlands": 0.79, "Germany": 0.78, "United States": 0.72,
        "Mexico": 0.71, "Canada": 0.67,
    }
    return base_scores.get(team_name, 0.62)


@st.cache_data(ttl=3600, show_spinner=False)
def get_player_image(player_name, player_team=None):
    if not player_name or len(player_name.strip()) < 2:
        return None
    search_query = f"{player_name} {player_team}" if player_team else player_name
    return _search_wikipedia_image(search_query, player_name, player_team) or \
           _search_wikimedia_commons(search_query, player_name, player_team)


def _search_wikipedia_image(search_query, player_name, player_team=None):
    try:
        url = "https://en.wikipedia.org/w/api.php"
        search_params = {
            "action": "query", "format": "json",
            "srsearch": search_query, "srnamespace": "0",
            "srlimit": 5, "list": "search",
        }
        sr = requests.get(url, params=search_params, timeout=5, headers={"User-Agent": USER_AGENT})
        sr.raise_for_status()
        results = sr.json().get("query", {}).get("search", [])
        for result in results:
            ir = requests.get(url, params={
                "action": "query", "format": "json",
                "titles": result["title"],
                "prop": "pageimages|pageterms", "pithumbsize": 256,
            }, timeout=5, headers={"User-Agent": USER_AGENT})
            ir.raise_for_status()
            pages = ir.json().get("query", {}).get("pages", {})
            for page in pages.values():
                if "thumbnail" in page:
                    img = page["thumbnail"].get("source")
                    if img:
                        return img
    except Exception:
        pass
    return None


def _search_wikimedia_commons(search_query, player_name, player_team=None):
    try:
        url = "https://commons.wikimedia.org/w/api.php"
        sr = requests.get(url, params={
            "action": "query", "format": "json",
            "srsearch": search_query, "srnamespace": "6",
            "srlimit": 5, "list": "search",
        }, timeout=5, headers={"User-Agent": USER_AGENT})
        sr.raise_for_status()
        results = sr.json().get("query", {}).get("search", [])
        for result in results:
            fr = requests.get(url, params={
                "action": "query", "format": "json",
                "titles": result["title"],
                "prop": "imageinfo", "iiprop": "url",
            }, timeout=5, headers={"User-Agent": USER_AGENT})
            fr.raise_for_status()
            pages = fr.json().get("query", {}).get("pages", {})
            for page in pages.values():
                ii = page.get("imageinfo", [])
                if ii and "url" in ii[0]:
                    return ii[0]["url"]
    except Exception:
        pass
    return None


def calculate_win_probability(home_team, away_team, home_score=0, away_score=0, minute=90):
    hs = _strength_score(home_team)
    aw = _strength_score(away_team)
    delta = home_score - away_score
    tw = min(max(minute, 0), 90) / 90
    hr = hs + (delta * 0.18 * (0.45 + tw))
    ar = aw - (delta * 0.18 * (0.45 + tw))
    dr = 0.34 - abs(delta) * 0.08
    total = max(hr, 0.05) + max(ar, 0.05) + max(dr, 0.05)
    return {
        "home": round(max(hr, 0.05) / total, 2),
        "draw": round(max(dr, 0.05) / total, 2),
        "away": round(max(ar, 0.05) / total, 2),
    }


def _empty_payload(message, diagnostics=None):
    return {
        "source": "not_connected", "message": message,
        "diagnostics": diagnostics or [],
        "matches": [], "played_matches": [], "upcoming_matches": [],
        "standings": [], "top_scorers": [], "team_stats": [],
        "discipline": {
            "yellow_cards": 0, "red_cards": 0,
            "penalties_total": 0, "penalties_scored": 0, "penalties_missed": 0,
            "own_goals": 0,
        },
    }


def _fetch_html(url):
    r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=15)
    r.raise_for_status()
    return r.text


def _read_tables(html):
    return pd.read_html(StringIO(html))


# ─── STANDINGS ────────────────────────────────────────────────

def _is_standings_table(table):
    cols = {str(c) for c in table.columns}
    return {"Pos", "Teamvte", "Pld", "GF", "GA", "Pts"}.issubset(cols)


def _normalize_points(value):
    m = re.search(r"\d+", _clean_text(value))
    return int(m.group(0)) if m else 0


def _parse_standings_from_tables(tables, group_name):
    rows = []
    for table in tables:
        if not _is_standings_table(table):
            continue
        for _, row in table.iterrows():
            team = _clean_team(row.get("Teamvte"))
            if not team or team.lower() == "teamvte":
                continue
            rows.append({
                "group": group_name,
                "position": int(row.get("Pos", 0)),
                "team": team,
                "played": int(row.get("Pld", 0)),
                "wins": int(row.get("W", 0)),
                "draws": int(row.get("D", 0)),
                "losses": int(row.get("L", 0)),
                "goals_for": int(row.get("GF", 0)),
                "goals_against": int(row.get("GA", 0)),
                "goal_difference": int(str(row.get("GD", 0)).replace("−", "-")),
                "points": _normalize_points(row.get("Pts", 0)),
                "strength": _strength_score(team),
            })
        break  # Only first standings table per group page
    return rows


# ─── CARD PARSING FROM HTML ───────────────────────────────────

def _count_cards_from_html(html):
    """
    Wikipedia match report tables embed card icons as:
    - <img ...Yellow_card...>  or  <img ...Red_card...>
    - Or span classes like 'football-yellow-card'
    - Or text patterns like '(Y)' / '(R)'
    We count all occurrences across the page HTML.
    """
    yellow = 0
    red = 0

    # Image-based cards (Wikipedia standard)
    yellow += len(re.findall(
        r'(?:Yellow_card|yellow.card|yellowcard|YC\.svg|yel\.svg)',
        html, re.I
    ))
    red += len(re.findall(
        r'(?:Red_card|red.card|redcard|RC\.svg|red\.svg|Straight_red)',
        html, re.I
    ))

    # Span / class based
    yellow += len(re.findall(r'class=["\'][^"\']*(?:yellow.card|yc|caution)[^"\']*["\']', html, re.I))
    red    += len(re.findall(r'class=["\'][^"\']*(?:red.card|rc|sent.off)[^"\']*["\']', html, re.I))

    # Text annotation based: e.g. "(Y)" "(R)" in scorer cells
    yellow += len(re.findall(r'\(Y\)', html))
    red    += len(re.findall(r'\(R\)', html))

    # Unicode yellow/red squares sometimes used
    yellow += html.count('\U0001F7E8')  # 🟨
    red    += html.count('\U0001F7E5')  # 🟥

    return yellow, red


# ─── MATCH PARSING ────────────────────────────────────────────

def _match_from_result_table(table, group="-"):
    if table.shape[1] != 3 or table.empty:
        return None
    columns = [_clean_text(c) for c in table.columns]
    score = _score_from_text(columns[1])
    match_date = _date_from_match_table(table)
    home_team = _clean_team(columns[0])
    away_team = _clean_team(columns[2])
    if not home_team or not away_team or home_team == away_team:
        return None
    if home_team.lower() in {"team", "team 1", "home team"}:
        return None
    if away_team.lower() in {"team", "team 2", "away team"}:
        return None
    if score is None:
        if group == "-":
            return None
        fixture_text = " ".join(columns + [_clean_text(table.iloc[0, i]) for i in range(min(3, table.shape[1]))])
        looks_like_fixture = re.search(
            r"\bv\b|versus|TBD|June|July|\d{1,2}:\d{2}|Match|Stadium",
            fixture_text,
            re.I,
        )
        if not looks_like_fixture:
            return None
        return {
            "utc_date": match_date,
            "match_date": match_date,
            "stage": "World Cup 2026",
            "group": group,
            "home_team": home_team,
            "away_team": away_team,
            "home_score": 0,
            "away_score": 0,
            "minute": 0,
            "status": "SCHEDULED",
            "venue": "Venue TBD",
            "events": [],
            "win_probability": None,
            "home_scorers_text": "",
            "away_scorers_text": "",
        }
    home_score, away_score = score
    return {
        "utc_date": match_date,
        "match_date": match_date,
        "stage": "World Cup 2026",
        "group": group,
        "home_team": home_team,
        "away_team": away_team,
        "home_score": home_score,
        "away_score": away_score,
        "minute": 90,
        "status": "FINISHED",
        "venue": "See Wikipedia match report",
        "events": [],
        "win_probability": calculate_win_probability(home_team, away_team, home_score, away_score),
        "home_scorers_text": _clean_text(table.iloc[0, 0]),
        "away_scorers_text": _clean_text(table.iloc[0, 2]),
    }


# ─── EVENT PARSING ────────────────────────────────────────────

def _parse_cell_events(cell_text, team):
    text = _clean_text(cell_text)
    if not text:
        return []
    events = []
    seg = re.compile(
        r"([A-Za-zÀ-ÖØ-öø-ÿ\s\.\-']+?)"
        r"((?:\s*,?\s*\d+(?:\+\d+)?')+)"
        r"(\s*\((?:pen\.|o\.g\.)\))?"
    )
    pos = 0
    while pos < len(text):
        m = seg.search(text, pos)
        if not m:
            break
        raw_name = m.group(1).strip(" ,")
        minutes_block = m.group(2)
        modifier = (m.group(3) or "").strip().lower()
        minute_count = len(re.findall(r"\d+(?:\+\d+)?'", minutes_block))
        if raw_name:
            if "o.g." in modifier:
                for _ in range(minute_count):
                    events.append({"player": raw_name, "team": team, "type": "own_goal"})
            elif "pen." in modifier:
                for _ in range(minute_count):
                    events.append({"player": raw_name, "team": team, "type": "penalty"})
            else:
                for _ in range(minute_count):
                    events.append({"player": raw_name, "team": team, "type": "goal"})
        pos = m.end()
    return events


def _build_top_scorers(matches):
    totals = defaultdict(lambda: {"player": "", "team": "", "goals": 0, "penalties": 0})
    for match in matches:
        for cell, team in [
            (match.get("home_scorers_text", ""), match["home_team"]),
            (match.get("away_scorers_text", ""), match["away_team"]),
        ]:
            for ev in _parse_cell_events(cell, team):
                key = (ev["player"], ev["team"])
                totals[key]["player"] = ev["player"]
                totals[key]["team"] = ev["team"]
                if ev["type"] == "goal":
                    totals[key]["goals"] += 1
                elif ev["type"] == "penalty":
                    totals[key]["penalties"] += 1
    scorers = list(totals.values())
    for s in scorers:
        s["total_goals"] = s["goals"] + s["penalties"]
    scorers.sort(key=lambda x: (-x["total_goals"], x["player"]))
    return scorers


def _build_discipline_from_matches_and_html(matches, group_html_map):
    """Count cards from group page HTMLs; count pens/OG from match texts."""
    yellow_total = 0
    red_total = 0
    penalties_scored = 0
    own_goals = 0

    # Cards from HTML
    for html in group_html_map.values():
        y, r = _count_cards_from_html(html)
        yellow_total += y
        red_total    += r

    # Pens + OG from scorer text
    for match in matches:
        for cell, team in [
            (match.get("home_scorers_text", ""), match["home_team"]),
            (match.get("away_scorers_text", ""), match["away_team"]),
        ]:
            for ev in _parse_cell_events(cell, team):
                if ev["type"] == "penalty":
                    penalties_scored += 1
                elif ev["type"] == "own_goal":
                    own_goals += 1

    return {
        "yellow_cards": yellow_total,
        "red_cards": red_total,
        "penalties_total": penalties_scored,
        "penalties_scored": penalties_scored,
        "penalties_missed": 0,  # not detectable from scorer text alone
        "own_goals": own_goals,
    }


def _build_team_stats(matches):
    stats = {}
    for match in matches:
        home, away = match["home_team"], match["away_team"]
        stats.setdefault(home, {"team": home, "played": 0, "goals_for": 0, "goals_against": 0})
        stats.setdefault(away, {"team": away, "played": 0, "goals_for": 0, "goals_against": 0})
        stats[home]["played"] += 1
        stats[away]["played"] += 1
        stats[home]["goals_for"]     += match["home_score"]
        stats[home]["goals_against"] += match["away_score"]
        stats[away]["goals_for"]     += match["away_score"]
        stats[away]["goals_against"] += match["home_score"]
    rows = []
    for row in stats.values():
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
        rows.append(row)
    rows.sort(key=lambda x: (-x["goals_for"], x["goals_against"], x["team"]))
    return rows


# ─── ROUND ASSIGNMENT ─────────────────────────────────────────
# 2026 WC: 12 groups x 4 teams, 3 matchdays = 72 group matches.
# A matchday means each team is playing its 1st/2nd/3rd group match,
# so the same team must not appear twice in the same matchday.

MATCHDAY_THRESHOLDS = [
    (24,  "Group Stage – Matchday 1"),   # 12 groups × 2 matches/group in MD1 = 24
    (48,  "Group Stage – Matchday 2"),
    (72,  "Group Stage – Matchday 3"),
    (88,  "Round of 32"),
    (96,  "Round of 16"),
    (100, "Quarter-finals"),
    (102, "Semi-finals"),
    (103, "Third Place Play-off"),
    (104, "Final"),
]

def _assign_rounds(matches):
    group_buckets = defaultdict(list)
    knockout_matches = []
    for match in matches:
        group = match.get("group", "-")
        if str(group).startswith("Group "):
            group_buckets[group].append(match)
        else:
            knockout_matches.append(match)

    labeled_group_matches = []
    for group in sorted(group_buckets):
        matchdays = [
            {"label": "Group Stage – Matchday 1", "teams": set(), "matches": []},
            {"label": "Group Stage – Matchday 2", "teams": set(), "matches": []},
            {"label": "Group Stage – Matchday 3", "teams": set(), "matches": []},
        ]

        overflow = []
        for match in group_buckets[group]:
            teams = {match["home_team"], match["away_team"]}
            placed = False
            for day in matchdays:
                if len(day["matches"]) >= 2:
                    continue
                if day["teams"].isdisjoint(teams):
                    m = match.copy()
                    m["round"] = day["label"]
                    day["matches"].append(m)
                    day["teams"].update(teams)
                    placed = True
                    break
            if not placed:
                overflow.append(match)

        for day in matchdays:
            labeled_group_matches.extend(day["matches"])

        # Keep unexpected extra group rows visible without breaking team uniqueness.
        for match in overflow:
            m = match.copy()
            m["round"] = "Group Stage – Extra Fixtures"
            labeled_group_matches.append(m)

    labeled_knockouts = []
    knockout_labels = [
        (16, "Round of 32"),
        (8, "Round of 16"),
        (4, "Quarter-finals"),
        (2, "Semi-finals"),
        (1, "Third Place Play-off"),
        (1, "Final"),
    ]
    cursor = 0
    for size, label in knockout_labels:
        for match in knockout_matches[cursor:cursor + size]:
            m = match.copy()
            m["round"] = label
            labeled_knockouts.append(m)
        cursor += size

    for match in knockout_matches[cursor:]:
        m = match.copy()
        m["round"] = "Knockout Fixtures"
        labeled_knockouts.append(m)

    return labeled_group_matches + labeled_knockouts


# ─── MAIN DATA FETCH ──────────────────────────────────────────

@st.cache_data(ttl=300, show_spinner=False)
def get_dashboard_data():
    try:
        # 1. Fetch main page for overall match tables
        main_html  = _fetch_html(MAIN_URL)
        main_tables = _read_tables(main_html)

        # 2. Parse matches from main page
        all_matches = []
        for table in main_tables:
            m = _match_from_result_table(table)
            if m:
                all_matches.append(m)

        # 3. Fetch group sub-pages for standings + card counts
        group_standings = []
        group_html_map  = {}
        for group_name, url in GROUP_URLS.items():
            try:
                gh = _fetch_html(url)
                group_html_map[group_name] = gh
                gt = _read_tables(gh)

                # Parse standings from group page
                gs = _parse_standings_from_tables(gt, group_name)
                group_standings.extend(gs)
                group_teams = {row["team"] for row in gs}

                # Also parse matches from group page (more complete than main page)
                for t in gt:
                    gm = _match_from_result_table(t, group=group_name)
                    if gm and group_teams and (
                        gm["home_team"] not in group_teams
                        or gm["away_team"] not in group_teams
                    ):
                        gm = None
                    if gm:
                        all_matches.append(gm)
            except Exception:
                pass

        # Deduplicate by fixture, preferring group-page rows and played rows.
        unique_by_fixture = {}
        for m in all_matches:
            key = (m["home_team"], m["away_team"])
            existing = unique_by_fixture.get(key)
            if existing is None:
                unique_by_fixture[key] = m
                continue

            existing_score = (
                existing.get("group", "-") != "-",
                existing.get("status") in {"FINISHED", "AWARDED", "IN_PLAY", "LIVE", "PAUSED"},
            )
            new_score = (
                m.get("group", "-") != "-",
                m.get("status") in {"FINISHED", "AWARDED", "IN_PLAY", "LIVE", "PAUSED"},
            )
            if new_score > existing_score:
                unique_by_fixture[key] = m

        unique_matches = list(unique_by_fixture.values())

        matches = _assign_rounds(unique_matches)
        played_matches = [
            m for m in matches
            if m.get("status") in {"FINISHED", "AWARDED", "IN_PLAY", "LIVE", "PAUSED"}
        ]
        upcoming_matches = [
            m for m in matches
            if m.get("status") in {"TIMED", "SCHEDULED"}
        ]

        # 4. Standings fallback
        if not group_standings:
            from api import _build_standings_from_matches
            group_standings = _build_standings_from_matches(played_matches)

        top_scorers = _build_top_scorers(played_matches)
        team_stats  = _build_team_stats(played_matches)
        discipline  = _build_discipline_from_matches_and_html(played_matches, group_html_map)

        total_goals  = sum(m["home_score"] + m["away_score"] for m in played_matches)
        last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return {
            "source": "Wikipedia (main + group pages)",
            "message": (
                f"Scraped {len(played_matches)} played matches, {len(upcoming_matches)} upcoming matches, {total_goals} goals. "
                f"Groups fetched: {len(group_html_map)}. Last refresh: {last_updated}."
            ),
            "diagnostics": [
                f"Main URL: {MAIN_URL}",
                f"Group pages fetched: {list(group_html_map.keys())}",
            ],
            "matches": matches,
            "played_matches": played_matches,
            "upcoming_matches": upcoming_matches,
            "standings": group_standings,
            "top_scorers": top_scorers,
            "team_stats": team_stats,
            "discipline": discipline,
        }
    except Exception as exc:
        return _empty_payload(
            "Could not scrape World Cup 2026 data from Wikipedia.",
            diagnostics=[str(exc), f"Main URL: {MAIN_URL}"],
        )


def _build_standings_from_matches(matches):
    table = {}
    for match in matches:
        home, away = match["home_team"], match["away_team"]
        for t in [home, away]:
            table.setdefault(t, {
                "group": match.get("group", "-"),
                "position": 0, "team": t,
                "played": 0, "wins": 0, "draws": 0, "losses": 0,
                "goals_for": 0, "goals_against": 0, "goal_difference": 0,
                "points": 0, "strength": _strength_score(t),
            })
        hs, as_ = match["home_score"], match["away_score"]
        table[home]["played"] += 1; table[away]["played"] += 1
        table[home]["goals_for"] += hs; table[home]["goals_against"] += as_
        table[away]["goals_for"] += as_; table[away]["goals_against"] += hs
        if hs > as_:
            table[home]["wins"] += 1; table[away]["losses"] += 1; table[home]["points"] += 3
        elif as_ > hs:
            table[away]["wins"] += 1; table[home]["losses"] += 1; table[away]["points"] += 3
        else:
            table[home]["draws"] += 1; table[away]["draws"] += 1
            table[home]["points"] += 1; table[away]["points"] += 1
    rows = list(table.values())
    for r in rows:
        r["goal_difference"] = r["goals_for"] - r["goals_against"]
    rows.sort(key=lambda r: (-r["points"], -r["goal_difference"], -r["goals_for"], r["team"]))
    for i, r in enumerate(rows, 1):
        r["position"] = i
    return rows
