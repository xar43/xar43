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


def fetch_contributions_public(username: str) -> int:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "profile-stats-updater"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8", errors="ignore")
    match = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", html)
    if match:
        return int(match.group(1).replace(",", ""))
    return 0


def fetch_stats() -> tuple[int, int, int, int]:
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
        f"https://api.github.com/search/issues?q=is:pr+author:{USERNAME}+is:merged&per_page=1"
    )
    merged_prs = int(pr_search["total_count"])

    contributions = fetch_contributions_public(USERNAME)
    return merged_prs, repos_count, contributions, stars


def render_svg(merged_prs: int, repos: int, contributions: int, stars: int) -> str:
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


if __name__ == "__main__":
    stats = fetch_stats()
    os.makedirs("assets", exist_ok=True)
    with open("assets/stats.svg", "w", encoding="utf-8") as f:
        f.write(render_svg(*stats))
