"""Rewrite the Kaggle block in README.md and write data/kaggle.json from the Kaggle API.

Auth: KAGGLE_API_TOKEN env var (CI) or ~/.kaggle/access_token (local).
"""
import json
import pathlib
import re
from datetime import datetime, timezone

from kaggle.api.kaggle_api_extended import KaggleApi

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
JSON_OUT = ROOT / "data" / "kaggle.json"
EXCLUDE = {"kaggriculture"}

api = KaggleApi()
api.authenticate()
resp = api.competitions_list(group="entered")
comps = getattr(resp, "competitions", resp)

today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
rows = []
for c in comps:
    rank, teams = int(c.user_rank or 0), int(c.team_count or 0)
    if rank <= 0 or teams <= 0:
        continue
    slug = str(c.ref).rstrip("/").split("/")[-1]
    if slug in EXCLUDE:
        continue
    rows.append({
        "slug": slug,
        "title": c.title,
        "description": c.description,
        "category": c.category,
        "reward": c.reward,
        "deadline": str(c.deadline)[:10],
        "rank": rank,
        "teams": teams,
        "url": f"https://www.kaggle.com/competitions/{slug}",
    })

rows.sort(key=lambda r: r["rank"] / r["teams"])

# 1. Write public JSON feed consumed live by the portfolio site (zero rebuilds needed)
JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
JSON_OUT.write_text(
    json.dumps({"username": "jaygautam007", "updated": today, "competitions": rows}, indent=2) + "\n"
)

# 2. Update README.md table
lines = ["| Competition | Rank | Standing | Status |", "|:--|--:|:-:|:--|"]
for r in rows:
    status = (
        f"Live · ends {datetime.strptime(r['deadline'], '%Y-%m-%d'):%d %b %Y}"
        if r["deadline"] >= today
        else "Final"
    )
    lines.append(
        f"| **[{r['title']}]({r['url']})** | **#{r['rank']:,}** of {r['teams']:,} | Top {max(1, -(-r['rank'] * 100 // r['teams']))}% | {status} |"
    )
lines.append("")
lines.append(
    f"<sub>Public-leaderboard ranks, refreshed daily from the Kaggle API · last updated {datetime.now(timezone.utc):%d %b %Y}</sub>"
)

block = "\n".join(lines)
text = README.read_text()
new = re.sub(
    r"<!-- KAGGLE:START -->.*?<!-- KAGGLE:END -->",
    lambda m: "<!-- KAGGLE:START -->\n" + block + "\n<!-- KAGGLE:END -->",
    text,
    flags=re.S,
)
README.write_text(new)
print(f"updated README.md and data/kaggle.json ({len(rows)} competitions)")
