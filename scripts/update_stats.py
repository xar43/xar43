import json
import os
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "xar43")
TOKEN = os.environ["GITHUB_TOKEN"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    pullRequests(states: MERGED) {
      totalCount
    }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER) {
      totalCount
      nodes {
        stargazerCount
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
      }
    }
  }
}
"""


def fetch_stats() -> tuple[int, int, int, int]:
    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "profile-stats-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode())

    user = data["data"]["user"]
    merged_prs = user["pullRequests"]["totalCount"]
    repos = user["repositories"]["totalCount"]
    contributions = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    stars = sum(node["stargazerCount"] for node in user["repositories"]["nodes"])
    return merged_prs, repos, contributions, stars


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
