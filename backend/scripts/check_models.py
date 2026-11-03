"""Which models can this key actually call? Run before choosing LLM_MODEL_FAST / LLM_MODEL_SMART chains.

    python -m scripts.check_models [model ...]      (from backend/)

Lists the key's generateContent models (Gemini) and sends one tiny request to each configured chain model.
Each probe uses one request of that model's daily quota.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.llm.providers import models_for  # noqa: E402


def main() -> int:
    if settings.llm_provider != "gemini" or not settings.llm_api_key:
        print("Set LLM_PROVIDER=gemini and LLM_API_KEY in .env first.")
        return 1
    from google import genai
    client = genai.Client(api_key=settings.llm_api_key)
    names = sorted(m.name.removeprefix("models/") for m in client.models.list()
                   if "generateContent" in (getattr(m, "supported_actions", None) or []))
    print("models this key lists for generateContent:")
    for n in names:
        print("  ", n)
    probe = sys.argv[1:] or list(dict.fromkeys(models_for("fast") + models_for("smart")))
    print("\nprobing configured chain:")
    ok = 0
    for m in probe:
        try:
            r = client.models.generate_content(model=m, contents="Reply with the single word OK.")
            print(f"   OK    {m}: {(r.text or '').strip()[:20]}")
            ok += 1
        except Exception as exc:  # noqa: BLE001
            print(f"   FAIL  {m}: {str(exc)[:140]}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
