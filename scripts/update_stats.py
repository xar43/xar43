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
    active_points: list[tuple[float, float, str]] = []
    cell_size = 11
    step = 15
    start_x = 34
    start_y = 58

    if cells:
        first_date = cells[0][0]
        days_since_sunday = (first_date.weekday() + 1) % 7
        first_sunday = date.fromordinal(first_date.toordinal() - days_since_sunday)
        max_col = max((d.toordinal() - first_sunday.toordinal()) // 7 for d, _ in cells)
        col_offset = max(0, max_col - 51)

        for d, level in cells:
            col = ((d.toordinal() - first_sunday.toordinal()) // 7) - col_offset
            if col < 0 or col >= 52:
                continue
            row = (d.weekday() + 1) % 7
            x = start_x + col * step
            y = start_y + row * step
            fill = palette.get(level, palette[0])
            if level > 0:
                active_points.append((x + cell_size / 2, y + cell_size / 2, fill))
            else:
                grid_rects.append(
                    f'  <rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" rx="2.5" fill="{fill}"/>'
                )

    # Build orthogonal Snake path through every active commit square in chronological order
    snake_svg = ""
    if len(active_points) >= 2:
        cum_dists = [0.0]
        path_cmds = [f"M {active_points[0][0]:.1f} {active_points[0][1]:.1f}"]
        prev_x, prev_y, _ = active_points[0]
        for cx, cy, _ in active_points[1:]:
            if cx != prev_x:
                path_cmds.append(f"H {cx:.1f}")
            if cy != prev_y:
                path_cmds.append(f"V {cy:.1f}")
            cum_dists.append(cum_dists[-1] + abs(cx - prev_x) + abs(cy - prev_y))
            prev_x, prev_y = cx, cy

        snake_path = " ".join(path_cmds)
        total_len = max(1.0, cum_dists[-1])
        dur = max(10.0, min(24.0, total_len / 95.0))

        # Render active squares that briefly flash white as the Snake passes through each one
        for idx, (cx, cy, base_fill) in enumerate(active_points):
            x = int(round(cx - cell_size / 2))
            y = int(round(cy - cell_size / 2))
            frac = cum_dists[idx] / total_len
            if frac <= 0.01:
                anim = (
                    f'    <animate attributeName="fill" values="#ffffff;#ffffff;{base_fill};{base_fill}" '
                    f'keyTimes="0;0.025;0.07;1" dur="{dur:.2f}s" repeatCount="indefinite"/>'
                )
            elif frac >= 0.98:
                anim = (
                    f'    <animate attributeName="fill" values="{base_fill};{base_fill};#ffffff;#ffffff" '
                    f'keyTimes="0;0.94;0.975;1" dur="{dur:.2f}s" repeatCount="indefinite"/>'
                )
            else:
                t1 = max(0.002, frac - 0.006)
                t2 = min(0.994, max(t1 + 0.003, frac + 0.004))
                t3 = min(0.997, max(t2 + 0.003, frac + 0.022))
                t4 = min(0.999, max(t3 + 0.003, frac + 0.055))
                anim = (
                    f'    <animate attributeName="fill" values="{base_fill};{base_fill};#ffffff;#ffffff;{base_fill};{base_fill}" '
                    f'keyTimes="0;{t1:.4f};{t2:.4f};{t3:.4f};{t4:.4f};1" dur="{dur:.2f}s" repeatCount="indefinite"/>'
                )
            grid_rects.append(
                f'  <rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" rx="2.5" fill="{base_fill}">\n'
                f"{anim}\n"
                f"  </rect>"
            )

        snake_svg = f"""
  <!-- Faint Grid Route Guide -->
  <path d="{snake_path}" stroke="#20242b" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>

  <!-- Snake Body Tail (Outer & Inner Monochrome Gradient Trail) -->
  <path d="{snake_path}" pathLength="1000" stroke="#737373" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="56 1056" opacity="0.55">
    <animate attributeName="stroke-dashoffset" values="56;-1000" dur="{dur:.2f}s" repeatCount="indefinite"/>
  </path>
  <path d="{snake_path}" pathLength="1000" stroke="#e5e5e5" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="26 1026" opacity="0.9">
    <animate attributeName="stroke-dashoffset" values="26;-1000" dur="{dur:.2f}s" repeatCount="indefinite"/>
  </path>

  <!-- Snake Head -->
  <rect x="-5.5" y="-5.5" width="11" height="11" rx="2.5" fill="#ffffff">
    <animateMotion path="{snake_path}" dur="{dur:.2f}s" repeatCount="indefinite" calcMode="paced"/>
  </rect>"""
    elif len(active_points) == 1:
        cx, cy, base_fill = active_points[0]
        x = int(round(cx - cell_size / 2))
        y = int(round(cy - cell_size / 2))
        grid_rects.append(
            f'  <rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" rx="2.5" fill="{base_fill}">\n'
            f'    <animate attributeName="fill" values="{base_fill};#ffffff;{base_fill}" dur="2s" repeatCount="indefinite"/>\n'
            f"  </rect>"
        )

    active_count = len(active_points)
    return f"""<svg width="850" height="206" viewBox="0 0 850 206" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="1" y="1" width="848" height="204" rx="12" fill="#0b0d10" stroke="#262626" stroke-width="1.5"/>

  <text x="34" y="36" fill="#fafafa" font-family="Segoe UI, Inter, sans-serif" font-size="17" font-weight="700">A year of commits in telemetry</text>
  <text x="810" y="36" text-anchor="end" fill="#737373" font-family="Consolas, SF Mono, monospace" font-size="12">{total:,} contributions · {active_count} active days</text>

{chr(10).join(grid_rects)}
{snake_svg}

  <text x="34" y="186" fill="#525252" font-family="Consolas, SF Mono, monospace" font-size="10.5">52w ago</text>
  <text x="422" y="186" text-anchor="middle" fill="#737373" font-family="Consolas, SF Mono, monospace" font-size="10.5">streak snake · tracing active commits</text>
  <text x="810" y="186" text-anchor="end" fill="#525252" font-family="Consolas, SF Mono, monospace" font-size="10.5">now</text>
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
