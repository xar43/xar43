from collections import Counter
from datetime import date, datetime, timezone
import json
import os
import re
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "xar43")
TOKEN = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN", "")


def api_get(url: str) -> dict | list:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-stats-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode())


def fetch_contributions_data(username: str) -> tuple[int, list[tuple[date, int]]]:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "profile-stats-updater"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    total = 0
    match = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", html)
    if match:
        total = int(match.group(1).replace(",", ""))

    pairs = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"|'
        r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"',
        html,
    )
    cells = sorted(
        (date.fromisoformat(d1 or d2), int(l1 or l2))
        for d1, l1, l2, d2 in pairs
    )
    return total, cells


def fetch_all() -> dict:
    user_info = api_get(f"https://api.github.com/users/{USERNAME}")
    repos_count = int(user_info["public_repos"])

    stars = 0
    page = 1
    while True:
        repos = api_get(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&page={page}&type=owner"
        )
        if not repos:
            break
        stars += sum(int(repo.get("stargazers_count", 0)) for repo in repos)
        if len(repos) < 100:
            break
        page += 1

    pr_search = api_get(
        f"https://api.github.com/search/issues?q=is:pr+author:{USERNAME}+is:merged&per_page=100"
    )
    merged_prs = int(pr_search["total_count"])
    repo_counts = Counter(
        item["repository_url"].split("/repos/")[-1]
        for item in pr_search.get("items", [])
    )

    contributions, cells = fetch_contributions_data(USERNAME)
    return {
        "merged_prs": merged_prs,
        "repos": repos_count,
        "contributions": contributions,
        "stars": stars,
        "repo_counts": repo_counts.most_common(),
        "cells": cells,
    }


def render_stats_svg(merged_prs: int, repos: int, contributions: int, stars: int) -> str:
    return f"""<svg width="850" height="120" viewBox="0 0 850 120" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="1" y="1" width="848" height="118" rx="12" fill="#0b0d10" stroke="#262626" stroke-width="1.5"/>
  <line x1="212.5" y1="26" x2="212.5" y2="94" stroke="#1f1f1f" stroke-width="1"/>
  <line x1="425" y1="26" x2="425" y2="94" stroke="#1f1f1f" stroke-width="1"/>
  <line x1="637.5" y1="26" x2="637.5" y2="94" stroke="#1f1f1f" stroke-width="1"/>

  <text x="106" y="60" text-anchor="middle" fill="#fafafa" font-family="Segoe UI, Inter, sans-serif" font-size="32" font-weight="700">{merged_prs:,}</text>
  <text x="106" y="86" text-anchor="middle" fill="#737373" font-family="Segoe UI, Inter, sans-serif" font-size="12">pull requests merged</text>

  <text x="318" y="60" text-anchor="middle" fill="#d4d4d4" font-family="Segoe UI, Inter, sans-serif" font-size="32" font-weight="700">{repos:,}</text>
  <text x="318" y="86" text-anchor="middle" fill="#737373" font-family="Segoe UI, Inter, sans-serif" font-size="12">repositories</text>

  <text x="531" y="60" text-anchor="middle" fill="#fafafa" font-family="Segoe UI, Inter, sans-serif" font-size="32" font-weight="700">{contributions:,}</text>
  <text x="531" y="86" text-anchor="middle" fill="#737373" font-family="Segoe UI, Inter, sans-serif" font-size="12">contributions this year</text>

  <text x="744" y="60" text-anchor="middle" fill="#d4d4d4" font-family="Segoe UI, Inter, sans-serif" font-size="32" font-weight="700">{stars:,}</text>
  <text x="744" y="86" text-anchor="middle" fill="#737373" font-family="Segoe UI, Inter, sans-serif" font-size="12">stars earned</text>
</svg>
"""


def render_merged_prs_svg(repo_counts: list[tuple[str, int]]) -> str:
    top_items = repo_counts[:8]
    extra_count = max(0, len(repo_counts) - len(top_items))
    max_count = max((c for _, c in top_items), default=1)
    updated_str = datetime.now(timezone.utc).strftime("updated %d %b %Y")

    row_height = 30
    top_pad = 64
    bottom_pad = 36 if extra_count > 0 else 22
    height = top_pad + max(len(top_items), 1) * row_height + bottom_pad

    bar_x = 336
    max_bar_w = 434
    rows_svg = []
    for idx, (repo_name, count) in enumerate(top_items):
        y = top_pad + idx * row_height
        bar_w = max(22, round((count / max_count) * max_bar_w))
        grad_id = "barHi" if idx == 0 else "barMid"
        label_fill = "#fafafa" if idx == 0 else "#d4d4d4"
        rows_svg.append(
            f'  <text x="28" y="{y + 15}" fill="{label_fill}" font-family="Consolas, SF Mono, monospace" font-size="12.5">{repo_name}</text>\n'
            f'  <rect x="{bar_x}" y="{y + 3}" width="{bar_w}" height="15" rx="5" fill="url(#{grad_id})">\n'
            f'    <animate attributeName="width" from="0" to="{bar_w}" dur="0.9s" fill="freeze"/>\n'
            f'  </rect>\n'
            f'  <text x="{bar_x + bar_w + 12}" y="{y + 15}" fill="#a3a3a3" font-family="Consolas, SF Mono, monospace" font-size="12">{count}</text>'
        )

    extra_svg = ""
    if extra_count > 0:
        extra_y = top_pad + len(top_items) * row_height + 16
        extra_svg = f'\n  <text x="28" y="{extra_y}" fill="#737373" font-family="Consolas, SF Mono, monospace" font-size="12">and {extra_count} more</text>'

    return f"""<svg width="850" height="{height}" viewBox="0 0 850 {height}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="barHi" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#a3a3a3"/>
      <stop offset="100%" stop-color="#fafafa"/>
    </linearGradient>
    <linearGradient id="barMid" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#404040"/>
      <stop offset="100%" stop-color="#a3a3a3"/>
    </linearGradient>
  </defs>

  <rect x="1" y="1" width="848" height="{height - 2}" rx="12" fill="#0b0d10" stroke="#262626" stroke-width="1.5"/>
  <text x="28" y="38" fill="#fafafa" font-family="Segoe UI, Inter, sans-serif" font-size="17" font-weight="700">Merged</text>
  <text x="822" y="38" text-anchor="end" fill="#737373" font-family="Consolas, SF Mono, monospace" font-size="11.5">{updated_str}</text>

{chr(10).join(rows_svg)}{extra_svg}
</svg>
"""


def render_contributions_svg(total: int, cells: list[tuple[date, int]]) -> str:
    # Monochrome luminance levels matching GitHub contribution intensity 0..4
    palette = {
        0: "#16191e",
        1: "#333842",
        2: "#606773",
        3: "#a1a8b3",
        4: "#f5f5f5",
    }

    grid_rects = []
    if cells:
        first_date = cells[0][0]
        # Align col 0 to the Sunday of first_date's week
        days_since_sunday = (first_date.weekday() + 1) % 7
        first_sunday = date.fromordinal(first_date.toordinal() - days_since_sunday)
        max_col = max((d.toordinal() - first_sunday.toordinal()) // 7 for d, _ in cells)
        col_offset = max(0, max_col - 51)

        cell_size = 11
        step = 15
        start_x = 34
        start_y = 58

        for d, level in cells:
            col = ((d.toordinal() - first_sunday.toordinal()) // 7) - col_offset
            if col < 0 or col >= 52:
                continue
            row = (d.weekday() + 1) % 7
            x = start_x + col * step
            y = start_y + row * step
            fill = palette.get(level, palette[0])
            if level >= 3:
                grid_rects.append(
                    f'  <rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" rx="2.5" fill="{fill}">\n'
                    f'    <animate attributeName="opacity" values="0.72;1;0.72" dur="3.4s" begin="{(col % 7) * 0.25:.2f}s" repeatCount="indefinite"/>\n'
                    f'  </rect>'
                )
            else:
                grid_rects.append(
                    f'  <rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" rx="2.5" fill="{fill}"/>'
                )

    return f"""<svg width="850" height="236" viewBox="0 0 850 236" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="scanTrail" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#fafafa" stop-opacity="0"/>
      <stop offset="100%" stop-color="#fafafa" stop-opacity="0.9"/>
    </linearGradient>
  </defs>

  <rect x="1" y="1" width="848" height="234" rx="12" fill="#0b0d10" stroke="#262626" stroke-width="1.5"/>

  <text x="34" y="36" fill="#fafafa" font-family="Segoe UI, Inter, sans-serif" font-size="17" font-weight="700">A year of commits in telemetry</text>
  <text x="810" y="36" text-anchor="end" fill="#737373" font-family="Consolas, SF Mono, monospace" font-size="12">{total:,} contributions</text>

{chr(10).join(grid_rects)}

  <!-- Animated Monochrome Telemetry Scanner (Replacing Airplane) -->
  <line x1="34" y1="196" x2="810" y2="196" stroke="#1f2329" stroke-width="1.5" stroke-dasharray="4 5"/>
  <path d="M 380 196 L 398 196 L 404 188 L 411 206 L 418 182 L 425 201 L 431 196 L 450 196" stroke="#404040" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>

  <!-- Gliding Pulse Wake & Beacon -->
  <rect x="34" y="194.5" width="70" height="3" rx="1.5" fill="url(#scanTrail)">
    <animate attributeName="x" values="34;740;34" dur="7s" repeatCount="indefinite"/>
  </rect>
  <circle cx="104" cy="196" r="3.5" fill="#fafafa">
    <animate attributeName="cx" values="104;810;104" dur="7s" repeatCount="indefinite"/>
  </circle>
  <circle cx="104" cy="196" r="8" stroke="#a3a3a3" stroke-width="1" opacity="0.6">
    <animate attributeName="cx" values="104;810;104" dur="7s" repeatCount="indefinite"/>
    <animate attributeName="r" values="5;12;5" dur="1.8s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.7;0.1;0.7" dur="1.8s" repeatCount="indefinite"/>
  </circle>

  <text x="34" y="218" fill="#525252" font-family="Consolas, SF Mono, monospace" font-size="10.5">52w ago</text>
  <text x="422" y="218" text-anchor="middle" fill="#737373" font-family="Consolas, SF Mono, monospace" font-size="10.5">commit signal</text>
  <text x="810" y="218" text-anchor="end" fill="#525252" font-family="Consolas, SF Mono, monospace" font-size="10.5">now</text>
</svg>
"""


if __name__ == "__main__":
    data = fetch_all()
    os.makedirs("assets", exist_ok=True)
    with open("assets/stats.svg", "w", encoding="utf-8") as f:
        f.write(
            render_stats_svg(
                data["merged_prs"],
                data["repos"],
                data["contributions"],
                data["stars"],
            )
        )
    with open("assets/merged-prs.svg", "w", encoding="utf-8") as f:
        f.write(render_merged_prs_svg(data["repo_counts"]))
    with open("assets/contributions.svg", "w", encoding="utf-8") as f:
        f.write(render_contributions_svg(data["contributions"], data["cells"]))
