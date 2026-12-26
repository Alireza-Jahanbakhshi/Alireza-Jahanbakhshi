#!/usr/bin/env python3
"""Render the dynamic SVG assets for Alireza-Jahanbakhshi's GitHub profile.

Everything is drawn from code with the Python standard library:
  - hero banner (name, tagline, MCU pinout with live signal traces)
  - website / LinkedIn / GitHub link pills
  - bench telemetry strip (repos, stars, forks, followers, start year)
  - "Selected work" rows, generated from the pinned repos in profile.config.json
  - the README "Selected work" section between <!-- WORK:START --> / <!-- WORK:END -->

Data comes from the GitHub REST API. A snapshot in data/snapshot.json keeps
local builds working offline and acts as a fallback if the API is unreachable.
The animated PCB contribution graph is rendered separately by the
MatinBodaghi/github-profile-circuit action in .github/workflows/update-profile.yml.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import textwrap
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.config.json"
SNAPSHOT_PATH = ROOT / "data" / "snapshot.json"
README_PATH = ROOT / "README.md"
ASSETS_DIR = ROOT / "assets"
WORK_DIR = ASSETS_DIR / "work"

WORK_START = "<!-- WORK:START -->"
WORK_END = "<!-- WORK:END -->"

UA = "Alireza-Profile-Readme/2.0 (+https://github.com/Alireza-Jahanbakhshi)"
MONO = "'JetBrains Mono','Cascadia Code','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"
SANS = "'Inter','Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif"

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def esc(value: object) -> str:
    return xml_escape(str(value), {'"': "&quot;"})


def esc_html(value: object) -> str:
    return xml_escape(str(value), {'"': "&quot;"})


def fmt(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def mono_w(text: str, size: float, tracking: float = 0.0) -> float:
    return len(text) * (size * 0.60 + tracking)


def truncate(text: str, limit: int) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,.;:—-") + "…"


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "item"


def palette(theme: str) -> dict:
    if theme == "dark":
        return {
            "bg": "#070d0b",
            "panel": "#0c1613",
            "panel2": "#101c18",
            "line": "#1d3129",
            "line2": "#2a463b",
            "dots": "#2a4038",
            "text": "#eef7f3",
            "text2": "#b8cec6",
            "muted": "#8ba69d",
            "dim": "#607c73",
            "green": "#57f2b4",
            "amber": "#ffb454",
            "copper": "#e98a55",
            "gold": "#e8c56c",
            "blue": "#7cc7ff",
            "violet": "#b3a1ff",
            "pin": "#2f4c41",
            "chip": "#0d1916",
            "chip_edge": "#3a5c4f",
            "die": "#08120f",
            "die_grid": "#163027",
        }
    return {
        "bg": "#f4f0e5",
        "panel": "#fbf9f3",
        "panel2": "#f1ecdf",
        "line": "#d8cfba",
        "line2": "#c4b9a1",
        "dots": "#cdc3ac",
        "text": "#16241f",
        "text2": "#3a4f48",
        "muted": "#5e746b",
        "dim": "#6f8279",
        "green": "#07855a",
        "amber": "#a65a08",
        "copper": "#a84a18",
        "gold": "#7d6114",
        "blue": "#1d6fb8",
        "violet": "#5a45c4",
        "pin": "#c3b9a2",
        "chip": "#fffdf7",
        "chip_edge": "#a59b84",
        "die": "#f4efe2",
        "die_grid": "#ddd5c3",
    }


ACCENTS = ("copper", "blue", "violet", "green", "gold", "amber")

# Octicons (MIT), drawn as vector paths so no external font or icon host is used.
ICON_STAR = (
    "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279"
    "l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1"
    "-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"
)
ICON_FORK = (
    "M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878"
    "a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25"
    "v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0"
    "0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"
)
ICON_GITHUB = (
    "M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49"
    "-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82"
    ".72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15"
    "-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82"
    ".44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2"
    " 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z"
)

# --------------------------------------------------------------------------- #
# Data collection
# --------------------------------------------------------------------------- #


def http_get(url: str, token: str = "", accept: str = "application/vnd.github+json", timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def fetch_profile(username: str, token: str) -> dict:
    raw = json.loads(http_get(f"https://api.github.com/users/{urllib.parse.quote(username)}", token))
    keys = (
        "login", "name", "bio", "company", "location", "blog", "html_url",
        "public_repos", "public_gists", "followers", "following", "created_at",
    )
    return {k: raw.get(k) for k in keys}


def fetch_repos(username: str, token: str) -> list:
    url = f"https://api.github.com/users/{urllib.parse.quote(username)}/repos?per_page=100&sort=updated"
    raw = json.loads(http_get(url, token))
    keys = (
        "name", "full_name", "html_url", "description", "homepage", "language",
        "stargazers_count", "forks_count", "fork", "private", "pushed_at", "topics",
    )
    repos = [{k: repo.get(k) for k in keys} for repo in raw]
    # Hard guard: private repositories are never stored, drawn or shown.
    return [repo for repo in repos if not repo.get("private")]


def parse_contribution_html(page: str) -> list:
    """Parse GitHub's public contribution calendar fragment (no token, public days only)."""
    tips = {}
    for m in re.finditer(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>(.*?)</tool-tip>', page, re.S):
        tips[m.group(1)] = " ".join(re.sub(r"<[^>]+>", "", html.unescape(m.group(2))).split())
    days = []
    for m in re.finditer(r'<td\b([^>]*data-date="([^"]+)"[^>]*)>', page):
        attrs, day = m.group(1), m.group(2)
        level_m = re.search(r'data-level="(\d+)"', attrs)
        id_m = re.search(r'\bid="([^"]+)"', attrs)
        tip = tips.get(id_m.group(1), "") if id_m else ""
        count_m = re.search(r'([\d,]+)\s+contributions?\b', tip)
        count = int(count_m.group(1).replace(",", "")) if count_m else 0
        days.append({
            "date": day,
            "count": count,
            "level": int(level_m.group(1)) if level_m else (1 if count else 0),
        })
    if not days:
        raise RuntimeError("public contribution calendar returned no cells")
    return days


def build_weeks(days: list) -> list:
    by_date = {}
    for d in days:
        dt = date.fromisoformat(d["date"])
        by_date[dt] = {
            "date": d["date"],
            "count": int(d.get("count") or 0),
            "level": int(d.get("level") or 0),
        }
    if not by_date:
        return []
    sunday = lambda x: (x.weekday() + 1) % 7
    dmin, dmax = min(by_date), max(by_date)
    start = dmin - timedelta(days=sunday(dmin))
    end = dmax + timedelta(days=6 - sunday(dmax))
    weeks, cur = [], start
    while cur <= end:
        week = []
        for _ in range(7):
            cell = by_date.get(cur)
            if cell is None:
                cell = {"date": cur.isoformat(), "count": 0, "level": 0}
            if cell["count"] > 0 and cell["level"] < 1:
                cell["level"] = 1
            week.append(cell)
            cur += timedelta(days=1)
        weeks.append(week)
    return weeks


def fetch_public_contributions(username: str) -> dict:
    page = http_get(f"https://github.com/users/{urllib.parse.quote(username)}/contributions", accept="text/html")
    return {"source": "public-html", "weeks": build_weeks(parse_contribution_html(page))}


GRAPHQL_LEVELS = {
    "NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4,
}


def fetch_contributions_graphql(username: str, token: str) -> dict:
    """Same public GraphQL calendar the circuit action uses (no private repo details)."""
    query = (
        "query($login:String!){user(login:$login){contributionsCollection{"
        "contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}"
    )
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "User-Agent": UA,
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("errors"):
        raise RuntimeError(str(data["errors"][0].get("message", "GraphQL error")))
    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = []
    for week in calendar["weeks"]:
        for d in week["contributionDays"]:
            days.append({
                "date": d["date"],
                "count": int(d["contributionCount"]),
                "level": GRAPHQL_LEVELS.get(d.get("contributionLevel"), 0),
            })
    return {"source": "graphql-public", "weeks": build_weeks(days)}


def contribution_stats(weeks: list) -> dict:
    days = [d for w in weeks for d in w]
    counts = [int(d.get("count") or 0) for d in days]
    longest = cur = 0
    for c in counts:
        if c > 0:
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0
    return {
        "total": sum(counts),
        "active_days": sum(1 for c in counts if c > 0),
        "longest_streak": longest,
        "peak": max(counts) if counts else 0,
    }


def collect(username: str, offline: bool) -> dict:
    snapshot = None
    if SNAPSHOT_PATH.exists():
        snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    if offline:
        if not snapshot:
            raise SystemExit("No data/snapshot.json found; run once without --offline first.")
        return snapshot

    token = os.environ.get("GITHUB_TOKEN") or ""
    try:
        profile = fetch_profile(username, token)
        repos = fetch_repos(username, token)
        contributions = None
        if token:
            try:
                contributions = fetch_contributions_graphql(username, token)
            except Exception as exc:  # noqa: BLE001 - fall back to the public HTML calendar
                print(f"warning: GraphQL calendar failed ({exc}); trying public HTML", file=sys.stderr)
        if contributions is None:
            try:
                contributions = fetch_public_contributions(username)
            except Exception as exc:  # noqa: BLE001 - keep the mobile circuit fresh from snapshot data
                if snapshot and snapshot.get("contributions"):
                    print(f"warning: contribution fetch failed ({exc}); using snapshot", file=sys.stderr)
                    contributions = snapshot["contributions"]
                else:
                    raise
        return {"profile": profile, "repos": repos, "contributions": contributions}
    except Exception as exc:  # noqa: BLE001 - fall back to the committed snapshot
        if snapshot:
            print(f"warning: live fetch failed ({exc}); using data/snapshot.json", file=sys.stderr)
            return snapshot
        raise


# --------------------------------------------------------------------------- #
# SVG: hero banner
# --------------------------------------------------------------------------- #


def coding_since(cfg: dict, snap: dict, profile: dict) -> str:
    """Year shown in the hero and telemetry strip (configurable, defaults to GitHub join year)."""
    value = cfg.get("coding_since")
    if value:
        return str(value)
    return (profile.get("created_at") or "2022")[:4]


def render_hero(cfg: dict, snap: dict, p: dict) -> str:
    W, H = 1200, 420
    created_year = coding_since(cfg, snap, snap.get("profile", {}))

    cx, cy = 972, 196
    body = 132
    bx, by = cx - body // 2, cy - body // 2
    pin_off, pin_pitch, pin_len, pin_w = 45.5, 13.0, 22, 6
    pin_ys = [cy - pin_off + i * pin_pitch for i in range(8)]
    pin_xs = [cx - pin_off + i * pin_pitch for i in range(8)]

    pins = []
    for x in pin_xs:
        pins.append(f'<rect x="{fmt(x - pin_w / 2)}" y="{by - pin_len}" width="{pin_w}" height="{pin_len}" rx="1.6" fill="{p["pin"]}"/>')
        pins.append(f'<rect x="{fmt(x - pin_w / 2)}" y="{by + body}" width="{pin_w}" height="{pin_len}" rx="1.6" fill="{p["pin"]}"/>')
    for y in pin_ys:
        pins.append(f'<rect x="{bx - pin_len}" y="{fmt(y - pin_w / 2)}" width="{pin_len}" height="{pin_w}" rx="1.6" fill="{p["pin"]}"/>')
        pins.append(f'<rect x="{bx + body}" y="{fmt(y - pin_w / 2)}" width="{pin_len}" height="{pin_w}" rx="1.6" fill="{p["pin"]}"/>')

    left_via_x, left_label_x = 838.0, 826.0
    right_via_x, right_label_x = 1084.0, 1096.0
    trace_c, via_c = p["line2"], p["copper"]
    traces, flows = [], []
    left_labels = cfg.get("chip", {}).get("left", [])
    right_labels = cfg.get("chip", {}).get("right", [])
    left_pins = [1, 3, 5]
    right_pins = [0, 2, 4]

    for idx, (pin, label) in enumerate(zip(left_pins, left_labels)):
        y = pin_ys[pin]
        pin_x = bx - pin_len
        traces.append(f'<path d="M {fmt(pin_x)} {fmt(y)} H {fmt(left_via_x)}" fill="none" stroke="{trace_c}" stroke-width="2" stroke-linecap="round"/>')
        traces.append(
            f'<circle cx="{fmt(left_via_x)}" cy="{fmt(y)}" r="4.2" fill="{p["bg"]}" stroke="{via_c}" stroke-width="2"/>'
            f'<circle cx="{fmt(left_via_x)}" cy="{fmt(y)}" r="1.3" fill="{via_c}"/>'
        )
        traces.append(
            f'<text x="{fmt(left_label_x)}" y="{fmt(y + 3.8)}" text-anchor="end" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.25" fill="{p["muted"]}">{esc(label)}</text>'
        )
        if idx == 0:
            flows.append(
                f'<path class="flow" d="M {fmt(pin_x)} {fmt(y)} H {fmt(left_via_x)}" pathLength="100" fill="none" stroke="{p["green"]}" stroke-width="2.2" filter="url(#glow)"/>'
            )

    for idx, (pin, label) in enumerate(zip(right_pins, right_labels)):
        y = pin_ys[pin]
        pin_x = bx + body + pin_len
        traces.append(f'<path d="M {fmt(pin_x)} {fmt(y)} H {fmt(right_via_x)}" fill="none" stroke="{trace_c}" stroke-width="2" stroke-linecap="round"/>')
        traces.append(
            f'<circle cx="{fmt(right_via_x)}" cy="{fmt(y)}" r="4.2" fill="{p["bg"]}" stroke="{via_c}" stroke-width="2"/>'
            f'<circle cx="{fmt(right_via_x)}" cy="{fmt(y)}" r="1.3" fill="{via_c}"/>'
        )
        traces.append(
            f'<text x="{fmt(right_label_x)}" y="{fmt(y + 3.8)}" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.25" fill="{p["muted"]}">{esc(label)}</text>'
        )
        if idx == 2:
            flows.append(
                f'<path class="flow b" d="M {fmt(pin_x)} {fmt(y)} H {fmt(right_via_x)}" pathLength="100" fill="none" stroke="{p["amber"]}" stroke-width="2.2" filter="url(#glow)"/>'
            )

    pills = []
    px = 64.0
    for label in cfg.get("hero_skills", []):
        w = len(label) * 7.4 + 28
        pills.append(
            f'<rect x="{fmt(px)}" y="352" width="{fmt(w)}" height="28" rx="14" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="1"/>'
            f'<text x="{fmt(px + w / 2)}" y="370" text-anchor="middle" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.05" fill="{p["muted"]}">{esc(label)}</text>'
        )
        px += w + 8

    wave_x, wave_y = cx - 21, cy - 36
    wave = f"M {wave_x} {wave_y}"
    for k in range(7):
        wave += f" h 6 v {-7 if k % 2 == 0 else 7}"

    meta_role = f"{cfg.get('role', '')}  /  {cfg.get('focus', '')}".upper()
    top_url = f"github.com/{cfg.get('username', '')}"
    status_text = f"EST. {esc(created_year)}  ·  ENGINEERING"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(cfg.get('name', ''))} - {esc(meta_role)}">
  <defs>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="18"/></clipPath>
    <clipPath id="dieclip"><rect x="{cx - 48}" y="{cy - 48}" width="96" height="96" rx="5"/></clipPath>
    <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="1.4" cy="1.4" r="1.25" fill="{p["dots"]}" opacity="0.42"/>
    </pattern>
    <pattern id="diegrid" width="8" height="8" patternUnits="userSpaceOnUse">
      <path d="M 8 0 H 0 V 8" fill="none" stroke="{p["die_grid"]}" stroke-width="0.8"/>
    </pattern>
    <radialGradient id="halo" cx="50%" cy="50%" r="50%">
      <stop offset="0" stop-color="{p["green"]}" stop-opacity="0.20"/>
      <stop offset="0.55" stop-color="{p["green"]}" stop-opacity="0.06"/>
      <stop offset="1" stop-color="{p["green"]}" stop-opacity="0"/>
    </radialGradient>
    <filter id="glow" x="-120%" y="-120%" width="340%" height="340%">
      <feGaussianBlur stdDeviation="2.4" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <style>
      .flow {{ stroke-dasharray: 12 104; stroke-linecap: round; animation: sig 3.2s linear infinite; }}
      .flow.b {{ animation-duration: 4.4s; animation-delay: -1.6s; }}
      .blink {{ animation: blink 2.2s ease-in-out infinite; }}
      .tx {{ animation: blink 1.15s steps(2, end) infinite; }}
      @keyframes sig {{ from {{ stroke-dashoffset: 116; }} to {{ stroke-dashoffset: 0; }} }}
      @keyframes blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
      @media (prefers-reduced-motion: reduce) {{ .flow, .blink, .tx {{ animation: none; }} }}
    </style>
  </defs>

  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="{p["bg"]}"/>
    <rect width="{W}" height="{H}" fill="url(#dots)"/>
    <circle cx="{cx}" cy="{cy}" r="260" fill="url(#halo)"/>
  </g>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="17.5" fill="none" stroke="{p["line"]}" stroke-width="1.5"/>

  <g stroke="{p["line2"]}" stroke-width="1.4" fill="none" opacity="0.75">
    <path d="M 30 52 V 32 H 50"/>
    <path d="M 1170 52 V 32 H 1150"/>
    <path d="M 30 368 V 388 H 50"/>
    <path d="M 1170 368 V 388 H 1150"/>
  </g>

  <circle class="blink" cx="68" cy="66" r="4" fill="{p["green"]}"/>
  <text x="82" y="70" font-family="{MONO}" font-size="11.5" font-weight="500" letter-spacing="2" fill="{p["muted"]}">{esc(cfg.get("username", ""))}<tspan fill="{p["dim"]}"> / README</tspan></text>
  <text x="1136" y="70" text-anchor="end" font-family="{MONO}" font-size="11.5" font-weight="500" letter-spacing="1.2" fill="{p["dim"]}">{esc(top_url)}</text>

  <text x="64" y="122" font-family="{MONO}" font-size="12.5" font-weight="700" letter-spacing="2.6" fill="{p["amber"]}">{esc(meta_role)}</text>
  <text x="62" y="206" font-family="{SANS}" font-size="82" font-weight="800" letter-spacing="0.5" fill="{p["text"]}">ALIREZA</text>
  <text x="62" y="288" font-family="{SANS}" font-size="82" font-weight="800" letter-spacing="0.5" fill="{p["text"]}">JAHANBAKHSHI</text>
  <text x="65" y="328" font-family="{SANS}" font-size="19.5" font-weight="400" fill="{p["text2"]}">{esc(cfg.get("tagline", ""))}</text>
  {"".join(pills)}
  <text x="1136" y="370" text-anchor="end" font-family="{MONO}" font-size="10.5" font-weight="500" letter-spacing="1.4" fill="{p["dim"]}">{status_text}</text>

  <g>
    {"".join(pins)}
    {"".join(traces)}
    <rect x="{bx}" y="{by}" width="{body}" height="{body}" rx="12" fill="{p["chip"]}" stroke="{p["chip_edge"]}" stroke-width="1.6"/>
    <text x="{bx - 1}" y="{by - 9}" font-family="{MONO}" font-size="9" font-weight="600" letter-spacing="1.2" fill="{p["dim"]}">U1</text>
    <rect x="{cx - 48}" y="{cy - 48}" width="96" height="96" rx="5" fill="{p["die"]}" stroke="{p["line2"]}" stroke-width="1"/>
    <g clip-path="url(#dieclip)">
      <rect x="{cx - 48}" y="{cy - 48}" width="96" height="96" fill="url(#diegrid)" opacity="0.55"/>
    </g>
    <circle cx="{cx - 38}" cy="{cy - 38}" r="2" fill="{p["green"]}"/>
    <path d="{wave}" fill="none" stroke="{p["green"]}" stroke-width="1.5" stroke-linecap="square" stroke-linejoin="miter" opacity="0.95"/>
    <text x="{cx}" y="{cy + 15}" text-anchor="middle" font-family="{SANS}" font-size="38" font-weight="800" letter-spacing="1.5" fill="{p["text"]}">AJ</text>
    <text x="{cx}" y="{cy + 36}" text-anchor="middle" font-family="{MONO}" font-size="8.5" font-weight="600" letter-spacing="1.3" fill="{p["muted"]}">REV 2.6</text>
    {"".join(flows)}
    <circle class="blink" cx="938" cy="302" r="3" fill="{p["green"]}"/>
    <text x="938" y="320" text-anchor="middle" font-family="{MONO}" font-size="8.5" font-weight="600" letter-spacing="1.2" fill="{p["dim"]}">3V3</text>
    <circle class="tx" cx="972" cy="302" r="3" fill="{p["amber"]}"/>
    <text x="972" y="320" text-anchor="middle" font-family="{MONO}" font-size="8.5" font-weight="600" letter-spacing="1.2" fill="{p["dim"]}">TX</text>
    <circle class="blink" cx="1006" cy="302" r="3" fill="{p["green"]}"/>
    <text x="1006" y="320" text-anchor="middle" font-family="{MONO}" font-size="8.5" font-weight="600" letter-spacing="1.2" fill="{p["dim"]}">RX</text>
  </g>
</svg>
'''


def wrap_text_lines(text: str, width: int) -> list:
    lines = textwrap.wrap(" ".join((text or "").split()), width=width, break_long_words=False, break_on_hyphens=False)
    return lines or [""]


def render_hero_mobile(cfg: dict, snap: dict, p: dict) -> str:
    W = 480
    created_year = coding_since(cfg, snap, snap.get("profile", {}))
    role = (cfg.get("role") or "Engineer").upper()
    focus = (cfg.get("focus") or "").upper()
    tagline_lines = wrap_text_lines(cfg.get("tagline", ""), 34)[:2]

    pills = []
    px, py = 22.0, 280.0
    max_x = W - 22.0
    for label in cfg.get("hero_skills", []):
        w = len(label) * 7.55 + 28.0
        if px + w > max_x and px > 22.0:
            px, py = 22.0, py + 36.0
        pills.append(
            f'<rect x="{fmt(px)}" y="{fmt(py)}" width="{fmt(w)}" height="28" rx="14" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="1"/>'
            f'<text x="{fmt(px + w / 2)}" y="{fmt(py + 18.3)}" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="600" letter-spacing="1.0" fill="{p["muted"]}">{esc(label)}</text>'
        )
        px += w + 8.0
    pills_bottom = py + 28.0
    H = int(pills_bottom + 78)

    tag_lines = [
        f'<text x="22" y="{fmt(238 + i * 21)}" font-family="{SANS}" font-size="15.5" font-weight="400" fill="{p["text2"]}">{esc(line)}</text>'
        for i, line in enumerate(tagline_lines)
    ]

    chip_x, chip_y, chip_s = 412.0, 16.0, 44.0
    chip_pins = []
    for k in range(3):
        yy = chip_y + 11 + k * 11
        chip_pins.append(f'<rect x="{fmt(chip_x - 6)}" y="{fmt(yy - 1.25)}" width="6" height="2.5" fill="{p["pin"]}"/>')
        chip_pins.append(f'<rect x="{fmt(chip_x + chip_s)}" y="{fmt(yy - 1.25)}" width="6" height="2.5" fill="{p["pin"]}"/>')
        xx = chip_x + 11 + k * 11
        chip_pins.append(f'<rect x="{fmt(xx - 1.25)}" y="{fmt(chip_y - 6)}" width="2.5" height="6" fill="{p["pin"]}"/>')
        chip_pins.append(f'<rect x="{fmt(xx - 1.25)}" y="{fmt(chip_y + chip_s)}" width="2.5" height="6" fill="{p["pin"]}"/>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(cfg.get('name', ''))} - {esc(role)} / {esc(focus)}">
  <defs>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="16"/></clipPath>
    <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="1.3" cy="1.3" r="1.15" fill="{p["dots"]}" opacity="0.40"/>
    </pattern>
    <radialGradient id="halo" cx="50%" cy="50%" r="50%">
      <stop offset="0" stop-color="{p["green"]}" stop-opacity="0.20"/>
      <stop offset="1" stop-color="{p["green"]}" stop-opacity="0"/>
    </radialGradient>
    <style>
      .blink {{ animation: blink 2.2s ease-in-out infinite; }}
      @keyframes blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
      @media (prefers-reduced-motion: reduce) {{ .blink {{ animation: none; }} }}
    </style>
  </defs>

  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="{p["bg"]}"/>
    <rect width="{W}" height="{H}" fill="url(#dots)"/>
    <circle cx="436" cy="40" r="150" fill="url(#halo)"/>
  </g>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="15.25" fill="none" stroke="{p["line"]}" stroke-width="1.5"/>

  <circle class="blink" cx="24" cy="28" r="3.6" fill="{p["green"]}"/>
  <text x="36" y="32" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.4" fill="{p["muted"]}">{esc(cfg.get("username", ""))}<tspan fill="{p["dim"]}"> / README</tspan></text>

  <g>
    {"".join(chip_pins)}
    <rect x="{fmt(chip_x)}" y="{fmt(chip_y)}" width="{chip_s}" height="{chip_s}" rx="7" fill="{p["chip"]}" stroke="{p["chip_edge"]}" stroke-width="1.4"/>
    <circle cx="{fmt(chip_x + 8)}" cy="{fmt(chip_y + 8)}" r="1.7" fill="{p["green"]}"/>
    <text x="{fmt(chip_x + chip_s / 2)}" y="{fmt(chip_y + 30)}" text-anchor="middle" font-family="{SANS}" font-size="17" font-weight="800" letter-spacing="0.8" fill="{p["text"]}">AJ</text>
  </g>

  <text x="22" y="68" font-family="{MONO}" font-size="11.5" font-weight="700" letter-spacing="2" fill="{p["amber"]}">{esc(role)}</text>
  <text x="22" y="89" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.35" fill="{p["amber"]}">{esc(focus)}</text>

  <text x="20" y="154" font-family="{SANS}" font-size="50" font-weight="800" letter-spacing="0.4" fill="{p["text"]}">ALIREZA</text>
  <text x="20" y="207" font-family="{SANS}" font-size="50" font-weight="800" letter-spacing="0.4" fill="{p["text"]}">JAHANBAKHSHI</text>

  {"".join(tag_lines)}
  {"".join(pills)}

  <text x="22" y="{H - 24}" font-family="{MONO}" font-size="10.5" font-weight="500" letter-spacing="1.2" fill="{p["dim"]}">EST. {esc(created_year)}  ·  ENGINEERING</text>
  <text x="{W - 22}" y="{H - 24}" text-anchor="end" font-family="{MONO}" font-size="10" font-weight="500" letter-spacing="0.6" fill="{p["dim"]}">github.com/{esc(cfg.get("username", ""))}</text>
</svg>
'''


# --------------------------------------------------------------------------- #
# SVG: link pills
# --------------------------------------------------------------------------- #


def render_pill(label: str, icon: str, p: dict) -> str:
    W, H = 134, 40
    size, tracking = 11, 1.3
    text_w = mono_w(label, size, tracking)
    icon_w, gap = 16, 9
    start = (W - (icon_w + gap + text_w)) / 2
    if icon == "globe":
        mark = (
            f'<g transform="translate({fmt(start)},{fmt((H - 16) / 2)})" fill="none" stroke="{p["green"]}" stroke-width="1.5" stroke-linecap="round">'
            '<circle cx="8" cy="8" r="6.5"/><ellipse cx="8" cy="8" rx="3" ry="6.5"/><path d="M1.5 8h13"/></g>'
        )
    elif icon == "linkedin":
        mark = (
            f'<g transform="translate({fmt(start)},{fmt((H - 16) / 2)})">'
            f'<rect x="0.5" y="0.5" width="15" height="15" rx="3.5" fill="{p["green"]}"/>'
            f'<text x="8" y="11.6" text-anchor="middle" font-family="{SANS}" font-size="10.5" font-weight="800" fill="{p["bg"]}">in</text></g>'
        )
    else:
        mark = f'<g transform="translate({fmt(start)},{fmt((H - 16) / 2)})" fill="{p["green"]}"><path d="{ICON_GITHUB}"/></g>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="19.25" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="1.5"/>
  {mark}
  <text x="{fmt(start + icon_w + gap)}" y="25.3" font-family="{MONO}" font-size="{size}" font-weight="600" letter-spacing="{tracking}" fill="{p["text"]}">{esc(label)}</text>
</svg>
'''


# --------------------------------------------------------------------------- #
# SVG: telemetry strip
# --------------------------------------------------------------------------- #


def telemetry_cells(cfg: dict, snap: dict) -> list:
    profile = snap.get("profile", {})
    repos = snap.get("repos", [])
    own = [r for r in repos if r.get("name") != (profile.get("login") or "")]
    stars = sum(int(r.get("stargazers_count") or 0) for r in own)
    forks = sum(int(r.get("forks_count") or 0) for r in own)
    return [
        ("REPOSITORIES", f"{int(profile.get('public_repos') or len(own)):02d}"),
        ("STARS EARNED", str(stars)),
        ("FORKS", f"{forks:02d}"),
        ("FOLLOWERS", str(int(profile.get("followers") or 0))),
        ("CODING SINCE", coding_since(cfg, snap, profile)),
    ]


def render_telemetry(cfg: dict, snap: dict, p: dict) -> str:
    W, H = 1000, 146
    cells = telemetry_cells(cfg, snap)
    items = []
    for idx, (label, value) in enumerate(cells):
        x = 24 + idx * 190
        if idx:
            items.append(f'<line x1="{x - 16}" y1="58" x2="{x - 16}" y2="118" stroke="{p["line"]}" stroke-width="1"/>')
        items.append(
            f'<text x="{x}" y="72" font-family="{MONO}" font-size="9.5" font-weight="600" letter-spacing="1.5" fill="{p["muted"]}">{label}</text>'
            f'<text x="{x}" y="111" font-family="{MONO}" font-size="29" font-weight="700" letter-spacing="0.5" fill="{p["text"]}">{esc(value)}</text>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub telemetry: {esc(cells[1][1])} stars, {esc(cells[3][1])} followers, {esc(cells[0][1])} repositories">
  <defs>
    <style>
      .blink {{ animation: blink 2.2s ease-in-out infinite; }}
      @keyframes blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
      @media (prefers-reduced-motion: reduce) {{ .blink {{ animation: none; }} }}
    </style>
  </defs>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="15.25" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="1.5"/>
  <circle class="blink" cx="29" cy="31" r="3.6" fill="{p["green"]}"/>
  <text x="41" y="35" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="2" fill="{p["muted"]}">BENCH TELEMETRY</text>
  <text x="976" y="35" text-anchor="end" font-family="{MONO}" font-size="10" font-weight="500" letter-spacing="1.3" fill="{p["dim"]}">SNAPSHOT / GITHUB API</text>
  <line x1="24" y1="48" x2="{W - 24}" y2="48" stroke="{p["line"]}" stroke-width="1"/>
  {"".join(items)}
</svg>
'''


def render_telemetry_mobile(cfg: dict, snap: dict, p: dict) -> str:
    W, H = 430, 202
    cells = telemetry_cells(cfg, snap)
    items = []
    top = cells[:3]
    bottom = cells[3:5]
    for i, (label, value) in enumerate(top):
        x = (22, 156, 290)[i]
        if i:
            items.append(f'<line x1="{x - 14}" y1="56" x2="{x - 14}" y2="108" stroke="{p["line"]}" stroke-width="1"/>')
        items.append(
            f'<text x="{x}" y="68" font-family="{MONO}" font-size="10" font-weight="600" letter-spacing="1.1" fill="{p["muted"]}">{label}</text>'
            f'<text x="{x}" y="100" font-family="{MONO}" font-size="26" font-weight="700" letter-spacing="0.4" fill="{p["text"]}">{esc(value)}</text>'
        )
    items.append(f'<line x1="22" y1="118" x2="408" y2="118" stroke="{p["line"]}" stroke-width="1"/>')
    for i, (label, value) in enumerate(bottom):
        x = (22, 222)[i]
        if i:
            items.append(f'<line x1="{x - 14}" y1="130" x2="{x - 14}" y2="184" stroke="{p["line"]}" stroke-width="1"/>')
        items.append(
            f'<text x="{x}" y="142" font-family="{MONO}" font-size="10" font-weight="600" letter-spacing="1.1" fill="{p["muted"]}">{label}</text>'
            f'<text x="{x}" y="176" font-family="{MONO}" font-size="26" font-weight="700" letter-spacing="0.4" fill="{p["text"]}">{esc(value)}</text>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub telemetry: {esc(cells[1][1])} stars, {esc(cells[3][1])} followers, {esc(cells[0][1])} repositories">
  <defs>
    <style>
      .blink {{ animation: blink 2.2s ease-in-out infinite; }}
      @keyframes blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
      @media (prefers-reduced-motion: reduce) {{ .blink {{ animation: none; }} }}
    </style>
  </defs>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="15.25" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="1.5"/>
  <circle class="blink" cx="24" cy="27" r="3.4" fill="{p["green"]}"/>
  <text x="35" y="31" font-family="{MONO}" font-size="10.5" font-weight="700" letter-spacing="1.6" fill="{p["muted"]}">BENCH TELEMETRY</text>
  <text x="408" y="31" text-anchor="end" font-family="{MONO}" font-size="9.5" font-weight="500" letter-spacing="1" fill="{p["dim"]}">SNAPSHOT / GITHUB API</text>
  <line x1="22" y1="42" x2="408" y2="42" stroke="{p["line"]}" stroke-width="1"/>
  {"".join(items)}
</svg>
'''


# --------------------------------------------------------------------------- #
# SVG: mobile contribution circuit (compact PCB pad map for small screens)
# --------------------------------------------------------------------------- #


def circuit_palette(theme: str) -> dict:
    if theme == "dark":
        return {
            "board": "#141517", "edge": "#2a2d32", "silk": "#e6e6e3", "muted": "#8f9297",
            "hole": "#0a0b0d", "ring": "#b8963e", "pads": ["#1d1f23", "#6b5a28", "#9a7c30", "#c9a23c", "#f0cb66"],
        }
    return {
        "board": "#f5f4ef", "edge": "#d6d3c9", "silk": "#1e2022", "muted": "#6b6e72",
        "hole": "#d8d5cc", "ring": "#c59f3c", "pads": ["#e8e6df", "#a7c4b0", "#5f9c74", "#28764a", "#c99a2e"],
    }


def render_circuit_mobile(cfg: dict, snap: dict, theme: str) -> str:
    W, H = 430, 330
    c = circuit_palette(theme)
    weeks = (snap.get("contributions") or {}).get("weeks") or []
    stats = contribution_stats(weeks)
    n = max(len(weeks), 1)
    left, right = 20.0, 410.0
    step = (right - left) / n
    grid_top, row_h = 98.0, 20.5
    username = cfg.get("username") or snap.get("profile", {}).get("login", "")

    pads_lo, pads_hi = [], []
    for w, week in enumerate(weeks):
        for i, day in enumerate(week[:7]):
            cx = left + (w + 0.5) * step
            cy = grid_top + i * row_h
            count = int(day.get("count") or 0)
            level = max(0, min(4, int(day.get("level") or 0)))
            if count > 0 and level < 1:
                level = 1
            if level == 0:
                pads_lo.append(f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="1.25" fill="{c["hole"]}" stroke="{c["edge"]}" stroke-width="0.55"/>')
            elif level <= 2:
                s = 4.6 if level == 1 else 5.6
                pads_lo.append(f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{s}" height="{s}" rx="1" fill="{c["pads"][level]}"/>')
            else:
                r = 2.9 if level == 3 else 3.7
                pads_hi.append(f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{r}" fill="{c["pads"][level]}"/>')

    labels = []
    seen, last_x = set(), -999.0
    for w, week in enumerate(weeks):
        sunday = date.fromisoformat(week[0]["date"])
        key = (sunday.year, sunday.month)
        if key in seen:
            continue
        seen.add(key)
        x = left + w * step + 1.2
        if x - last_x < 25:
            continue
        labels.append(f'<text x="{fmt(x)}" y="82" font-family="{MONO}" font-size="9.5" font-weight="600" letter-spacing="0.4" fill="{c["muted"]}">{sunday.strftime("%b").upper()}</text>')
        last_x = x

    tiles = [
        ("ACTIVE DAYS", str(stats["active_days"])),
        ("CONTRIBUTIONS", str(stats["total"])),
        ("LONGEST STREAK", f"{stats['longest_streak']}d"),
    ]
    stats_svg = []
    for i, (label, value) in enumerate(tiles):
        x = (20, 150, 280)[i]
        if i:
            stats_svg.append(f'<line x1="{x - 12}" y1="262" x2="{x - 12}" y2="310" stroke="{c["edge"]}" stroke-width="1"/>')
        stats_svg.append(
            f'<text x="{x}" y="276" font-family="{MONO}" font-size="9.2" font-weight="600" letter-spacing="1" fill="{c["muted"]}">{label}</text>'
            f'<text x="{x}" y="304" font-family="{MONO}" font-size="23" font-weight="700" letter-spacing="0.4" fill="{c["silk"]}">{esc(value)}</text>'
        )

    hi_group = (
        f'<g filter="url(#mglow)">{"".join(pads_hi)}</g>' if theme == "dark" else f'<g>{"".join(pads_hi)}</g>'
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="PCB contribution graph for @{esc(username)}: {stats['total']} contributions across {stats['active_days']} active days">
  <defs>
    <filter id="mglow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="1.5" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="15.25" fill="{c["board"]}" stroke="{c["edge"]}" stroke-width="1.5"/>

  <text x="20" y="32" font-family="{MONO}" font-size="13" font-weight="700" letter-spacing="0.3" fill="{c["silk"]}">@{esc(username)}</text>
  <text x="410" y="32" text-anchor="end" font-family="{MONO}" font-size="10.5" font-weight="500" letter-spacing="0.6" fill="{c["muted"]}">{stats['total']} contributions</text>
  <text x="20" y="52" font-family="{MONO}" font-size="8.4" font-weight="600" letter-spacing="1.1" fill="{c["muted"]}">PUBLIC CONTRIBUTIONS · LAST 12 MONTHS</text>

  {"".join(labels)}
  {"".join(pads_lo)}
  {hi_group}

  <line x1="20" y1="248" x2="410" y2="248" stroke="{c["edge"]}" stroke-width="1"/>
  {"".join(stats_svg)}
</svg>
'''


# --------------------------------------------------------------------------- #
# Work index (pinned repos + extras) and row SVGs
# --------------------------------------------------------------------------- #


LANG_LABELS = {
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "jupyter notebook": "Python · Jupyter",
    "c++": "C++",
    "c": "C",
    "c#": "C#",
    "tex": "LaTeX",
    "dart": "Dart",
    "rust": "Rust",
    "python": "Python",
    "makefile": "Make",
    "html": "HTML / CSS",
    "css": "CSS",
    "shell": "Shell",
    "go": "Go",
    "kotlin": "Kotlin",
    "swift": "Swift",
}


def auto_meta(repo: dict) -> tuple:
    """Guess category, stack label and accent for a repo without config hints."""
    name = repo.get("name") or ""
    lang_raw = repo.get("language") or ""
    lang = lang_raw.lower()
    topics = [str(t).lower() for t in (repo.get("topics") or [])]
    desc = (repo.get("description") or "").lower()
    hay = " ".join([name.lower(), lang, " ".join(topics), desc])

    if any(k in hay for k in ("jupyter", "notebook", "machine learning", "deep learning", "neural", "llm", "openai", "data science", " ai ", "ai-", "-ai")):
        category, accent = "AI & Data", "violet"
    elif any(k in hay for k in ("latex", " xepersian", "resume", "curriculum", "typesetting", "documentation")):
        category, accent = "Docs", "amber"
    elif any(k in hay for k in ("altium", "kicad", "pcb", "schematic", "hardware", "circuit")):
        category, accent = "Hardware", "gold"
    elif any(k in hay for k in ("firmware", "avr", "atmega", "stm32", "esp32", "embedded", "microcontroller", "bare-metal", "rtos", "driver")):
        category, accent = "Firmware", "green"
    elif any(k in hay for k in ("website", "web app", "landing", "portfolio", "html", "css")):
        category, accent = "Web", "blue"
    elif any(k in hay for k in ("music", "player", "desktop app", "app", "studio", "editor")):
        category, accent = "Software", "blue"
    else:
        category, accent = "Software", "copper"

    lang_nice = LANG_LABELS.get(lang, lang_raw or "Code")
    stack = lang_nice
    if lang == "jupyter notebook":
        stack = "Python · Jupyter"
    return category, stack, accent


def resolve_work(cfg: dict, snap: dict) -> tuple:
    repos = {r.get("name"): r for r in snap.get("repos", []) if r.get("name") and r.get("name") != cfg.get("username")}
    entries = []
    used = set()

    pinned = cfg.get("pinned")
    if not pinned:
        # Auto mode: no hand-picked list -> top non-fork repos by stars, then recency.
        ordered = sorted(
            repos.values(),
            key=lambda r: (int(r.get("stargazers_count") or 0), r.get("pushed_at") or ""),
            reverse=True,
        )
        ordered = [r for r in ordered if not r.get("fork")] or ordered
        pinned = [{"repo": r["name"]} for r in ordered[:6]]

    for raw in pinned:
        if not isinstance(raw, dict):
            continue
        if raw.get("url") and not raw.get("repo"):
            # Manual entry: a website, product, talk, anything that is not a repo.
            title = raw.get("title") or raw.get("url")
            hay = f"{title} {raw.get('desc', '')} {raw.get('stack', '')}".lower()
            category = raw.get("category") or ("Website" if ("web" in hay or "site" in hay) else "Project")
            stack = raw.get("stack") or "Live"
            accent = raw.get("accent") if raw.get("accent") in ACCENTS else "blue"
            entries.append({
                "kind": "link",
                "title": title,
                "name": raw.get("name") or title,
                "url": raw.get("url"),
                "desc": raw.get("desc") or title,
                "category": category,
                "stack": stack,
                "tag": str(raw.get("tag") or f"{category} · {stack}").upper(),
                "accent": accent,
                "stars": None,
                "forks": None,
                "footer_left": raw.get("footer") or "LIVE SITE",
            })
            continue

        name = raw.get("repo")
        repo = repos.get(name)
        if not repo:
            print(f"warning: pinned repo '{name}' was not found in the public repositories; skipping", file=sys.stderr)
            continue
        if name in used:
            continue
        used.add(name)
        cat_auto, lang_auto, accent_auto = auto_meta(repo)
        category = raw.get("category") or cat_auto
        stack = raw.get("stack") or lang_auto
        accent = raw.get("accent") if raw.get("accent") in ACCENTS else accent_auto
        pushed = repo.get("pushed_at") or ""
        entries.append({
            "kind": "repo",
            "title": raw.get("title") or repo["name"],
            "name": repo["name"],
            "url": repo["html_url"],
            "desc": raw.get("desc") or repo.get("description") or "No description yet.",
            "category": category,
            "stack": stack,
            "tag": str(raw.get("tag") or f"{category} · {stack}").upper(),
            "accent": accent,
            "stars": int(repo.get("stargazers_count") or 0),
            "forks": int(repo.get("forks_count") or 0),
            "language": repo.get("language") or "",
            "pushed_at": pushed,
            "fork": bool(repo.get("fork")),
            "footer_left": f"UPDATED {pushed[:7].replace('-', '.')}" if len(pushed) >= 7 else "UPDATED",
        })
    for idx, entry in enumerate(entries, start=1):
        entry["slug"] = f"{idx:02d}-{slugify(entry['title'])}"
    unpinned = sorted(
        (r for n, r in repos.items() if n not in used),
        key=lambda r: (int(r.get("stargazers_count") or 0), r.get("pushed_at") or ""),
        reverse=True,
    )
    return entries, unpinned


def wrap_blurb(text: str, width: int = 56) -> list:
    lines = textwrap.wrap(" ".join((text or "").split()), width=width, break_long_words=False, break_on_hyphens=False)
    if len(lines) <= 2:
        return lines
    second = lines[1].rstrip(" .,;:-—-")
    if len(second) >= width - 1:
        second = second[: width - 2].rstrip(" .,;:-—-")
    return [lines[0], second + "…"]


def render_card(entry: dict, index: int, p: dict) -> str:
    W, H = 430, 172
    accent = p.get(entry.get("accent", "green"), p["green"])
    title = entry["title"]
    lines = wrap_blurb(entry["desc"], 54)
    tag = entry["tag"]

    meta = []
    if entry["kind"] == "repo":
        stars = entry.get("stars") or 0
        forks = entry.get("forks") or 0
        fs_small = 10.5
        fork_text_x = 406.0
        fork_icon_x = fork_text_x - mono_w(str(forks), fs_small, 0.8) - 15.5
        star_text_x = fork_icon_x - 8 - 13.5
        star_icon_x = star_text_x - mono_w(str(stars), fs_small, 0.8) - 15.5
        meta.append(
            f'<g transform="translate({fmt(star_icon_x)},33)" fill="{p["muted"]}"><path d="{ICON_STAR}"/></g>'
            f'<text x="{fmt(star_text_x)}" y="43" text-anchor="end" font-family="{MONO}" font-size="{fs_small}" font-weight="600" letter-spacing="0.8" fill="{p["muted"]}">{stars}</text>'
            f'<g transform="translate({fmt(fork_icon_x)},33)" fill="{p["muted"]}"><path d="{ICON_FORK}"/></g>'
            f'<text x="{fmt(fork_text_x)}" y="43" text-anchor="end" font-family="{MONO}" font-size="{fs_small}" font-weight="600" letter-spacing="0.8" fill="{p["muted"]}">{forks}</text>'
        )
        action = "OPEN →"
    else:
        meta.append(
            f'<text x="406" y="43" text-anchor="end" font-family="{MONO}" font-size="9.5" font-weight="600" letter-spacing="1.2" fill="{p["dim"]}">EXTERNAL</text>'
        )
        action = "VISIT →"

    desc = []
    for i, line in enumerate(lines[:2]):
        desc.append(
            f'<text x="22" y="{108 + i * 19}" font-family="{SANS}" font-size="14" font-weight="400" fill="{p["muted"]}">{esc(line)}</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)} - {esc(entry["category"])}, {esc(entry["stack"])}">
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="15.25" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="1.5"/>

  <path d="M 22 22 V 15 H 29" fill="none" stroke="{accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M 408 22 V 15 H 401" fill="none" stroke="{p["line2"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>

  <text x="22" y="43" font-family="{MONO}" font-size="10" font-weight="600" letter-spacing="1.2" fill="{p["dim"]}">{index:02d}</text>
  <circle cx="58" cy="39.5" r="3" fill="{accent}"/>
  <text x="68" y="43" font-family="{MONO}" font-size="10.8" font-weight="700" letter-spacing="1.2" fill="{accent}">{esc(tag)}</text>
  {"".join(meta)}

  <text x="22" y="85" font-family="{MONO}" font-size="18.6" font-weight="700" letter-spacing="-0.2" fill="{p["text"]}">{esc(title)}</text>

  {"".join(desc)}

  <line x1="22" y1="140" x2="408" y2="140" stroke="{p["line"]}" stroke-width="1"/>
  <text x="22" y="159" font-family="{MONO}" font-size="9.8" font-weight="600" letter-spacing="1.2" fill="{p["dim"]}">{esc(entry["footer_left"])}</text>
  <text x="408" y="159" text-anchor="end" font-family="{MONO}" font-size="9.8" font-weight="700" letter-spacing="1.2" fill="{accent}">{action}</text>
</svg>
'''


def asset_base(cfg: dict) -> str:
    """Public base URL for README assets.

    GitHub Pages (github.io) is used instead of raw.githubusercontent.com, which
    intermittently answers 503 "Backend.max_conn reached" under image bursts.
    """
    base = cfg.get("asset_base") or cfg.get("raw_base")
    if base:
        return base.rstrip("/")
    user = cfg.get("username", "")
    return f"https://{user.lower()}.github.io/{user}"


def render_work_section(entries: list, base: str) -> str:
    blocks = [WORK_START]
    for start in range(0, len(entries), 2):
        pair = entries[start:start + 2]
        anchors = []
        for entry in pair:
            slug = entry["slug"]
            alt = f"{entry['title']} — {entry['category']}, {entry['stack']}"
            anchors.append(
                f'  <a href="{esc_html(entry["url"])}"><picture>'
                f'<source media="(prefers-color-scheme: dark)" srcset="{base}/assets/work/{slug}-dark.svg">'
                f'<source media="(prefers-color-scheme: light)" srcset="{base}/assets/work/{slug}-light.svg">'
                f'<img src="{base}/assets/work/{slug}-dark.svg" width="392" alt="{esc_html(alt)}"></picture></a>'
            )
        blocks.append('<p align="center">\n' + "\n".join(anchors) + '\n</p>')
    blocks.append(WORK_END)
    return "\n\n".join(blocks) + "\n"


def update_readme_section(readme_text: str, section: str) -> str:
    if WORK_START not in readme_text or WORK_END not in readme_text:
        raise SystemExit(f"README.md must contain {WORK_START} and {WORK_END} markers.")
    pre = readme_text[: readme_text.index(WORK_START)]
    post = readme_text[readme_text.index(WORK_END) + len(WORK_END):].lstrip("\n")
    return pre + section + ("\n" + post if post else "")


# --------------------------------------------------------------------------- #
# Build & write
# --------------------------------------------------------------------------- #


def build(cfg: dict, snap: dict, dry_run: bool = False) -> list:
    outputs = {}

    for theme in ("dark", "light"):
        p = palette(theme)
        outputs[Path(f"assets/hero-{theme}.svg")] = render_hero(cfg, snap, p)
        outputs[Path(f"assets/hero-mobile-{theme}.svg")] = render_hero_mobile(cfg, snap, p)
        outputs[Path(f"assets/telemetry-{theme}.svg")] = render_telemetry(cfg, snap, p)
        outputs[Path(f"assets/telemetry-mobile-{theme}.svg")] = render_telemetry_mobile(cfg, snap, p)
        outputs[Path(f"assets/circuit-mobile-{theme}.svg")] = render_circuit_mobile(cfg, snap, theme)
        for slug, label, icon in (("website", "WEBSITE", "globe"), ("linkedin", "LINKEDIN", "linkedin"), ("github", "GITHUB", "github")):
            outputs[Path(f"assets/links/{slug}-{theme}.svg")] = render_pill(label, icon, p)

    entries, unpinned = resolve_work(cfg, snap)
    for theme in ("dark", "light"):
        p = palette(theme)
        for idx, entry in enumerate(entries, start=1):
            outputs[Path(f"assets/work/{entry['slug']}-{theme}.svg")] = render_card(entry, idx, p)

    changed = []

    def apply(rel: str, content: str) -> None:
        nonlocal changed
        path = ROOT / rel
        if path.exists() and path.read_text(encoding="utf-8") == content:
            return
        changed.append(rel)
        if not dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)

    for path, content in outputs.items():
        apply(str(path).replace("\\", "/"), content)

    # Remove row SVGs that no longer match the pinned list.
    expected_names = {path.name for path in outputs if path.parent == Path("assets/work")}
    if WORK_DIR.exists():
        for stale in sorted(WORK_DIR.glob("*.svg")):
            if stale.name not in expected_names:
                changed.append(str(stale.relative_to(ROOT)).replace("\\", "/") + " (removed)")
                if not dry_run:
                    stale.unlink()

    # README "Selected work" section is generated; everything else is hand-edited.
    if README_PATH.exists():
        section = render_work_section(entries, asset_base(cfg))
        new_readme = update_readme_section(README_PATH.read_text(encoding="utf-8"), section)
        apply("README.md", new_readme)

    snap_text = json.dumps(snap, ensure_ascii=False, indent=1) + "\n"
    apply("data/snapshot.json", snap_text)
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description="Render SVG assets for the GitHub profile README.")
    parser.add_argument("--offline", action="store_true", help="rebuild from data/snapshot.json without network access")
    parser.add_argument("--check", action="store_true", help="exit 1 if the committed assets are stale (writes nothing)")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    username = cfg.get("username", "")
    snap = collect(username, offline=args.offline)

    if args.check:
        changed = build(cfg, snap, dry_run=True)
        if changed:
            print("out of date:")
            for path in changed:
                print(f"  - {path}")
            return 1
        print("assets are up to date")
        return 0

    changed = build(cfg, snap)
    entries, unpinned = resolve_work(cfg, snap)
    print(
        f"profile: {snap['profile'].get('login')} | repos: {len(snap.get('repos', []))} | "
        f"pinned cards: {len(entries)} | auto repos: {len(unpinned)}"
    )
    if changed:
        print("updated:")
        for path in changed:
            print(f"  - {path}")
    else:
        print("assets already up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
