"""ResumeParser: parse(file_bytes, filename) -> ParsedResume.

PORTED / ADAPTED from ResumeDOG (see docs/PORTING_LOG.md):
* extract_text dispatch and TXT decode cascade: `vendor/rw/services/parser_service.py:54, 1738`
* the two-column split idea: `parser_service.py:627 _extract_page_columnaware` (re-done on pdfplumber words)
* DOCX paragraphs + tab-joined tables: `parser_service.py:820-850` (python-docx path only, no LibreOffice)
* text-layer guard (cid / tofu ratio): `services/textlayer.py:23-129`

NEW for Career Setu: hidden-text stripping. Resume text is untrusted (spec 6.4, 12.4): white text, text under
2 pt, text outside the page box (PDF) and hidden / white runs (DOCX) are removed from the text the app uses
and returned separately in `hidden_text`, so an instruction smuggled in that way never reaches scoring or the LLM.
"""
from __future__ import annotations

import io
import logging
import re
import zipfile
from dataclasses import asdict, dataclass, field

from ..llm.language import detect_lang
from .sections import contact_facts, detect_sections
from .text_clean import clean_text

logger = logging.getLogger(__name__)

MAX_PAGES = 10
_CID_RE = re.compile(r"\(cid:\d+\)")
_TOFU = "□�"
MIN_HIDDEN_FONT_PT = 2.0
MIN_UNMAPPED_GLYPHS = 10


class ParseError(ValueError):
    """The file could not be read as a resume (code is an error code for the API)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


@dataclass
class ParsedResume:
    raw_text: str
    lines: list[str]
    sections: dict[str, str]
    detected_lang: str
    file_type: str
    page_count: int = 1
    hidden_text: list[str] = field(default_factory=list)
    has_tables: bool = False
    has_images: bool = False
    unreadable_reasons: list[str] = field(default_factory=list)
    contact: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        d = asdict(self)
        d.pop("raw_text")
        d.pop("lines")
        return d


class ResumeParser:
    """Deterministic text extraction from PDF, DOCX and TXT. No AI here."""

    SUPPORTED = ("pdf", "docx", "txt")

    def parse(self, file_bytes: bytes, filename: str) -> ParsedResume:
        ext = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
        if ext not in self.SUPPORTED:
            raise ParseError("unsupported_type", f"unsupported file type: .{ext}")
        if not file_bytes:
            raise ParseError("empty_file")
        if ext == "pdf":
            if not file_bytes.startswith(b"%PDF"):
                raise ParseError("bad_file", "not a PDF")
            text, meta = self._pdf(file_bytes)
        elif ext == "docx":
            if not zipfile.is_zipfile(io.BytesIO(file_bytes)):
                raise ParseError("bad_file", "not a DOCX")
            text, meta = self._docx(file_bytes)
        else:
            text, meta = self._txt(file_bytes), {}
        text = clean_text(text)
        if len(text.strip()) < 20 and not meta.get("unreadable_reasons"):
            meta.setdefault("unreadable_reasons", []).append("almost no extractable text (scanned image?)")
        lines = text.split("\n")
        hidden = [h for h in (clean_text(x) for x in meta.get("hidden_text", [])) if h]
        return ParsedResume(
            raw_text=text,
            lines=lines,
            sections=detect_sections(text),
            detected_lang=detect_lang(text),
            file_type=ext,
            page_count=meta.get("page_count", 1),
            hidden_text=hidden,
            has_tables=meta.get("has_tables", False),
            has_images=meta.get("has_images", False),
            unreadable_reasons=meta.get("unreadable_reasons", []),
            contact=contact_facts(text),
        )

    # ── PDF ─────────────────────────────────────────────────────────────────
    @staticmethod
    def _is_white(color) -> bool:
        if color is None:
            return False
        if isinstance(color, (int, float)):
            return float(color) >= 0.97
        vals = list(color) if isinstance(color, (list, tuple)) else []
        if len(vals) == 1:
            return float(vals[0]) >= 0.97
        if len(vals) == 3:
            return all(float(v) >= 0.97 for v in vals)
        if len(vals) == 4:  # CMYK: white is 0,0,0,0
            return all(float(v) <= 0.03 for v in vals)
        return False

    def _hidden_char(self, ch: dict, width: float, height: float) -> bool:
        if self._is_white(ch.get("non_stroking_color")):
            return True
        if float(ch.get("size") or 0) < MIN_HIDDEN_FONT_PT:
            return True
        x0, x1, top, bottom = ch.get("x0", 0), ch.get("x1", 0), ch.get("top", 0), ch.get("bottom", 0)
        return x1 < 0 or x0 > width or bottom < 0 or top > height

    @staticmethod
    def _column_split(page) -> float | None:
        """x where a two-column page splits, or None. Idea from ResumeDOG _extract_page_columnaware.

        Tries x = 20%..70% of the width and keeps the x that cuts the fewest words, provided at least 20% of the
        words sit on each side and the two sides overlap vertically for 30% of the page. One pass per candidate x
        over plain tuples (it used to build two word lists per candidate)."""
        words = [(float(w["x0"]), float(w["x1"]), float(w["top"]), float(w["bottom"])) for w in page.extract_words()]
        n = len(words)
        if n < 40:
            return None
        width, min_overlap = float(page.width), float(page.height) * 0.3
        best = None
        for i in range(20, 71, 2):
            x = width * (i / 100)
            crossing = nl = nr = 0
            ltop = rtop = float("inf")
            lbot = rbot = float("-inf")
            for x0, x1, top, bottom in words:
                if x1 <= x:
                    nl += 1
                    ltop, lbot = min(ltop, top), max(lbot, bottom)
                if x0 >= x:
                    nr += 1
                    rtop, rbot = min(rtop, top), max(rbot, bottom)
                if x0 < x < x1:
                    crossing += 1
            if crossing > n * 0.02 or nl < n * 0.2 or nr < n * 0.2:
                continue
            if min(lbot, rbot) - max(ltop, rtop) < min_overlap:
                continue
            if best is None or crossing < best[0]:
                best = (crossing, x)
        return best[1] if best else None

    def _pdf(self, data: bytes) -> tuple[str, dict]:
        import pdfplumber

        meta: dict = {"hidden_text": [], "has_tables": False, "has_images": False, "unreadable_reasons": []}
        pages_text: list[str] = []
        total_chars = total_cid = total_tofu = 0
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                meta["page_count"] = len(pdf.pages)
                if len(pdf.pages) > MAX_PAGES:
                    raise ParseError("too_many_pages", f"{len(pdf.pages)} pages (limit {MAX_PAGES})")
                for page in pdf.pages:
                    w, h = float(page.width), float(page.height)
                    # Decide hidden / visible once per character (it was re-tested three times per page).
                    chars = page.chars
                    hidden_ids = {id(c) for c in chars if self._hidden_char(c, w, h)}
                    hidden_chars = [c for c in chars if id(c) in hidden_ids]
                    visible_chars = [c for c in chars if id(c) not in hidden_ids]
                    visible = page.filter(lambda o: o.get("object_type") != "char" or id(o) not in hidden_ids) \
                        if hidden_ids else page
                    if hidden_chars:
                        hidden_page = page.filter(lambda o: o.get("object_type") == "char" and id(o) in hidden_ids)
                        try:
                            meta["hidden_text"].append(hidden_page.extract_text() or "".join(c["text"] for c in hidden_chars))
                        except Exception:  # noqa: BLE001
                            meta["hidden_text"].append("".join(c["text"] for c in hidden_chars))
                    split = self._column_split(visible)
                    if split:
                        left = visible.crop((0, 0, split, h)).extract_text() or ""
                        right = visible.crop((split, 0, w, h)).extract_text() or ""
                        txt = left + "\n" + right
                    else:
                        txt = visible.extract_text() or ""
                    # Visible characters only: hidden text must not move any metric (EN-2).
                    raw = "".join(c.get("text") or "" for c in visible_chars)
                    total_cid += len(_CID_RE.findall(raw))
                    total_chars += len(raw.strip())
                    total_tofu += sum(raw.count(t) for t in _TOFU)
                    pages_text.append(_CID_RE.sub("", txt))
                    # Table finding is the slowest step and needs ruling lines or boxes to find anything: skip it on
                    # pages without them, and once one table is known.
                    if not meta["has_tables"] and (page.lines or page.rects or page.curves) and page.find_tables():
                        meta["has_tables"] = True
                    if page.images:
                        meta["has_images"] = True
        except ParseError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("PDF extraction failed: %s", exc)
            raise ParseError("bad_file", f"PDF could not be read: {type(exc).__name__}") from exc
        # "Beyond a trace": a handful of unmapped bullet glyphs is not an unreadable text layer.
        if total_cid >= MIN_UNMAPPED_GLYPHS and total_chars and total_cid / total_chars * 1000 > 3.0:
            meta["unreadable_reasons"].append(f"{total_cid} unmapped glyphs")
        if total_chars and total_tofu / total_chars > 0.02:
            meta["unreadable_reasons"].append("tofu characters in the text layer")
        return "\n".join(pages_text), meta

    # ── DOCX ────────────────────────────────────────────────────────────────
    @staticmethod
    def _run_hidden(run) -> bool:
        font = run.font
        if font.hidden:
            return True
        try:
            if font.color is not None and font.color.rgb is not None and str(font.color.rgb).upper() in ("FFFFFF", "FEFEFE"):
                return True
        except Exception:  # noqa: BLE001 — theme colours raise on .rgb
            pass
        if font.size is not None and font.size.pt < MIN_HIDDEN_FONT_PT:
            return True
        return False

    def _docx(self, data: bytes) -> tuple[str, dict]:
        from docx import Document

        meta: dict = {"hidden_text": [], "has_tables": False, "has_images": False}
        try:
            doc = Document(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            raise ParseError("bad_file", f"DOCX could not be read: {type(exc).__name__}") from exc

        def para_text(p) -> str:
            visible, hidden = [], []
            for run in p.runs:
                (hidden if self._run_hidden(run) else visible).append(run.text)
            if hidden and "".join(hidden).strip():
                meta["hidden_text"].append("".join(hidden))
            return "".join(visible) if p.runs else p.text

        lines: list[str] = [para_text(p) for p in doc.paragraphs]
        for table in doc.tables:
            meta["has_tables"] = True
            for row in table.rows:
                cells = []
                for cell in row.cells:
                    cells.append(" ".join(para_text(p) for p in cell.paragraphs).strip())
                row_text = "  ".join(c for c in dict.fromkeys(cells) if c)
                if row_text:
                    lines.append(row_text)
        meta["has_images"] = bool(doc.inline_shapes)
        return "\n".join(lines), meta

    # ── TXT ─────────────────────────────────────────────────────────────────
    @staticmethod
    def _txt(data: bytes) -> str:
        for enc in ("utf-8", "utf-8-sig", "utf-16", "cp1252", "latin-1"):
            try:
                return data.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue
        raise ParseError("bad_file", "cannot decode text file")


def parse_plain_text(text: str) -> ParsedResume:
    """A pasted text profile treated like a resume (no-resume path)."""
    return ResumeParser().parse(text.encode("utf-8"), "profile.txt")
