"""Refresh market snapshots: recompute each role's skill weights from job postings (within +/-30% of the baseline).

    python -m scripts.market_refresh                       # the labelled sample corpus (offline, for the demo)
    python -m scripts.market_refresh --file postings.csv   # your own CSV/JSON export (role,title,text[,url])
    python -m scripts.market_refresh --rss feeds.json      # {"Role title_en": ["https://.../feed.xml", ...]}
    python -m scripts.market_refresh --api                 # Adzuna free API, only when ADZUNA_APP_ID/KEY are set

Only sanctioned sources: official/public-sector notices, career pages and APIs whose terms permit it. Never Naukri,
LinkedIn, Indeed, Hirect or any site whose terms forbid automated access (those hosts are refused in code).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.config import REPO_ROOT  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.models import Role  # noqa: E402
from app.services import market  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", type=Path)
    ap.add_argument("--rss", type=Path)
    ap.add_argument("--api", action="store_true")
    a = ap.parse_args()
    adapters: list = []
    if a.file:
        adapters.append(market.FileAdapter(a.file))
    if a.rss:
        adapters.append(market.RssAdapter(json.loads(a.rss.read_text(encoding="utf-8"))))
    with SessionLocal() as db:
        roles = list(db.execute(select(Role)).scalars())
        if a.api:
            api = market.ApiAdapter(r.title_en for r in roles)
            if not api.active:
                print("ADZUNA_APP_ID / ADZUNA_APP_KEY not set: the API adapter is off.")
            else:
                adapters.append(api)
        if not adapters:
            adapters.append(market.FileAdapter(REPO_ROOT / "db" / "seeds" / "market_corpus.json", sample=True))
        snaps = market.refresh(db, adapters, roles)
        names = {r.id: r.title_en for r in roles}
        for s in snaps:
            moved = [x for x in s.skills if not x.get("extra") and x["weight"] != x["base_weight"]]
            print(f"{names[s.role_id]:<34} {s.sample_size:>3} postings  config v{s.config_version}  "
                  f"{len(moved)} weights moved{'  [SAMPLE]' if s.is_sample else ''}")
    print(f"{len(snaps)} snapshots saved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
