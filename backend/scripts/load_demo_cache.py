"""Load the committed demo recording (db/seeds/demo_cache.json) into backend/var/demo_cache/.

    python -m scripts.load_demo_cache [path]        (from backend/)

Then start the API with LLM_DEMO_CACHE=replay: the recorded demo inputs are answered with zero API calls.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings  # noqa: E402
from app.llm import demo_cache  # noqa: E402


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "db" / "seeds" / "demo_cache.json"
    if not path.exists():
        print(f"{path} not found. Record one first: python -m scripts.record_demo")
        return 1
    n = demo_cache.import_file(path)
    print(f"loaded {n} recorded answers into {settings.demo_cache_dir}")
    if not n:
        print("The file has no entries yet: run python -m scripts.record_demo with a real LLM key.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
