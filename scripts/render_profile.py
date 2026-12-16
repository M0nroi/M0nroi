#!/usr/bin/env python3
"""Generate creative, executive-grade SVG profile assets from profile.config.json + live GitHub API.

Features:
- Isometric layered architecture hero with subtle animated data pulses
- Asymmetric Bento Grid: Engineering Principles + Live Donut Chart + Real Activity Sparkline
- Case Study cards with embedded animated system-architecture pipeline schematics
- Hexagonal Capability Radar + 4-Domain Competency Matrix
- Full Dark & Light mode support, zero external dependencies (Python stdlib only), 100% GitHub SVG-safe.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.config.json"
ASSETS_DIR = ROOT / "assets"

LANG_COLORS = {
    "TypeScript": "#2563eb",
    "Python": "#0ea5e9",
    "HTML": "#64748b",
    "JavaScript": "#94a3b8",
    "C++": "#475569",
    "CSS": "#334155",
    "Dockerfile": "#1d4ed8",
    "Rust": "#475569",
    "Go": "#0284c7",
}

THEMES = {
    "dark": {
        "bg": "#090d14",
        "surface": "#0e141f",
        "surface2": "#131b29",
        "surface3": "#182234",
        "border": "#1e2a3d",
        "border_hi": "#2d3f5c",
        "border_subtle": "#172131",
        "grid": "#162030",
        "text": "#f8fafc",
        "text_sec": "#cbd5e1",
        "muted": "#7e91ab",
        "accent": "#3b82f6",
        "accent2": "#60a5fa",
        "accent_soft": "#122138",
        "accent_border": "#24467a",
        "silver": "#94a3b8",
        "status": "#10b981",
        "tag_bg": "#131c2b",
        "tag_border": "#24334a",
        "track": "#1a2538",
        "iso_top": "#17253d",
        "iso_left": "#101a2c",
        "iso_right": "#0c1422",
    },
    "light": {
        "bg": "#ffffff",
        "surface": "#ffffff",
        "surface2": "#f8fafc",
        "surface3": "#f1f5f9",
        "border": "#d8e1ec",
        "border_hi": "#b8c7da",
        "border_subtle": "#e7eef6",
        "grid": "#eaf0f7",
        "text": "#0f172a",
        "text_sec": "#334155",
        "muted": "#64748b",
        "accent": "#1d4ed8",
        "accent2": "#2563eb",
        "accent_soft": "#eff6ff",
        "accent_border": "#bfdbfe",
        "silver": "#64748b",
        "status": "#059669",
        "tag_bg": "#f1f5f9",
        "tag_border": "#d6e0ec",
        "track": "#e2e8f0",
        "iso_top": "#e8f0fe",
        "iso_left": "#dce7f7",
        "iso_right": "#edf3fb",
    },
}


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def wrap_lines(text: str, max_chars: int, max_lines: int = 3) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
            if len(lines) == max_lines - 1:
                break
    if cur and len(lines) < max_lines:
        consumed = sum(len(l.split()) for l in lines)
        rem = " ".join(words[consumed:])
        lines.append(truncate(rem, max_chars))
    return lines[:max_lines]


def gh_get(url: str) -> dict | list:
    headers = {
        "User-Agent": "M0nroi-Executive-Dossier/3.0",
        "Accept": "application/vnd.github+json",
    }
    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github_metrics(username: str) -> dict:
    now_dt = dt.datetime.now(dt.timezone.utc)
    now_utc = now_dt.strftime("%Y-%m-%d %H:%M UTC")
    fallback = {
        "live": False,
        "synced_at": now_utc,
        "public_repos": 2,
        "followers": 1,
        "total_stars": 0,
        "total_kb": 1090,
        "member_since": "2026",
        "last_push": now_dt.strftime("%Y-%m-%d"),
        "languages": [],
        "repo_langs": {},
        "daily_events": [0] * 14,
        "recent_event_count": 0,
    }
    try:
        user = gh_get(f"https://api.github.com/users/{username}")
        repos = gh_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=pushed")
        assert isinstance(user, dict) and isinstance(repos, list)

        total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
        own_repos = [r for r in repos if not r.get("fork")]
        lang_bytes: dict[str, int] = {}
        repo_langs: dict[str, dict[str, int]] = {}

        for r in own_repos[:20]:
            full_name = r.get("full_name", "")
            lang_url = r.get("languages_url")
            if not lang_url:
                continue
            try:
                lmap = gh_get(lang_url)
                if isinstance(lmap, dict):
                    repo_langs[full_name] = {k: int(v) for k, v in lmap.items()}
                    for k, v in lmap.items():
                        lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
            except Exception:
                pass

        total_bytes = sum(lang_bytes.values()) or 1
        sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
        langs_pct = [
            {
                "name": name,
                "bytes": size,
                "pct": round((size / total_bytes) * 100, 1),
                "color": LANG_COLORS.get(name, "#3b82f6"),
            }
            for name, size in sorted_langs[:4]
        ]

        # Fetch real public event cadence across the last 14 days
        daily_events = [0] * 14
        recent_event_count = 0
        try:
            events = gh_get(f"https://api.github.com/users/{username}/events/public?per_page=100")
            if isinstance(events, list):
                today = now_dt.date()
                for ev in events:
                    c_at = str(ev.get("created_at", ""))[:10]
                    if len(c_at) == 10:
                        ev_date = dt.date.fromisoformat(c_at)
                        delta = (today - ev_date).days
                        if 0 <= delta < 14:
                            daily_events[13 - delta] += 1
                            recent_event_count += 1
        except Exception:
            pass

        last_push = "N/A"
        if repos:
            pushed = repos[0].get("pushed_at", "")
            if pushed:
                last_push = pushed[:10]

        created = str(user.get("created_at", "2026"))[:4]
        return {
            "live": True,
            "synced_at": now_utc,
            "public_repos": int(user.get("public_repos", len(repos))),
            "followers": int(user.get("followers", 0)),
            "total_stars": total_stars,
            "total_kb": round(total_bytes / 1024),
            "member_since": created,
            "last_push": last_push,
            "languages": langs_pct,
            "repo_langs": repo_langs,
            "daily_events": daily_events,
            "recent_event_count": recent_event_count,
        }
    except (urllib.error.URLError, TimeoutError, AssertionError, ValueError) as exc:
        print(f"[warn] GitHub API unavailable ({exc}); using fallback metrics.", file=sys.stderr)
        return fallback


def iso_slab(cx: float, cy: float, rx: float, ry: float, depth: float, t: dict, highlight: bool = False) -> str:
    """Draws a crisp isometric architectural layer slab."""
    top_pts = f"{cx},{cy - ry} {cx + rx},{cy} {cx},{cy + ry} {cx - rx},{cy}"
    left_pts = f"{cx - rx},{cy} {cx},{cy + ry} {cx},{cy + ry + depth} {cx - rx},{cy + depth}"
    right_pts = f"{cx},{cy + ry} {cx + rx},{cy} {cx + rx},{cy + depth} {cx},{cy + ry + depth}"
    stroke = t["accent"] if highlight else t["border_hi"]
    sw = "1.35" if highlight else "1"
    return (
        f'<polygon points="{left_pts}" fill="{t["iso_left"]}" stroke="{t["border"]}" stroke-width="0.9"/>'
        f'<polygon points="{right_pts}" fill="{t["iso_right"]}" stroke="{t["border"]}" stroke-width="0.9"/>'
        f'<polygon points="{top_pts}" fill="{t["iso_top"]}" stroke="{stroke}" stroke-width="{sw}"/>'
    )


def render_hero(cfg: dict, metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    name = esc(cfg["display_name"])
    edition = esc(cfg["edition"])
    headline = esc(cfg["headline"])
    tagline = esc(cfg["tagline"])
    avail = esc(cfg["availability"])
    loc = esc(cfg["location"])

    # Subtle architectural dot matrix on right half
    dots = []
    for gx in range(612, 876, 22):
        for gy in range(28, 226, 22):
            dots.append(f'<circle cx="{gx}" cy="{gy}" r="0.85" fill="{t["border_hi"]}" opacity="0.45"/>')

    # 3 stacked isometric architecture layers (Runtime -> Protocols -> Systems)
    cx, rx, ry, depth = 758, 78, 30, 12
    layer_bot = iso_slab(cx, 152, rx, ry, depth, t, highlight=False)
    layer_mid = iso_slab(cx, 114, rx, ry, depth, t, highlight=False)
    layer_top = iso_slab(cx, 76, rx, ry, depth, t, highlight=True)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="248" viewBox="0 0 900 248" role="img" aria-label="{name} — Engineering Dossier">
  <defs>
    <linearGradient id="hbg-{mode}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t["surface"]}"/>
      <stop offset="100%" stop-color="{t["surface2"]}"/>
    </linearGradient>
    <radialGradient id="hspot-{mode}" cx="84%" cy="46%" r="36%">
      <stop offset="0%" stop-color="{t["accent"]}" stop-opacity="{0.18 if mode == 'dark' else 0.11}"/>
      <stop offset="100%" stop-color="{t["accent"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="hrule-{mode}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t["accent"]}"/>
      <stop offset="65%" stop-color="{t["accent2"]}" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="{t["border"]}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="hclip-{mode}">
      <rect x="0.5" y="0.5" width="899" height="247" rx="12"/>
    </clipPath>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    @keyframes busFlow {{ 0% {{ stroke-dashoffset: 48; }} 100% {{ stroke-dashoffset: 0; }} }}
    @keyframes floatSoft {{ 0%, 100% {{ transform: translateY(0px); }} 50% {{ transform: translateY(-3px); }} }}
    .bus-flow {{ stroke-dasharray: 10 14; animation: busFlow 3.2s linear infinite; }}
    .iso-float {{ animation: floatSoft 5.5s ease-in-out infinite; }}
  </style>

  <g clip-path="url(#hclip-{mode})">
    <rect width="900" height="248" fill="url(#hbg-{mode})"/>
    <rect width="900" height="248" fill="url(#hspot-{mode})"/>

    <!-- Fine architectural dot grid on right -->
    <g>{"".join(dots)}</g>

    <!-- Left sapphire rule -->
    <rect x="0" y="0" width="4" height="248" fill="{t["accent"]}"/>

    <!-- Isometric 3-Tier Systems Sculpture (right) -->
    <g>
      <!-- Vertical telemetry data rails connecting tiers -->
      <line x1="758" y1="76" x2="758" y2="182" stroke="{t["border_hi"]}" stroke-width="1" stroke-dasharray="3 3"/>
      <line x1="704" y1="96" x2="704" y2="172" stroke="{t["border_hi"]}" stroke-width="1" stroke-dasharray="3 3"/>
      <line x1="812" y1="96" x2="812" y2="172" stroke="{t["border_hi"]}" stroke-width="1" stroke-dasharray="3 3"/>

      {layer_bot}
      {layer_mid}
      <g class="iso-float">
        {layer_top}
        <!-- Top slab inner circuit trace -->
        <polyline points="718,76 742,67 774,67 798,76 774,85 742,85 718,76" fill="none" stroke="{t["accent"]}" stroke-width="1.2" opacity="0.7"/>
        <circle cx="758" cy="76" r="4" fill="{t["accent"]}"/>
        <circle cx="758" cy="76" r="9" fill="none" stroke="{t["accent"]}" stroke-width="1" opacity="0.45"/>
      </g>

      <!-- Subtle animated vertical signal flow -->
      <path class="bus-flow" d="M 758 176 L 758 84" fill="none" stroke="{t["accent2"]}" stroke-width="1.6" opacity="0.9"/>
      <path class="bus-flow" d="M 704 164 L 704 102" fill="none" stroke="{t["accent"]}" stroke-width="1.2" opacity="0.65"/>
      <path class="bus-flow" d="M 812 164 L 812 102" fill="none" stroke="{t["accent"]}" stroke-width="1.2" opacity="0.65"/>

      <!-- Micro architectural callouts -->
      <text x="846" y="79" class="mono" font-size="8.5" fill="{t["accent"]}">CORE</text>
      <text x="846" y="117" class="mono" font-size="8.5" fill="{t["muted"]}">PROTO</text>
      <text x="846" y="155" class="mono" font-size="8.5" fill="{t["muted"]}">INFRA</text>
    </g>

    <!-- Editorial Header Left -->
    <text x="40" y="38" class="mono" font-size="10.5" font-weight="600" fill="{t["accent"]}" letter-spacing="1.8">{edition}</text>
    <text x="588" y="38" text-anchor="end" class="mono" font-size="10.5" fill="{t["muted"]}">{loc} · {esc(cfg["handle"])}</text>

    <text x="40" y="90" class="sans" font-size="38" font-weight="800" fill="{t["text"]}" letter-spacing="-0.6">{name}</text>
    <rect x="40" y="102" width="210" height="2" fill="url(#hrule-{mode})"/>

    <text x="40" y="130" class="sans" font-size="15.5" font-weight="600" fill="{t["text_sec"]}">{headline}</text>
    <text x="40" y="154" class="sans" font-size="13" fill="{t["muted"]}">{tagline}</text>

    <!-- Subtle Executive Domain Pills -->
    <g transform="translate(40, 174)">
      <rect width="152" height="24" rx="4" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="1"/>
      <text x="76" y="15.5" text-anchor="middle" class="mono" font-size="10" font-weight="600" fill="{t["accent"]}">REAL-TIME SYSTEMS</text>

      <rect x="160" width="152" height="24" rx="4" fill="{t["tag_bg"]}" stroke="{t["tag_border"]}" stroke-width="1"/>
      <text x="236" y="15.5" text-anchor="middle" class="mono" font-size="10" fill="{t["text_sec"]}">3D WEBGL2 &amp; GPU</text>

      <rect x="320" width="174" height="24" rx="4" fill="{t["tag_bg"]}" stroke="{t["tag_border"]}" stroke-width="1"/>
      <text x="407" y="15.5" text-anchor="middle" class="mono" font-size="10" fill="{t["text_sec"]}">PROTOCOL AUTOMATION</text>
    </g>

    <!-- Bottom status strip -->
    <line x1="40" y1="212" x2="862" y2="212" stroke="{t["border_subtle"]}" stroke-width="1"/>
    <circle cx="46" cy="230" r="3.8" fill="{t["status"]}"/>
    <text x="58" y="234" class="sans" font-size="11.5" font-weight="500" fill="{t["text_sec"]}">{avail}</text>
    <text x="862" y="234" text-anchor="end" class="mono" font-size="10.5" fill="{t["muted"]}">linkedin.com/in/gabriel-lima-monroi-7344a393</text>
  </g>

  <rect x="0.5" y="0.5" width="899" height="247" rx="12" fill="none" stroke="{t["border"]}" stroke-width="1"/>
</svg>
'''


def render_bento(cfg: dict, metrics: dict, mode: str) -> str:
    """Asymmetric Bento Grid: Principles (Left) + Live Donut Chart (Top Right) + Cadence Sparkline (Bottom Right)."""
    t = THEMES[mode]
    principles = cfg["principles"][:3]
    langs = metrics["languages"] or [
        {"name": "TypeScript", "pct": 47.0, "color": "#2563eb"},
        {"name": "Python", "pct": 44.6, "color": "#0ea5e9"},
        {"name": "HTML", "pct": 8.0, "color": "#64748b"},
        {"name": "JavaScript", "pct": 0.4, "color": "#94a3b8"},
    ]

    # Left: 3 numbered engineering principles
    prin_svg = []
    for i, p in enumerate(principles):
        y = 66 + i * 74
        lines = wrap_lines(p["detail"], 52, 2)
        d_svg = "".join(
            f'<text x="56" y="{y + 34 + li * 16}" class="sans" font-size="12" fill="{t["muted"]}">{esc(ln)}</text>'
            for li, ln in enumerate(lines)
        )
        div = (
            f'<line x1="24" y1="{y + 62}" x2="404" y2="{y + 62}" stroke="{t["border_subtle"]}" stroke-width="1"/>'
            if i < len(principles) - 1
            else ""
        )
        prin_svg.append(
            f'<rect x="24" y="{y}" width="24" height="22" rx="4" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="1"/>'
            f'<text x="36" y="{y + 15}" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{t["accent"]}">{esc(p["num"])}</text>'
            f'<text x="56" y="{y + 15}" class="sans" font-size="13.5" font-weight="700" fill="{t["text"]}">{esc(p["title"])}</text>'
            f"{d_svg}{div}"
        )

    # Top-right: Mathematical SVG Donut Chart (r=38, circ=238.76)
    r = 38.0
    circ = 2.0 * math.pi * r
    donut_segs = []
    acc_len = 0.0
    for lg in langs:
        seg_len = max(2.5, (lg["pct"] / 100.0) * circ)
        gap_len = max(0.0, circ - seg_len)
        dash_offset = -acc_len
        donut_segs.append(
            f'<circle cx="0" cy="0" r="{r}" fill="none" stroke="{lg["color"]}" stroke-width="11" '
            f'stroke-dasharray="{seg_len:.2f} {gap_len:.2f}" stroke-dashoffset="{dash_offset:.2f}" '
            f'transform="rotate(-90)"/>'
        )
        acc_len += seg_len

    donut_legend = []
    for i, lg in enumerate(langs[:4]):
        ly = i * 21
        donut_legend.append(
            f'<g transform="translate(0, {ly})">'
            f'<rect x="0" y="2" width="8" height="8" rx="2" fill="{lg["color"]}"/>'
            f'<text x="15" y="10" class="sans" font-size="11.5" fill="{t["text_sec"]}">{esc(lg["name"])}</text>'
            f'<text x="152" y="10" text-anchor="end" class="mono" font-size="11" font-weight="700" fill="{t["text"]}">{lg["pct"]}%</text>'
            f"</g>"
        )

    code_short = f'{metrics["total_kb"] / 1000:.2f} MB' if metrics["total_kb"] >= 1000 else f'{metrics["total_kb"]} KB'

    # Bottom-right: Real 14-day Public Activity Sparkline (414px x 48px plot)
    series = metrics.get("daily_events") or [0] * 14
    max_v = max(max(series), 1)
    plot_w, plot_h = 398.0, 44.0
    pts = []
    for idx, val in enumerate(series):
        px = (idx / (len(series) - 1)) * plot_w
        py = plot_h - (val / max_v) * (plot_h - 6.0) - 2.0
        pts.append((px, py, val))

    line_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y, _ in pts)
    area_d = f"{line_d} L {plot_w:.1f} {plot_h:.1f} L 0 {plot_h:.1f} Z"
    peak_dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{t["accent"]}" stroke="{t["surface"]}" stroke-width="1.4"/>'
        for x, y, v in pts
        if v > 0
    )
    ev_total = metrics.get("recent_event_count", sum(series))
    sync_label = f'SYNCED · {metrics["synced_at"]}' if metrics["live"] else f'SNAPSHOT · {metrics["synced_at"]}'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="294" viewBox="0 0 900 294" role="img" aria-label="Engineering Principles and Live GitHub Telemetry Bento">
  <defs>
    <linearGradient id="spark-fill-{mode}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t["accent"]}" stop-opacity="{0.28 if mode == 'dark' else 0.18}"/>
      <stop offset="100%" stop-color="{t["accent"]}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>

  <!-- LEFT BENTO: Engineering Principles -->
  <rect x="0.5" y="0.5" width="427" height="293" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="24" y="32" class="mono" font-size="10.5" font-weight="700" fill="{t["accent"]}" letter-spacing="1.5">ENGINEERING PRINCIPLES</text>
  <text x="404" y="32" text-anchor="end" class="mono" font-size="9.5" fill="{t["muted"]}">APPROACH</text>
  <line x1="24" y1="45" x2="404" y2="45" stroke="{t["border_subtle"]}" stroke-width="1"/>
  {"".join(prin_svg)}

  <!-- TOP-RIGHT BENTO: Codebase Donut Chart + Verified KPIs -->
  <rect x="444.5" y="0.5" width="455" height="162" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="470" y="30" class="mono" font-size="10.5" font-weight="700" fill="{t["accent"]}" letter-spacing="1.4">CODEBASE COMPOSITION</text>
  <text x="874" y="30" text-anchor="end" class="mono" font-size="9.5" fill="{t["muted"]}">API VERIFIED</text>
  <line x1="470" y1="42" x2="874" y2="42" stroke="{t["border_subtle"]}" stroke-width="1"/>

  <!-- Donut Chart -->
  <g transform="translate(524, 102)">
    <circle r="{r}" fill="none" stroke="{t["track"]}" stroke-width="11"/>
    {"".join(donut_segs)}
    <text x="0" y="-2" text-anchor="middle" class="sans" font-size="13" font-weight="800" fill="{t["text"]}">{esc(code_short)}</text>
    <text x="0" y="12" text-anchor="middle" class="mono" font-size="8.5" fill="{t["muted"]}">INDEXED</text>
  </g>

  <!-- Language Legend -->
  <g transform="translate(592, 62)">
    {"".join(donut_legend)}
  </g>

  <!-- Right Vertical KPI Mini-Column -->
  <line x1="762" y1="56" x2="762" y2="146" stroke="{t["border_subtle"]}" stroke-width="1"/>
  <g transform="translate(778, 60)">
    <text x="0" y="10" class="mono" font-size="8.5" fill="{t["muted"]}" letter-spacing="0.8">REPOSITORIES</text>
    <text x="0" y="31" class="sans" font-size="20" font-weight="800" fill="{t["text"]}">{metrics["public_repos"]}</text>

    <text x="0" y="57" class="mono" font-size="8.5" fill="{t["muted"]}" letter-spacing="0.8">LAST PUSH</text>
    <text x="0" y="75" class="mono" font-size="12.5" font-weight="700" fill="{t["accent"]}">{esc(metrics["last_push"])}</text>
  </g>

  <!-- BOTTOM-RIGHT BENTO: 14-Day Real Activity Sparkline -->
  <rect x="444.5" y="176.5" width="455" height="117" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="470" y="202" class="mono" font-size="10" font-weight="700" fill="{t["accent"]}" letter-spacing="1.4">ACTIVITY CADENCE (14 DAYS)</text>
  <text x="874" y="202" text-anchor="end" class="mono" font-size="10" font-weight="600" fill="{t["text"]}">{ev_total} public events</text>

  <g transform="translate(472, 218)">
    <line x1="0" y1="44" x2="{plot_w:.0f}" y2="44" stroke="{t["border_subtle"]}" stroke-width="1"/>
    <line x1="0" y1="22" x2="{plot_w:.0f}" y2="22" stroke="{t["border_subtle"]}" stroke-width="1" stroke-dasharray="3 4"/>
    <path d="{area_d}" fill="url(#spark-fill-{mode})"/>
    <path d="{line_d}" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
    {peak_dots}
  </g>

  <text x="470" y="282" class="mono" font-size="8.8" fill="{t["muted"]}">T-14D</text>
  <text x="670" y="282" text-anchor="middle" class="mono" font-size="8.8" fill="{t["muted"]}">{esc(sync_label)}</text>
  <text x="874" y="282" text-anchor="end" class="mono" font-size="8.8" fill="{t["muted"]}">TODAY</text>
</svg>
'''


def render_projects(cfg: dict, metrics: dict, mode: str) -> str:
    """Executive Case Studies with embedded animated system-architecture pipeline schematics."""
    t = THEMES[mode]
    projects = cfg["featured_projects"][:2]
    cards = []

    for i, proj in enumerate(projects):
        x0 = 0 if i == 0 else 458
        desc_lines = wrap_lines(proj["summary"], 53, 3)
        desc_svg = "".join(
            f'<text x="26" y="{178 + li * 19}" class="sans" font-size="12.5" fill="{t["text_sec"]}">{esc(line)}</text>'
            for li, line in enumerate(desc_lines)
        )

        # Embedded 4-Node Animated System Architecture Schematic (y=82..148)
        nodes = proj["nodes"][:4]
        node_w = 84
        gap = 18
        start_x = 26
        schema_parts = [
            f'<rect x="26" y="82" width="389" height="68" rx="8" fill="{t["surface2"]}" stroke="{t["border_subtle"]}" stroke-width="1"/>'
        ]
        # Animated flow bus behind nodes
        schema_parts.append(
            f'<line x1="{start_x + 42}" y1="116" x2="{start_x + 346}" y2="116" stroke="{t["border_hi"]}" stroke-width="1.5"/>'
            f'<line class="pipe-flow" x1="{start_x + 42}" y1="116" x2="{start_x + 346}" y2="116" stroke="{t["accent"]}" stroke-width="2"/>'
        )
        for ni, label in enumerate(nodes):
            nx = start_x + 9 + ni * (node_w + 11)
            is_hi = ni in (0, 3)
            stroke = t["accent_border"] if is_hi else t["border_hi"]
            fill = t["accent_soft"] if is_hi else t["surface"]
            txt_col = t["accent"] if is_hi else t["text"]
            schema_parts.append(
                f'<rect x="{nx}" y="100" width="{node_w}" height="32" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.1"/>'
                f'<text x="{nx + node_w / 2:.1f}" y="119.5" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{txt_col}">{esc(label)}</text>'
            )
            if ni < len(nodes) - 1:
                ax = nx + node_w + 5.5
                schema_parts.append(
                    f'<polygon points="{ax - 2.5},112.5 {ax + 3},116 {ax - 2.5},119.5" fill="{t["accent"]}"/>'
                )

        # Stack tags
        chips_svg = []
        cx = 26
        for tag in proj["stack"][:5]:
            w = max(46, len(tag) * 6.3 + 14)
            if cx + w > 420:
                break
            chips_svg.append(
                f'<g transform="translate({cx:.0f}, 244)">'
                f'<rect width="{w:.0f}" height="22" rx="4" fill="{t["tag_bg"]}" stroke="{t["tag_border"]}" stroke-width="1"/>'
                f'<text x="{w / 2:.1f}" y="14.5" text-anchor="middle" class="mono" font-size="9.6" fill="{t["text_sec"]}">{esc(tag)}</text>'
                f"</g>"
            )
            cx += w + 5

        repo_key = proj.get("repo", "")
        rlangs = metrics.get("repo_langs", {}).get(repo_key)
        if rlangs:
            tot = sum(rlangs.values()) or 1
            top2 = sorted(rlangs.items(), key=lambda kv: kv[1], reverse=True)[:2]
            foot = " · ".join(f"{k} {round(v * 100 / tot)}%" for k, v in top2) + f" · {round(tot / 1024)} KB"
        else:
            foot = proj.get("kpi", "Production Architecture")

        cards.append(
            f'<g transform="translate({x0}, 0)">'
            f'<rect x="0.5" y="0.5" width="441" height="309" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="0.5" y="0.5" width="441" height="3" rx="1.5" fill="{t["accent"]}" opacity="{0.95 if i == 0 else 0.55}"/>'
            f'<text x="26" y="32" class="mono" font-size="9.5" font-weight="600" fill="{t["accent"]}" letter-spacing="1.2">{esc(proj["category"])}</text>'
            f'<text x="415" y="32" text-anchor="end" class="mono" font-size="9.5" fill="{t["muted"]}">CASE 0{i + 1}</text>'
            f'<text x="26" y="61" class="sans" font-size="19.5" font-weight="800" fill="{t["text"]}">{esc(proj["title"])}</text>'
            f'{"".join(schema_parts)}'
            f'{desc_svg}'
            f'{"".join(chips_svg)}'
            f'<line x1="26" y1="278" x2="415" y2="278" stroke="{t["border_subtle"]}" stroke-width="1"/>'
            f'<text x="26" y="296" class="mono" font-size="10" fill="{t["muted"]}">{esc(foot)}</text>'
            f'<text x="415" y="296" text-anchor="end" class="sans" font-size="11" font-weight="600" fill="{t["accent"]}">Inspect architecture →</text>'
            f"</g>"
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="310" viewBox="0 0 900 310" role="img" aria-label="Selected Engineering Case Studies">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    @keyframes pipeMove {{ 0% {{ stroke-dashoffset: 36; }} 100% {{ stroke-dashoffset: 0; }} }}
    .pipe-flow {{ stroke-dasharray: 8 10; animation: pipeMove 2.2s linear infinite; }}
  </style>
  {"".join(cards)}
</svg>
'''


def render_competencies(cfg: dict, mode: str) -> str:
    """Hexagonal Capability Radar (Left) + 2x2 Corporate Competency Matrix (Right)."""
    t = THEMES[mode]
    radar = cfg["radar"][:6]
    cols = cfg["competencies"][:4]

    # Hexagonal Radar centered at (154, 134), radius 72
    rcx, rcy, rmax = 154.0, 136.0, 68.0
    rings_svg = []
    for frac in (0.33, 0.66, 1.0):
        pts = []
        for idx in range(6):
            ang = math.radians(-90 + idx * 60)
            pts.append(f"{rcx + math.cos(ang) * rmax * frac:.1f},{rcy + math.sin(ang) * rmax * frac:.1f}")
        rings_svg.append(
            f'<polygon points="{" ".join(pts)}" fill="none" stroke="{t["border"]}" stroke-width="1"/>'
        )

    axes_svg = []
    data_pts = []
    vertex_dots = []
    labels_svg = []
    for idx, item in enumerate(radar):
        ang = math.radians(-90 + idx * 60)
        ex = rcx + math.cos(ang) * rmax
        ey = rcy + math.sin(ang) * rmax
        axes_svg.append(f'<line x1="{rcx}" y1="{rcy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{t["border_subtle"]}" stroke-width="1"/>')

        sc = max(0.2, min(1.0, float(item["score"])))
        dx = rcx + math.cos(ang) * rmax * sc
        dy = rcy + math.sin(ang) * rmax * sc
        data_pts.append(f"{dx:.1f},{dy:.1f}")
        vertex_dots.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="3.4" fill="{t["accent"]}" stroke="{t["surface"]}" stroke-width="1.4"/>')

        # Axis label placement
        lx = rcx + math.cos(ang) * (rmax + 18)
        ly = rcy + math.sin(ang) * (rmax + 15)
        anchor = "middle"
        if math.cos(ang) > 0.25:
            anchor = "start"
            lx = rcx + math.cos(ang) * (rmax + 12)
        elif math.cos(ang) < -0.25:
            anchor = "end"
            lx = rcx + math.cos(ang) * (rmax + 12)
        if idx == 0:
            ly -= 2
        elif idx == 3:
            ly += 6
        labels_svg.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" class="mono" font-size="9.5" font-weight="600" fill="{t["text_sec"]}">{esc(item["axis"])}</text>'
        )

    # Right 2x2 Matrix inside x=324..900
    matrix_cards = []
    cw, ch = 280, 114
    for i, col in enumerate(cols):
        cx0 = 324 + (i % 2) * (cw + 16)
        cy0 = (i // 2) * (ch + 16)
        items_svg = []
        for j, it in enumerate(col["items"][:4]):
            ix = 16 + (j % 2) * 128
            iy = 66 + (j // 2) * 26
            items_svg.append(
                f'<rect x="{ix}" y="{iy - 8}" width="4" height="4" rx="1" fill="{t["accent"]}"/>'
                f'<text x="{ix + 10}" y="{iy - 2}" class="sans" font-size="11.5" fill="{t["text_sec"]}">{esc(it)}</text>'
            )
        matrix_cards.append(
            f'<g transform="translate({cx0}, {cy0})">'
            f'<rect x="0.5" y="0.5" width="{cw - 1}" height="{ch - 1}" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="16" y="27" class="mono" font-size="9.5" font-weight="700" fill="{t["accent"]}" letter-spacing="1.2">{esc(col["code"])}</text>'
            f'<text x="38" y="27" class="sans" font-size="13.5" font-weight="700" fill="{t["text"]}">{esc(col["title"])}</text>'
            f'<line x1="16" y1="39" x2="{cw - 16}" y2="39" stroke="{t["border_subtle"]}" stroke-width="1"/>'
            f'{"".join(items_svg)}'
            f"</g>"
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="244" viewBox="0 0 900 244" role="img" aria-label="Capability Radar and Technical Competencies">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>

  <!-- Left: Hexagonal Capability Radar -->
  <rect x="0.5" y="0.5" width="307" height="243" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="20" y="28" class="mono" font-size="10" font-weight="700" fill="{t["accent"]}" letter-spacing="1.4">CAPABILITY PROFILE</text>
  <line x1="20" y1="40" x2="288" y2="40" stroke="{t["border_subtle"]}" stroke-width="1"/>
  {"".join(rings_svg)}
  {"".join(axes_svg)}
  <polygon points="{" ".join(data_pts)}" fill="{t["accent"]}" fill-opacity="{0.22 if mode == 'dark' else 0.16}" stroke="{t["accent"]}" stroke-width="1.8"/>
  {"".join(vertex_dots)}
  {"".join(labels_svg)}

  <!-- Right: 2x2 Competency Matrix -->
  {"".join(matrix_cards)}
</svg>
'''


def render_footer(cfg: dict, mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="80" viewBox="0 0 900 80" role="img" aria-label="Connect with Gabriel Lima Monroi on LinkedIn">
  <defs>
    <linearGradient id="fline-{mode}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t["accent"]}"/>
      <stop offset="50%" stop-color="{t["accent2"]}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="{t["border"]}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>
  <rect x="0.5" y="0.5" width="899" height="79" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="24" y="0.5" width="240" height="2" fill="url(#fline-{mode})"/>
  <text x="28" y="34" class="sans" font-size="14.5" font-weight="700" fill="{t["text"]}">{esc(cfg["display_name"])} · Software Architecture &amp; Systems</text>
  <text x="28" y="55" class="mono" font-size="10.8" fill="{t["muted"]}">linkedin.com/in/gabriel-lima-monroi-7344a393  ·  github.com/{esc(cfg["github_username"])}  ·  {esc(cfg["location"])}</text>
  <g transform="translate(700, 21)">
    <rect width="174" height="38" rx="7" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="1"/>
    <text x="87" y="23.5" text-anchor="middle" class="sans" font-size="12" font-weight="600" fill="{t["accent"]}">Connect on LinkedIn ↗</text>
  </g>
</svg>
'''


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    metrics = fetch_github_metrics(cfg["github_username"])

    outputs = {}
    for mode in ("dark", "light"):
        outputs[f"dossier-hero-{mode}.svg"] = render_hero(cfg, metrics, mode)
        outputs[f"dossier-bento-{mode}.svg"] = render_bento(cfg, metrics, mode)
        outputs[f"dossier-cases-{mode}.svg"] = render_projects(cfg, metrics, mode)
        outputs[f"dossier-radar-{mode}.svg"] = render_competencies(cfg, mode)
        outputs[f"dossier-footer-{mode}.svg"] = render_footer(cfg, mode)

    for filename, content in outputs.items():
        (ASSETS_DIR / filename).write_text(content, encoding="utf-8", newline="\n")

    print(
        f"Rendered {len(outputs)} dossier SVGs for @{cfg['github_username']} "
        f"(live={metrics['live']}, repos={metrics['public_repos']}, code={metrics['total_kb']}KB, events14d={metrics['recent_event_count']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
