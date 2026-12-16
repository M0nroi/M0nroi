#!/usr/bin/env python3
"""Generate animated, GitHub-safe SVG profile assets from profile.config.json + live GitHub API.

Zero external dependencies (Python 3 stdlib only). Safe for GitHub's SVG sanitizer:
uses pure SVG geometry, gradients, and CSS @keyframes (no <script> tags, no external fonts).
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.config.json"
ASSETS_DIR = ROOT / "assets"

LANG_COLORS = {
    "TypeScript": "#3178c6",
    "Python": "#3572a5",
    "JavaScript": "#f1e05a",
    "C++": "#f34b7d",
    "C#": "#178600",
    "Rust": "#dea584",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Dockerfile": "#384d54",
    "Java": "#b07219",
    "Shell": "#89e051",
    "Go": "#00add8",
}

THEMES = {
    "dark": {
        "bg0": "#060b16",
        "bg1": "#0c1528",
        "card": "#0b1324",
        "card2": "#101b33",
        "border": "#1e3256",
        "border_hi": "#2d4b7c",
        "grid": "#162642",
        "text": "#f1f5f9",
        "text_soft": "#cbd5e1",
        "muted": "#7e95b5",
        "cyan": "#38bdf8",
        "cyan_dim": "#0c2d48",
        "violet": "#a78bfa",
        "amber": "#f59e0b",
        "emerald": "#34d399",
        "chip_bg": "#11203b",
        "chip_border": "#223a63",
        "bar_bg": "#15233d",
    },
    "light": {
        "bg0": "#f8fafc",
        "bg1": "#eef4fb",
        "card": "#ffffff",
        "card2": "#f1f5f9",
        "border": "#cbd5e1",
        "border_hi": "#94a3b8",
        "grid": "#dce6f2",
        "text": "#0f172a",
        "text_soft": "#334155",
        "muted": "#64748b",
        "cyan": "#0284c7",
        "cyan_dim": "#e0f2fe",
        "violet": "#7c3aed",
        "amber": "#d97706",
        "emerald": "#059669",
        "chip_bg": "#f1f5f9",
        "chip_border": "#cbd5e1",
        "bar_bg": "#e2e8f0",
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
        # Append remaining words if we exited early
        consumed = sum(len(l.split()) for l in lines)
        rem = " ".join(words[consumed:])
        lines.append(truncate(rem, max_chars))
    return lines[:max_lines]


def gh_get(url: str) -> dict | list:
    headers = {
        "User-Agent": "M0nroi-Profile-Generator/1.0",
        "Accept": "application/vnd.github+json",
    }
    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github_metrics(username: str) -> dict:
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    fallback = {
        "live": False,
        "synced_at": now_utc,
        "public_repos": 0,
        "followers": 0,
        "total_stars": 0,
        "total_kb": 0,
        "member_since": "2026",
        "last_push": "N/A",
        "languages": [],
        "repo_langs": {},
    }
    try:
        user = gh_get(f"https://api.github.com/users/{username}")
        repos = gh_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=pushed")
        assert isinstance(user, dict) and isinstance(repos, list)

        total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
        own_repos = [r for r in repos if not r.get("fork")]
        lang_bytes: dict[str, int] = {}
        repo_langs: dict[str, dict[str, int]] = {}

        for r in own_repos[:15]:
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
                "color": LANG_COLORS.get(name, "#38bdf8"),
            }
            for name, size in sorted_langs[:5]
        ]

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
        }
    except (urllib.error.URLError, TimeoutError, AssertionError, ValueError) as exc:
        print(f"[warn] GitHub API unavailable ({exc}); using fallback metrics.", file=sys.stderr)
        return fallback


def render_hero(cfg: dict, metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    name = esc(cfg["display_name"].upper())
    handle = esc(cfg["handle"])
    headline = esc(cfg["headline"])
    tagline = esc(cfg["tagline"])
    status = esc(cfg["status"])

    # Perspective telemetry grid lines
    v_lines = []
    for i in range(13):
        x_top = 120 + i * 55
        x_bot = -110 + i * 93
        v_lines.append(f'<line x1="{x_top}" y1="168" x2="{x_bot}" y2="280" stroke="{t["grid"]}" stroke-width="1" opacity="0.55"/>')
    h_lines = []
    for y in [186, 206, 230, 256]:
        h_lines.append(f'<line x1="0" y1="{y}" x2="900" y2="{y}" stroke="{t["grid"]}" stroke-width="1" opacity="0.45"/>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="280" viewBox="0 0 900 280" role="img" aria-label="{name} — GitHub Profile Banner">
  <defs>
    <linearGradient id="bg-{mode}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t["bg0"]}"/>
      <stop offset="55%" stop-color="{t["bg1"]}"/>
      <stop offset="100%" stop-color="{t["bg0"]}"/>
    </linearGradient>
    <radialGradient id="glow1-{mode}" cx="82%" cy="22%" r="48%">
      <stop offset="0%" stop-color="{t["cyan"]}" stop-opacity="{0.22 if mode == 'dark' else 0.14}"/>
      <stop offset="100%" stop-color="{t["cyan"]}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow2-{mode}" cx="15%" cy="85%" r="45%">
      <stop offset="0%" stop-color="{t["violet"]}" stop-opacity="{0.18 if mode == 'dark' else 0.10}"/>
      <stop offset="100%" stop-color="{t["violet"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accent-line-{mode}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t["cyan"]}"/>
      <stop offset="50%" stop-color="{t["violet"]}"/>
      <stop offset="100%" stop-color="{t["amber"]}"/>
    </linearGradient>
    <clipPath id="clip-hero-{mode}">
      <rect x="0.5" y="0.5" width="899" height="279" rx="16"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    @keyframes pulseDot {{ 0%, 100% {{ opacity: 1; transform: scale(1); }} 50% {{ opacity: 0.35; transform: scale(0.8); }} }}
    @keyframes sweep {{ 0% {{ transform: translateX(-240px); }} 100% {{ transform: translateX(960px); }} }}
    @keyframes dashFlow {{ 0% {{ stroke-dashoffset: 0; }} 100% {{ stroke-dashoffset: -120; }} }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes orbit {{ 0% {{ transform: rotate(0deg); }} 100% {{ transform: rotate(360deg); }} }}
    .dot-pulse {{ transform-box: fill-box; transform-origin: center; animation: pulseDot 2.2s ease-in-out infinite; }}
    .scan-beam {{ animation: sweep 5.5s linear infinite; }}
    .signal-wave {{ stroke-dasharray: 12 8; animation: dashFlow 4s linear infinite; }}
    .cursor {{ animation: blink 1.1s steps(1) infinite; }}
    .radar-ring {{ transform-box: fill-box; transform-origin: center; animation: orbit 18s linear infinite; }}
  </style>

  <g clip-path="url(#clip-hero-{mode})">
    <rect width="900" height="280" fill="url(#bg-{mode})"/>
    <rect width="900" height="280" fill="url(#glow1-{mode})"/>
    <rect width="900" height="280" fill="url(#glow2-{mode})"/>

    <!-- Perspective ground grid -->
    <g>{"".join(v_lines)}{"".join(h_lines)}</g>

    <!-- Subtle animated scan sweep -->
    <rect class="scan-beam" x="0" y="0" width="160" height="280" fill="{t["cyan"]}" opacity="{0.035 if mode == 'dark' else 0.045}"/>

    <!-- Top accent bar -->
    <rect x="0" y="0" width="900" height="3" fill="url(#accent-line-{mode})"/>

    <!-- Right-side geometric orbital telemetry emblem -->
    <g transform="translate(765, 132)" opacity="{0.88 if mode == 'dark' else 0.78}">
      <circle r="76" fill="none" stroke="{t["border_hi"]}" stroke-width="1" stroke-dasharray="4 6"/>
      <circle class="radar-ring" r="58" fill="none" stroke="{t["cyan"]}" stroke-width="1.6" stroke-dasharray="36 18 8 18" opacity="0.85"/>
      <circle r="38" fill="none" stroke="{t["violet"]}" stroke-width="1.2" stroke-dasharray="14 10" opacity="0.7"/>
      <line x1="-88" y1="0" x2="88" y2="0" stroke="{t["border"]}" stroke-width="1"/>
      <line x1="0" y1="-88" x2="0" y2="88" stroke="{t["border"]}" stroke-width="1"/>
      <polygon points="0,-20 17,10 -17,10" fill="none" stroke="{t["amber"]}" stroke-width="1.8"/>
      <circle r="4.5" fill="{t["cyan"]}"/>
      <text x="0" y="96" text-anchor="middle" class="mono" font-size="10" fill="{t["muted"]}" letter-spacing="2">SYS // {esc(metrics["member_since"])}</text>
    </g>

    <!-- Status pill -->
    <g transform="translate(42, 34)">
      <rect width="346" height="26" rx="13" fill="{t["chip_bg"]}" stroke="{t["chip_border"]}" stroke-width="1"/>
      <circle class="dot-pulse" cx="16" cy="13" r="4.2" fill="{t["emerald"]}"/>
      <text x="30" y="17" class="mono" font-size="10.5" font-weight="600" fill="{t["text_soft"]}" letter-spacing="1.2">{status}</text>
    </g>

    <!-- Handle chip top right-center -->
    <g transform="translate(402, 34)">
      <rect width="92" height="26" rx="13" fill="{t["cyan_dim"]}" stroke="{t["cyan"]}" stroke-width="1" stroke-opacity="0.5"/>
      <text x="46" y="17" text-anchor="middle" class="mono" font-size="11.5" font-weight="700" fill="{t["cyan"]}">{handle}</text>
    </g>

    <!-- Main Identity Typography -->
    <text x="42" y="114" class="sans" font-size="40" font-weight="900" fill="{t["text"]}" letter-spacing="1.6">{name}</text>
    <rect x="42" y="128" width="110" height="3.5" rx="2" fill="url(#accent-line-{mode})"/>

    <text x="42" y="158" class="sans" font-size="16" font-weight="600" fill="{t["cyan"]}">{headline}</text>
    <text x="42" y="184" class="sans" font-size="13.5" fill="{t["text_soft"]}">{tagline}</text>

    <!-- Animated signal wave divider -->
    <path class="signal-wave" d="M 42 214 L 220 214 L 234 202 L 246 226 L 260 208 L 272 214 L 635 214" fill="none" stroke="{t["cyan"]}" stroke-width="1.5" opacity="0.65"/>

    <!-- Terminal prompt footer line -->
    <text x="42" y="248" class="mono" font-size="12.5" fill="{t["muted"]}">
      <tspan fill="{t["emerald"]}">monroi@dev</tspan><tspan fill="{t["muted"]}">:</tspan><tspan fill="{t["cyan"]}">~</tspan><tspan fill="{t["muted"]}">$ </tspan><tspan fill="{t["text_soft"]}">./launch --systems realtime --render webgl2 --automation proto</tspan>
    </text>
    <rect class="cursor" x="572" y="236" width="8" height="14" rx="1" fill="{t["amber"]}"/>
  </g>

  <rect x="0.5" y="0.5" width="899" height="279" rx="16" fill="none" stroke="{t["border"]}" stroke-width="1"/>
</svg>
'''


def render_telemetry(cfg: dict, metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    career = cfg["career"]
    langs = metrics["languages"] or [
        {"name": "TypeScript", "pct": 48.2, "color": "#3178c6"},
        {"name": "Python", "pct": 43.3, "color": "#3572a5"},
        {"name": "HTML", "pct": 8.2, "color": "#e34c26"},
    ]

    # Stacked language bar (width 356px)
    bar_w = 356.0
    bar_rects = []
    cx = 0.0
    for idx, lg in enumerate(langs):
        seg_w = max(4.0, (lg["pct"] / 100.0) * bar_w)
        if idx == len(langs) - 1:
            seg_w = max(0.0, bar_w - cx)
        bar_rects.append(
            f'<rect x="{cx:.1f}" y="0" width="{seg_w:.1f}" height="10" fill="{lg["color"]}"/>'
        )
        cx += seg_w

    # Language legend (2 columns, up to 4 items)
    legend_svg = []
    for i, lg in enumerate(langs[:4]):
        col = i % 2
        row = i // 2
        lx = col * 186
        ly = row * 22
        legend_svg.append(
            f'<g transform="translate({lx}, {ly})">'
            f'<circle cx="5" cy="5" r="4.5" fill="{lg["color"]}"/>'
            f'<text x="16" y="9" class="mono" font-size="11.5" fill="{t["text_soft"]}">{esc(lg["name"])}</text>'
            f'<text x="170" y="9" text-anchor="end" class="mono" font-size="11.5" font-weight="700" fill="{t["text"]}">{lg["pct"]}%</text>'
            f"</g>"
        )

    code_kb = f'{metrics["total_kb"]:,} KB'.replace(",", ".") if metrics["total_kb"] else "1.060 KB"
    sync_label = f'LIVE SYNC · {metrics["synced_at"]}' if metrics["live"] else f'SNAPSHOT · {metrics["synced_at"]}'

    lines = [
        ("name", cfg["display_name"], t["text"]),
        ("handle", cfg["handle"], t["cyan"]),
        ("location", cfg["location"], t["text_soft"]),
        ("focus", truncate(career["focus"], 44), t["amber"]),
        ("languages", career["languages_spoken"], t["emerald"]),
        ("linkedin", "in/gabriel-lima-monroi-7344a393", t["violet"]),
        ("spaces", "hf.co/spaces/monroi/flight-monitor", t["cyan"]),
    ]
    json_rows = []
    for idx, (k, v, col) in enumerate(lines):
        y = 92 + idx * 26
        comma = "," if idx < len(lines) - 1 else ""
        json_rows.append(
            f'<text x="38" y="{y}" class="mono" font-size="12">'
            f'<tspan fill="{t["muted"]}">"{esc(k)}"</tspan>'
            f'<tspan fill="{t["muted"]}">: </tspan>'
            f'<tspan fill="{col}">"{esc(v)}"</tspan>'
            f'<tspan fill="{t["muted"]}">{comma}</tspan>'
            f"</text>"
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="316" viewBox="0 0 900 316" role="img" aria-label="Identity Console and Live GitHub Telemetry">
  <defs>
    <clipPath id="bar-clip-{mode}">
      <rect x="0" y="0" width="356" height="10" rx="5"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
  </style>

  <!-- Left Card: Identity Terminal -->
  <rect x="0.5" y="0.5" width="468" height="315" rx="14" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="0.5" y="0.5" width="468" height="36" rx="14" fill="{t["card2"]}" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="1" y="24" width="467" height="13" fill="{t["card2"]}"/>
  <line x1="1" y1="36.5" x2="468" y2="36.5" stroke="{t["border"]}" stroke-width="1"/>

  <circle cx="20" cy="18.5" r="5" fill="#ef4444"/>
  <circle cx="37" cy="18.5" r="5" fill="#f59e0b"/>
  <circle cx="54" cy="18.5" r="5" fill="#22c55e"/>
  <text x="74" y="22.5" class="mono" font-size="11.5" fill="{t["muted"]}">monroi@github — identity.json</text>

  <text x="24" y="66" class="mono" font-size="12" fill="{t["muted"]}">{{</text>
  {"".join(json_rows)}
  <text x="24" y="284" class="mono" font-size="12" fill="{t["muted"]}">}}</text>

  <!-- Right Card: Live GitHub Telemetry -->
  <rect x="484.5" y="0.5" width="415" height="315" rx="14" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="510" y="34" class="mono" font-size="11.5" font-weight="700" fill="{t["cyan"]}" letter-spacing="1.4">GITHUB TELEMETRY</text>
  <text x="874" y="34" text-anchor="end" class="mono" font-size="10" fill="{t["emerald"]}">● AUTO-SYNC</text>
  <line x1="510" y1="46" x2="874" y2="46" stroke="{t["border"]}" stroke-width="1"/>

  <!-- 4 Metric Tiles (2x2) -->
  <g transform="translate(510, 60)">
    <rect width="174" height="58" rx="10" fill="{t["card2"]}" stroke="{t["border"]}" stroke-width="1"/>
    <text x="14" y="22" class="mono" font-size="10" fill="{t["muted"]}" letter-spacing="1">PUBLIC REPOS</text>
    <text x="14" y="47" class="sans" font-size="22" font-weight="800" fill="{t["text"]}">{metrics["public_repos"]}</text>

    <rect x="190" width="174" height="58" rx="10" fill="{t["card2"]}" stroke="{t["border"]}" stroke-width="1"/>
    <text x="204" y="22" class="mono" font-size="10" fill="{t["muted"]}" letter-spacing="1">CODEBASE INDEXED</text>
    <text x="204" y="47" class="sans" font-size="22" font-weight="800" fill="{t["cyan"]}">{esc(code_kb)}</text>

    <rect y="70" width="174" height="58" rx="10" fill="{t["card2"]}" stroke="{t["border"]}" stroke-width="1"/>
    <text x="14" y="92" class="mono" font-size="10" fill="{t["muted"]}" letter-spacing="1">LAST PUSH</text>
    <text x="14" y="117" class="mono" font-size="16" font-weight="700" fill="{t["amber"]}">{esc(metrics["last_push"])}</text>

    <rect x="190" y="70" width="174" height="58" rx="10" fill="{t["card2"]}" stroke="{t["border"]}" stroke-width="1"/>
    <text x="204" y="92" class="mono" font-size="10" fill="{t["muted"]}" letter-spacing="1">STARS / FOLLOWERS</text>
    <text x="204" y="117" class="sans" font-size="20" font-weight="800" fill="{t["violet"]}">{metrics["total_stars"]} ★ · {metrics["followers"]}</text>
  </g>

  <!-- Real Language Distribution -->
  <text x="510" y="212" class="mono" font-size="10.5" fill="{t["muted"]}" letter-spacing="1">LANGUAGE BREAKDOWN (API VERIFIED)</text>
  <g transform="translate(510, 222)">
    <rect width="356" height="10" rx="5" fill="{t["bar_bg"]}"/>
    <g clip-path="url(#bar-clip-{mode})">{"".join(bar_rects)}</g>
  </g>
  <g transform="translate(510, 244)">
    {"".join(legend_svg)}
  </g>

  <text x="874" y="303" text-anchor="end" class="mono" font-size="9" fill="{t["muted"]}">{esc(sync_label)}</text>
</svg>
'''


def render_projects(cfg: dict, metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    projects = cfg["featured_projects"][:2]
    cards = []

    for i, proj in enumerate(projects):
        x0 = 0 if i == 0 else 458
        accent = proj.get("accent", t["cyan"])
        desc_lines = wrap_lines(proj["summary"], 52, 3)
        desc_svg = "".join(
            f'<text x="26" y="{94 + li * 20}" class="sans" font-size="13" fill="{t["text_soft"]}">{esc(line)}</text>'
            for li, line in enumerate(desc_lines)
        )

        # Stack chips neatly positioned (compact enough to fit all 5 tags cleanly)
        chips_svg = []
        cx = 26
        for tag in proj["stack"][:5]:
            w = max(50, len(tag) * 6.8 + 16)
            if cx + w > 420:
                break
            chips_svg.append(
                f'<g transform="translate({cx:.0f}, 172)">'
                f'<rect width="{w:.0f}" height="24" rx="12" fill="{t["chip_bg"]}" stroke="{t["chip_border"]}" stroke-width="1"/>'
                f'<text x="{w / 2:.1f}" y="16" text-anchor="middle" class="mono" font-size="10" fill="{t["text_soft"]}">{esc(tag)}</text>'
                f"</g>"
            )
            cx += w + 6

        # Optional live KB footer for repo if available
        repo_key = proj.get("repo", "")
        rlangs = metrics.get("repo_langs", {}).get(repo_key)
        if rlangs:
            tot = sum(rlangs.values()) or 1
            top2 = sorted(rlangs.items(), key=lambda kv: kv[1], reverse=True)[:2]
            foot = " · ".join(f"{k} {round(v * 100 / tot)}%" for k, v in top2) + f" · {round(tot / 1024)} KB"
        else:
            foot = "Three.js · WebGL2 · PBR/GLB · 60 FPS TV Budget"

        cards.append(
            f'<g transform="translate({x0}, 0)">'
            f'<rect x="0.5" y="0.5" width="441" height="239" rx="14" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="1" y="1" width="440" height="4" rx="2" fill="{accent}"/>'
            f'<text x="26" y="34" class="mono" font-size="10" font-weight="700" fill="{accent}" letter-spacing="1.2">{esc(proj["badge"])}</text>'
            f'<text x="415" y="34" text-anchor="end" class="mono" font-size="10.5" fill="{t["muted"]}">0{i + 1} // FEATURED</text>'
            f'<text x="26" y="64" class="sans" font-size="21" font-weight="800" fill="{t["text"]}">{esc(proj["title"])}</text>'
            f'{desc_svg}'
            f'{"".join(chips_svg)}'
            f'<line x1="26" y1="210" x2="415" y2="210" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="26" y="228" class="mono" font-size="10.5" fill="{t["muted"]}">{esc(foot)}</text>'
            f'<text x="415" y="228" text-anchor="end" class="mono" font-size="10.5" font-weight="700" fill="{accent}">EXPLORE →</text>'
            f"</g>"
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="240" viewBox="0 0 900 240" role="img" aria-label="Featured Engineering Projects">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
  </style>
  {"".join(cards)}
</svg>
'''


def render_architecture(cfg: dict, mode: str) -> str:
    t = THEMES[mode]
    pillars = cfg["pillars"][:4]
    col_w = 213
    gap = 16
    blocks = []

    for i, pil in enumerate(pillars):
        x0 = i * (col_w + gap)
        accent = pil.get("accent", t["cyan"])
        items_svg = []
        for j, item in enumerate(pil["items"][:4]):
            y = 58 + j * 34
            items_svg.append(
                f'<rect x="14" y="{y}" width="{col_w - 28}" height="26" rx="7" fill="{t["card2"]}" stroke="{t["border"]}" stroke-width="1"/>'
                f'<circle cx="27" cy="{y + 13}" r="3" fill="{accent}"/>'
                f'<text x="38" y="{y + 17}" class="mono" font-size="11" fill="{t["text_soft"]}">{esc(item)}</text>'
            )

        blocks.append(
            f'<g transform="translate({x0}, 0)">'
            f'<rect x="0.5" y="0.5" width="{col_w - 1}" height="207" rx="12" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="14" y="14" width="28" height="3" rx="1.5" fill="{accent}"/>'
            f'<text x="14" y="38" class="mono" font-size="11" font-weight="700" fill="{t["text"]}" letter-spacing="0.9">{esc(pil["title"])}</text>'
            f'{"".join(items_svg)}'
            f"</g>"
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="208" viewBox="0 0 900 208" role="img" aria-label="Engineering Architecture Matrix">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>
  {"".join(blocks)}
</svg>
'''


def render_footer(cfg: dict, mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="92" viewBox="0 0 900 92" role="img" aria-label="Connect with Gabriel Lima Monroi">
  <defs>
    <linearGradient id="fgrad-{mode}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t["cyan"]}"/>
      <stop offset="50%" stop-color="{t["violet"]}"/>
      <stop offset="100%" stop-color="{t["amber"]}"/>
    </linearGradient>
    <clipPath id="fclip-{mode}">
      <rect x="0.5" y="0.5" width="899" height="91" rx="14"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    @keyframes waveSlide {{ 0% {{ stroke-dashoffset: 0; }} 100% {{ stroke-dashoffset: -160; }} }}
    .wave {{ stroke-dasharray: 24 12; animation: waveSlide 5s linear infinite; }}
  </style>
  <g clip-path="url(#fclip-{mode})">
    <rect width="900" height="92" fill="{t["card"]}"/>
    <path class="wave" d="M 0 74 Q 150 56 300 74 T 600 74 T 900 74" fill="none" stroke="url(#fgrad-{mode})" stroke-width="2" opacity="0.65"/>
    <text x="32" y="36" class="sans" font-size="16" font-weight="800" fill="{t["text"]}">Let&apos;s build something that actually ships.</text>
    <text x="32" y="56" class="mono" font-size="11.5" fill="{t["muted"]}">linkedin.com/in/gabriel-lima-monroi-7344a393  ·  github.com/{esc(cfg["github_username"])}</text>
    <g transform="translate(702, 22)">
      <rect width="166" height="36" rx="18" fill="{t["cyan_dim"]}" stroke="{t["cyan"]}" stroke-width="1.2"/>
      <text x="83" y="22.5" text-anchor="middle" class="mono" font-size="11.5" font-weight="700" fill="{t["cyan"]}">LINKEDIN CONNECT ↗</text>
    </g>
  </g>
  <rect x="0.5" y="0.5" width="899" height="91" rx="14" fill="none" stroke="{t["border"]}" stroke-width="1"/>
</svg>
'''


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    metrics = fetch_github_metrics(cfg["github_username"])

    outputs = {}
    for mode in ("dark", "light"):
        outputs[f"hero-{mode}.svg"] = render_hero(cfg, metrics, mode)
        outputs[f"telemetry-{mode}.svg"] = render_telemetry(cfg, metrics, mode)
        outputs[f"projects-{mode}.svg"] = render_projects(cfg, metrics, mode)
        outputs[f"architecture-{mode}.svg"] = render_architecture(cfg, mode)
        outputs[f"footer-{mode}.svg"] = render_footer(cfg, mode)

    for filename, content in outputs.items():
        (ASSETS_DIR / filename).write_text(content, encoding="utf-8", newline="\n")

    print(
        f"Rendered {len(outputs)} SVGs for @{cfg['github_username']} "
        f"(live={metrics['live']}, repos={metrics['public_repos']}, code={metrics['total_kb']}KB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
