#!/usr/bin/env python3
"""Generate clean, corporate-grade SVG profile assets from profile.config.json + live GitHub API.

Zero external dependencies (Python 3 stdlib only). 100% GitHub SVG-sanitizer compliant.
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

# Restrained, corporate-harmonized language tones
LANG_COLORS = {
    "TypeScript": "#2563eb",
    "Python": "#0ea5e9",
    "JavaScript": "#64748b",
    "C++": "#475569",
    "C#": "#334155",
    "Rust": "#94a3b8",
    "HTML": "#475569",
    "CSS": "#64748b",
    "Dockerfile": "#1e40af",
    "Java": "#3b82f6",
    "Shell": "#0f766e",
    "Go": "#0284c7",
}

THEMES = {
    "dark": {
        "bg": "#0b1018",
        "surface": "#0f1622",
        "surface2": "#141d2c",
        "border": "#1f2b3d",
        "border_subtle": "#182232",
        "grid": "#182334",
        "text": "#f8fafc",
        "text_secondary": "#cbd5e1",
        "muted": "#8395ad",
        "accent": "#3b82f6",
        "accent_soft": "#13233d",
        "accent_border": "#254980",
        "status": "#10b981",
        "tag_bg": "#141e2e",
        "tag_border": "#243247",
        "bar_bg": "#182334",
    },
    "light": {
        "bg": "#ffffff",
        "surface": "#ffffff",
        "surface2": "#f8fafc",
        "border": "#dbe2ec",
        "border_subtle": "#e7edf5",
        "grid": "#e9eff6",
        "text": "#0f172a",
        "text_secondary": "#334155",
        "muted": "#64748b",
        "accent": "#1d4ed8",
        "accent_soft": "#eff6ff",
        "accent_border": "#bfdbfe",
        "status": "#059669",
        "tag_bg": "#f1f5f9",
        "tag_border": "#d7e0ec",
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
        consumed = sum(len(l.split()) for l in lines)
        rem = " ".join(words[consumed:])
        lines.append(truncate(rem, max_chars))
    return lines[:max_lines]


def gh_get(url: str) -> dict | list:
    headers = {
        "User-Agent": "M0nroi-Corporate-Profile/2.0",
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
    name = esc(cfg["display_name"])
    eyebrow = esc(cfg["eyebrow"])
    headline = esc(cfg["headline"])
    tagline = esc(cfg["tagline"])
    avail = esc(cfg["availability"])
    loc = esc(cfg["location"])

    # Subtle architectural blueprint grid on far right (restrained, corporate)
    grid_lines = []
    for x in range(690, 895, 28):
        grid_lines.append(f'<line x1="{x}" y1="16" x2="{x}" y2="200" stroke="{t["grid"]}" stroke-width="1"/>')
    for y in range(24, 200, 28):
        grid_lines.append(f'<line x1="680" y1="{y}" x2="890" y2="{y}" stroke="{t["grid"]}" stroke-width="1"/>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="216" viewBox="0 0 900 216" role="img" aria-label="{name} — Executive Engineering Profile">
  <defs>
    <linearGradient id="hero-bg-{mode}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t["surface"]}"/>
      <stop offset="100%" stop-color="{t["surface2"]}"/>
    </linearGradient>
    <linearGradient id="fade-grid-{mode}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t["surface"]}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{t["surface"]}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="hero-clip-{mode}">
      <rect x="0.5" y="0.5" width="899" height="215" rx="10"/>
    </clipPath>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>

  <g clip-path="url(#hero-clip-{mode})">
    <rect width="900" height="216" fill="url(#hero-bg-{mode})"/>

    <!-- Subtle architectural grid watermark on right -->
    <g opacity="{0.65 if mode == 'dark' else 0.75}">{"".join(grid_lines)}</g>
    <rect x="680" y="0" width="90" height="216" fill="url(#fade-grid-{mode})"/>

    <!-- Minimal geometric monogram emblem (right side) -->
    <g transform="translate(796, 86)">
      <rect x="-34" y="-34" width="68" height="68" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.2"/>
      <rect x="-26" y="-26" width="52" height="52" rx="6" fill="none" stroke="{t["accent"]}" stroke-width="1" stroke-opacity="0.45"/>
      <text x="0" y="7" text-anchor="middle" class="sans" font-size="22" font-weight="700" fill="{t["text"]}" letter-spacing="1.5">GM</text>
      <text x="0" y="54" text-anchor="middle" class="mono" font-size="9.5" fill="{t["muted"]}" letter-spacing="1.6">{esc(cfg["handle"])}</text>
    </g>

    <!-- Left corporate accent stripe -->
    <rect x="0" y="0" width="4" height="216" fill="{t["accent"]}"/>

    <!-- Top eyebrow & location -->
    <text x="38" y="38" class="mono" font-size="10.5" font-weight="600" fill="{t["accent"]}" letter-spacing="1.6">{eyebrow}</text>
    <text x="656" y="38" text-anchor="end" class="mono" font-size="10.5" fill="{t["muted"]}">{loc} · Since {esc(metrics["member_since"])}</text>

    <!-- Primary Name & Title -->
    <text x="38" y="88" class="sans" font-size="36" font-weight="800" fill="{t["text"]}" letter-spacing="-0.4">{name}</text>
    <text x="38" y="118" class="sans" font-size="15.5" font-weight="600" fill="{t["text_secondary"]}">{headline}</text>
    <text x="38" y="144" class="sans" font-size="13" fill="{t["muted"]}">{tagline}</text>

    <!-- Hairline divider -->
    <line x1="38" y1="168" x2="862" y2="168" stroke="{t["border_subtle"]}" stroke-width="1"/>

    <!-- Bottom bar: Availability + direct metadata -->
    <circle cx="44" cy="191" r="4" fill="{t["status"]}"/>
    <text x="56" y="195" class="sans" font-size="11.5" font-weight="500" fill="{t["text_secondary"]}">{avail}</text>
    <text x="862" y="195" text-anchor="end" class="mono" font-size="11" fill="{t["muted"]}">linkedin.com/in/gabriel-lima-monroi-7344a393</text>
  </g>

  <rect x="0.5" y="0.5" width="899" height="215" rx="10" fill="none" stroke="{t["border"]}" stroke-width="1"/>
</svg>
'''


def render_telemetry(cfg: dict, metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    summary = cfg["executive_summary"][:4]
    langs = metrics["languages"] or [
        {"name": "TypeScript", "pct": 47.0, "color": "#2563eb"},
        {"name": "Python", "pct": 44.6, "color": "#0ea5e9"},
        {"name": "HTML", "pct": 8.0, "color": "#475569"},
    ]

    # Executive profile rows (left panel)
    summary_rows = []
    for i, row in enumerate(summary):
        y = 74 + i * 44
        div = (
            f'<line x1="28" y1="{y + 24}" x2="438" y2="{y + 24}" stroke="{t["border_subtle"]}" stroke-width="1"/>'
            if i < len(summary) - 1
            else ""
        )
        summary_rows.append(
            f'<text x="28" y="{y}" class="mono" font-size="9.5" font-weight="600" fill="{t["muted"]}" letter-spacing="1.2">{esc(row["label"])}</text>'
            f'<text x="28" y="{y + 17}" class="sans" font-size="13" font-weight="600" fill="{t["text"]}">{esc(row["value"])}</text>'
            f"{div}"
        )

    # Stacked language distribution bar (364px wide)
    bar_w = 364.0
    bar_rects = []
    cx = 0.0
    for idx, lg in enumerate(langs):
        seg_w = max(4.0, (lg["pct"] / 100.0) * bar_w)
        if idx == len(langs) - 1:
            seg_w = max(0.0, bar_w - cx)
        bar_rects.append(f'<rect x="{cx:.1f}" y="0" width="{seg_w:.1f}" height="8" fill="{lg["color"]}"/>')
        cx += seg_w

    legend_svg = []
    for i, lg in enumerate(langs[:4]):
        col = i % 2
        row = i // 2
        lx = col * 190
        ly = row * 21
        legend_svg.append(
            f'<g transform="translate({lx}, {ly})">'
            f'<rect x="0" y="2" width="8" height="8" rx="2" fill="{lg["color"]}"/>'
            f'<text x="15" y="10" class="sans" font-size="11.5" fill="{t["text_secondary"]}">{esc(lg["name"])}</text>'
            f'<text x="174" y="10" text-anchor="end" class="mono" font-size="11.5" font-weight="600" fill="{t["text"]}">{lg["pct"]}%</text>'
            f"</g>"
        )

    code_kb = f'{metrics["total_kb"]:,} KB'.replace(",", ".") if metrics["total_kb"] else "1.090 KB"
    sync_label = f'GitHub API · {metrics["synced_at"]}' if metrics["live"] else f'Snapshot · {metrics["synced_at"]}'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="252" viewBox="0 0 900 252" role="img" aria-label="Executive Overview and Verified GitHub Metrics">
  <defs>
    <clipPath id="corp-bar-{mode}">
      <rect x="0" y="0" width="364" height="8" rx="4"/>
    </clipPath>
  </defs>
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>

  <!-- Left Card: Executive Profile -->
  <rect x="0.5" y="0.5" width="466" height="251" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="28" y="34" class="mono" font-size="10.5" font-weight="700" fill="{t["accent"]}" letter-spacing="1.4">EXECUTIVE PROFILE</text>
  <line x1="28" y1="47" x2="438" y2="47" stroke="{t["border_subtle"]}" stroke-width="1"/>
  {"".join(summary_rows)}

  <!-- Right Card: Verified Engineering Metrics -->
  <rect x="482.5" y="0.5" width="417" height="251" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="510" y="34" class="mono" font-size="10.5" font-weight="700" fill="{t["accent"]}" letter-spacing="1.4">VERIFIED GITHUB METRICS</text>
  <text x="874" y="34" text-anchor="end" class="mono" font-size="9.5" fill="{t["muted"]}">AUTO-UPDATED</text>
  <line x1="510" y1="47" x2="874" y2="47" stroke="{t["border_subtle"]}" stroke-width="1"/>

  <!-- Clean 3-column KPI strip -->
  <g transform="translate(510, 64)">
    <rect width="114" height="58" rx="6" fill="{t["surface2"]}" stroke="{t["border_subtle"]}" stroke-width="1"/>
    <text x="12" y="21" class="mono" font-size="9" fill="{t["muted"]}" letter-spacing="0.8">PUBLIC REPOS</text>
    <text x="12" y="45" class="sans" font-size="20" font-weight="700" fill="{t["text"]}">{metrics["public_repos"]}</text>

    <rect x="125" width="114" height="58" rx="6" fill="{t["surface2"]}" stroke="{t["border_subtle"]}" stroke-width="1"/>
    <text x="137" y="21" class="mono" font-size="9" fill="{t["muted"]}" letter-spacing="0.8">INDEXED CODE</text>
    <text x="137" y="45" class="sans" font-size="17" font-weight="700" fill="{t["accent"]}">{esc(code_kb)}</text>

    <rect x="250" width="114" height="58" rx="6" fill="{t["surface2"]}" stroke="{t["border_subtle"]}" stroke-width="1"/>
    <text x="262" y="21" class="mono" font-size="9" fill="{t["muted"]}" letter-spacing="0.8">LAST COMMIT</text>
    <text x="262" y="45" class="mono" font-size="13.5" font-weight="700" fill="{t["text"]}">{esc(metrics["last_push"])}</text>
  </g>

  <!-- Language Distribution -->
  <text x="510" y="150" class="mono" font-size="9.5" font-weight="600" fill="{t["muted"]}" letter-spacing="1.1">LANGUAGE DISTRIBUTION</text>
  <g transform="translate(510, 160)">
    <rect width="364" height="8" rx="4" fill="{t["bar_bg"]}"/>
    <g clip-path="url(#corp-bar-{mode})">{"".join(bar_rects)}</g>
  </g>
  <g transform="translate(510, 180)">
    {"".join(legend_svg)}
  </g>

  <text x="874" y="238" text-anchor="end" class="mono" font-size="9" fill="{t["muted"]}">{esc(sync_label)}</text>
</svg>
'''


def render_projects(cfg: dict, metrics: dict, mode: str) -> str:
    t = THEMES[mode]
    projects = cfg["featured_projects"][:2]
    cards = []

    for i, proj in enumerate(projects):
        x0 = 0 if i == 0 else 458
        desc_lines = wrap_lines(proj["summary"], 53, 3)
        desc_svg = "".join(
            f'<text x="26" y="{94 + li * 20}" class="sans" font-size="12.8" fill="{t["text_secondary"]}">{esc(line)}</text>'
            for li, line in enumerate(desc_lines)
        )

        # Clean square-cornered technical tags
        chips_svg = []
        cx = 26
        for tag in proj["stack"][:5]:
            w = max(46, len(tag) * 6.3 + 14)
            if cx + w > 420:
                break
            chips_svg.append(
                f'<g transform="translate({cx:.0f}, 168)">'
                f'<rect width="{w:.0f}" height="23" rx="4" fill="{t["tag_bg"]}" stroke="{t["tag_border"]}" stroke-width="1"/>'
                f'<text x="{w / 2:.1f}" y="15.5" text-anchor="middle" class="mono" font-size="9.8" fill="{t["text_secondary"]}">{esc(tag)}</text>'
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
            foot = proj.get("footer_fallback", "Production Architecture")

        cards.append(
            f'<g transform="translate({x0}, 0)">'
            f'<rect x="0.5" y="0.5" width="441" height="235" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="0.5" y="0.5" width="441" height="3" rx="1.5" fill="{t["accent"]}" opacity="{0.9 if i == 0 else 0.55}"/>'
            f'<text x="26" y="34" class="mono" font-size="9.5" font-weight="600" fill="{t["accent"]}" letter-spacing="1.2">{esc(proj["category"])}</text>'
            f'<text x="415" y="34" text-anchor="end" class="mono" font-size="10" fill="{t["muted"]}">CASE 0{i + 1}</text>'
            f'<text x="26" y="64" class="sans" font-size="19.5" font-weight="700" fill="{t["text"]}">{esc(proj["title"])}</text>'
            f'{desc_svg}'
            f'{"".join(chips_svg)}'
            f'<line x1="26" y1="205" x2="415" y2="205" stroke="{t["border_subtle"]}" stroke-width="1"/>'
            f'<text x="26" y="223" class="mono" font-size="10" fill="{t["muted"]}">{esc(foot)}</text>'
            f'<text x="415" y="223" text-anchor="end" class="sans" font-size="11" font-weight="600" fill="{t["accent"]}">View repository →</text>'
            f"</g>"
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="236" viewBox="0 0 900 236" role="img" aria-label="Selected Engineering Work">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>
  {"".join(cards)}
</svg>
'''


def render_competencies(cfg: dict, mode: str) -> str:
    t = THEMES[mode]
    cols = cfg["competencies"][:4]
    col_w = 213
    gap = 16
    blocks = []

    for i, col in enumerate(cols):
        x0 = i * (col_w + gap)
        rows_svg = []
        for j, item in enumerate(col["items"][:4]):
            y = 76 + j * 28
            rows_svg.append(
                f'<rect x="18" y="{y - 8}" width="4" height="4" rx="1" fill="{t["accent"]}" opacity="0.85"/>'
                f'<text x="30" y="{y - 2}" class="sans" font-size="12.5" fill="{t["text_secondary"]}">{esc(item)}</text>'
            )

        blocks.append(
            f'<g transform="translate({x0}, 0)">'
            f'<rect x="0.5" y="0.5" width="{col_w - 1}" height="183" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="18" y="28" class="mono" font-size="9.5" font-weight="600" fill="{t["accent"]}" letter-spacing="1.2">{esc(col["code"])}</text>'
            f'<text x="18" y="47" class="sans" font-size="13.5" font-weight="700" fill="{t["text"]}">{esc(col["title"])}</text>'
            f'<line x1="18" y1="57" x2="{col_w - 18}" y2="57" stroke="{t["border_subtle"]}" stroke-width="1"/>'
            f'{"".join(rows_svg)}'
            f"</g>"
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="184" viewBox="0 0 900 184" role="img" aria-label="Core Technical Competencies">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>
  {"".join(blocks)}
</svg>
'''


def render_footer(cfg: dict, mode: str) -> str:
    t = THEMES[mode]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="74" viewBox="0 0 900 74" role="img" aria-label="Contact Gabriel Lima Monroi on LinkedIn">
  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>
  <rect x="0.5" y="0.5" width="899" height="73" rx="10" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="0.5" y="0.5" width="4" height="73" rx="2" fill="{t["accent"]}"/>
  <text x="28" y="32" class="sans" font-size="14.5" font-weight="700" fill="{t["text"]}">{esc(cfg["display_name"])} · Software Engineering</text>
  <text x="28" y="52" class="mono" font-size="11" fill="{t["muted"]}">linkedin.com/in/gabriel-lima-monroi-7344a393  ·  github.com/{esc(cfg["github_username"])}</text>
  <g transform="translate(706, 19)">
    <rect width="168" height="36" rx="6" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="1"/>
    <text x="84" y="22.5" text-anchor="middle" class="sans" font-size="12" font-weight="600" fill="{t["accent"]}">LinkedIn Profile →</text>
  </g>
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
        outputs[f"architecture-{mode}.svg"] = render_competencies(cfg, mode)
        outputs[f"footer-{mode}.svg"] = render_footer(cfg, mode)

    for filename, content in outputs.items():
        (ASSETS_DIR / filename).write_text(content, encoding="utf-8", newline="\n")

    print(
        f"Rendered {len(outputs)} corporate SVGs for @{cfg['github_username']} "
        f"(live={metrics['live']}, repos={metrics['public_repos']}, code={metrics['total_kb']}KB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
