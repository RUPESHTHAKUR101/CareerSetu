# IndicXlit (AI4Bharat, MIT licence) Roman -> Assamese transliteration sidecar.
# ai4bharat-transliteration depends on fairseq, which does not build on Python 3.12,
# so it runs here on Python 3.9 and the FastAPI backend calls it over HTTP.
FROM python:3.9-slim

RUN apt-get update && apt-get install -y --no-install-recommends build-essential git curl \
    && rm -rf /var/lib/apt/lists/*

# fairseq 0.12.x metadata is rejected by pip >= 24.1
RUN pip install --no-cache-dir "pip==24.0" \
 && pip install --no-cache-dir torch==2.0.1 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir "numpy<2" ai4bharat-transliteration flask

WORKDIR /app
COPY server.py /app/server.py

# Download and warm the Assamese model at build time so the container works offline.
RUN python -c "from ai4bharat.transliteration import XlitEngine; e=XlitEngine('as', beam_width=10, rescore=True); print(e.translit_word('assam', topk=4))"

EXPOSE 8090
CMD ["python", "/app/server.py"]
