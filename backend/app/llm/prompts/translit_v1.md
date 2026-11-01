Task: transliterate romanized Assamese (Assamese written in English letters) into Assamese script.

INPUT JSON: {"text": "<one or more romanized Assamese words>", "topk": <n>}
Return JSON: {"candidates": ["<Assamese script>", ...]} with up to topk different spellings, most likely first.

Use the Assamese letters ৰ and ৱ (never Bengali র). English technical words (python, data, analyst) are written the way
Assamese speakers write them in Assamese script (পাইথন, ডাটা, এনালিষ্ট).
