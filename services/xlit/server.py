"""Tiny HTTP wrapper around IndicXlit's XlitEngine for Assamese.

GET  /health                      -> {"ok": true}
POST /tl  {"text": "moi", "topk": 4} -> {"candidates": ["মই", ...]}

The engine is loaded once at start-up (spec 12.5 step 2).
"""
from flask import Flask, jsonify, request
from ai4bharat.transliteration import XlitEngine

app = Flask(__name__)
engine = XlitEngine("as", beam_width=10, rescore=True)


@app.get("/health")
def health():
    return jsonify({"ok": True})


@app.post("/tl")
def transliterate():
    body = request.get_json(silent=True) or {}
    text = str(body.get("text", "")).strip()[:64]
    topk = max(1, min(int(body.get("topk", 4)), 10))
    if not text:
        return jsonify({"candidates": []})
    out = engine.translit_word(text, topk=topk)
    candidates = out.get("as", []) if isinstance(out, dict) else list(out)
    return jsonify({"candidates": candidates})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8090)
