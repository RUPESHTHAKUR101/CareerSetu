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
import json
import logging
import os
import re
import signal
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..llm.language import detect_lang
from .sections import contact_facts, detect_sections
from .text_clean import clean_text, looks_like_legacy_font

logger = logging.getLogger(__name__)

MAX_PAGES = 10
_CID_RE = re.compile(r"\(cid:\d+\)")
_TOFU = "□�"
MIN_HIDDEN_FONT_PT = 2.0
MIN_UNMAPPED_GLYPHS = 10
# A small file can unpack to gigabytes (a "zip bomb"), so limits apply to what is inside, not only the upload's size.
MAX_DOCX_PART = 25 * 1024 * 1024
MAX_DOCX_TOTAL = 60 * 1024 * 1024
MAX_DOCX_ENTRIES = 2000
MAX_TEXT_CHARS = 120_000       # far beyond any real resume
PARSE_TIMEOUT_S = 40
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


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
            self._check_docx_size(file_bytes)
            text, meta = self._docx(file_bytes)
        else:
            text, meta = self._txt(file_bytes), {}
        if looks_like_legacy_font(text[:MAX_TEXT_CHARS]):
            raise ParseError("legacy_font", "text is in an old non-Unicode font")
        text = clean_text(text[:MAX_TEXT_CHARS * 2])[:MAX_TEXT_CHARS]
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

    @staticmethod
    def _is_dark(color) -> bool:
        """Is this fill colour dark enough for white text on it to be readable?"""
        if color is None:
            return True     # the PDF default fill is black
        try:
            vals = [float(v) for v in (color if isinstance(color, (list, tuple)) else [color])]
        except (TypeError, ValueError):
            return False
        if len(vals) == 1:
            return vals[0] < 0.5
        if len(vals) == 3:
            return 0.299 * vals[0] + 0.587 * vals[1] + 0.114 * vals[2] < 0.5
        if len(vals) == 4:  # CMYK
            return (1 - vals[3]) * (1 - (0.299 * vals[0] + 0.587 * vals[1] + 0.114 * vals[2])) < 0.5
        return False

    def _fills(self, page) -> list[tuple[float, float, float, float, bool]]:
        """Filled shapes in drawing order: (x0, top, x1, bottom, is dark)."""
        return [(float(o["x0"]), float(o["top"]), float(o["x1"]), float(o["bottom"]), self._is_dark(o.get("non_stroking_color")))
                for o in [*page.rects, *page.curves] if o.get("fill")]

    @staticmethod
    def _on_dark(ch: dict, fills: list) -> bool:
        cx, cy = (ch.get("x0", 0) + ch.get("x1", 0)) / 2, (ch.get("top", 0) + ch.get("bottom", 0)) / 2
        for x0, top, x1, bottom, dark in reversed(fills):      # the last shape drawn is the one on top
            if x0 <= cx <= x1 and top <= cy <= bottom:
                return dark
        return False

    def _hidden_char(self, ch: dict, width: float, height: float, fills: list | None = None) -> bool:
        # White text is hidden on a white page, but readable on a dark sidebar, which many resume templates use.
        if self._is_white(ch.get("non_stroking_color")) and not self._on_dark(ch, fills or []):
            return True
        if float(ch.get("size") or 0) < MIN_HIDDEN_FONT_PT:
            return True
        x0, x1, top, bottom = ch.get("x0", 0), ch.get("x1", 0), ch.get("top", 0), ch.get("bottom", 0)
        return x1 < 0 or x0 > width or bottom < 0 or top > height

    @staticmethod
    def _sidebar_edge(fills: list, width: float, height: float) -> float | None:
        """x of a coloured sidebar's edge: the clearest sign of two columns, even when the sidebar holds few words."""
        for x0, top, x1, bottom, _dark in fills:
            if bottom - top < height * 0.6:
                continue
            if x0 <= width * 0.03 and width * 0.15 <= x1 <= width * 0.45:
                return x1
            if x1 >= width * 0.97 and width * 0.55 <= x0 <= width * 0.85:
                return x0
        return None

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
                    fills = self._fills(page)
                    hidden_ids = {id(c) for c in chars if self._hidden_char(c, w, h, fills)}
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
                    split = self._sidebar_edge(fills, w, h) or self._column_split(visible)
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

    @staticmethod
    def _check_docx_size(data: bytes) -> None:
        """Refuse a file that would unpack to far more than any resume, before anything is unpacked."""
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                infos = z.infolist()
        except zipfile.BadZipFile as exc:
            raise ParseError("bad_file", "not a DOCX") from exc
        if (len(infos) > MAX_DOCX_ENTRIES or sum(i.file_size for i in infos) > MAX_DOCX_TOTAL
                or any(i.file_size > MAX_DOCX_PART for i in infos)):
            raise ParseError("bad_file", "DOCX unpacks to too much data")

    def _docx(self, data: bytes) -> tuple[str, dict]:
        from docx import Document
        from docx.text.run import Run

        meta: dict = {"hidden_text": [], "has_tables": False, "has_images": False}
        try:
            doc = Document(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            raise ParseError("bad_file", f"DOCX could not be read: {type(exc).__name__}") from exc

        def runs_of(el):
            # Text also sits inside links, tracked insertions and content controls, which paragraph.runs leaves out.
            for child in el:
                if child.tag == _W + "r":
                    yield child
                elif child.tag in (_W + "hyperlink", _W + "ins", _W + "smartTag", _W + "sdt", _W + "sdtContent", _W + "fldSimple"):
                    yield from runs_of(child)

        def boxes_of(el):
            # Word stores a text box twice (modern and fallback): read one copy only.
            for child in el:
                if child.tag == _MC_FALLBACK:
                    continue
                if child.tag == _W + "txbxContent":
                    yield child
                else:
                    yield from boxes_of(child)

        def para_text(p) -> str:
            visible, hidden = [], []
            for r in runs_of(p):
                run = Run(r, None)
                (hidden if self._run_hidden(run) else visible).append(run.text)
            if hidden and "".join(hidden).strip():
                meta["hidden_text"].append("".join(hidden))
            return "".join(visible)

        def table_lines(tbl) -> list[str]:
            meta["has_tables"] = True
            out: list[str] = []
            for tr in tbl.iterchildren(_W + "tr"):
                cells = []
                for tc in tr.iterchildren(_W + "tc"):
                    cell: list[str] = []
                    read(tc, cell)
                    cells.append([ln.strip() for ln in cell if ln.strip()])
                if any(len(c) >= 3 for c in cells):
                    # A table used for page layout: its cells hold whole sections, so keep their lines apart.
                    for c in cells:
                        out.extend(c)
                else:
                    row_text = "  ".join(c for c in dict.fromkeys(" ".join(x) for x in cells) if c)
                    if row_text:
                        out.append(row_text)
            return out

        def read(parent, out: list[str]) -> None:
            for el in parent:
                if el.tag == _W + "p":
                    out.append(para_text(el))
                    for box in boxes_of(el):
                        read(box, out)
                elif el.tag == _W + "tbl":
                    out.extend(table_lines(el))
                elif el.tag == _W + "sdt":
                    content = el.find(_W + "sdtContent")
                    if content is not None:
                        read(content, out)

        def margin_lines(attrs: tuple[str, ...]) -> list[str]:
            # Contact details are often only in the page header.
            out: list[str] = []
            for section in doc.sections:
                for attr in attrs:
                    part = getattr(section, attr)
                    if not part.is_linked_to_previous:
                        read(part._element, out)
            return [ln for ln in dict.fromkeys(out) if ln.strip()]

        try:
            lines: list[str] = margin_lines(("first_page_header", "header", "even_page_header"))
            read(doc.element.body, lines)
            lines.extend(margin_lines(("first_page_footer", "footer", "even_page_footer")))
        except ParseError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("DOCX extraction failed: %s", exc)
            raise ParseError("bad_file", f"DOCX could not be read: {type(exc).__name__}") from exc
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


def _kill_tree(proc: subprocess.Popen) -> None:
    """Stop the process and anything it started: on Windows a virtual environment's python.exe is only a launcher, so
    killing it alone would leave the real parser running."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
    else:
        os.killpg(proc.pid, signal.SIGKILL)
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def safe_parse(data: bytes, filename: str) -> ParsedResume:
    """Parse an uploaded file in its own short-lived process. A malicious or broken file can then use up only that
    process: it is stopped after PARSE_TIMEOUT_S and the API keeps serving everyone else."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ResumeParser.SUPPORTED:
        raise ParseError("unsupported_type", f"unsupported file type: .{ext}")
    backend_dir = Path(__file__).resolve().parents[2]
    # Files, not pipes: a pipe held open by a stuck process would make this function wait forever.
    with tempfile.TemporaryFile() as stdin, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        stdin.write(data)
        stdin.seek(0)
        proc = subprocess.Popen([sys.executable, "-m", "app.parsers.worker", f"resume.{ext}"], stdin=stdin, stdout=stdout, stderr=stderr,
                                cwd=backend_dir, env={**os.environ, "PYTHONIOENCODING": "utf-8"}, start_new_session=os.name != "nt")
        try:
            code = proc.wait(timeout=PARSE_TIMEOUT_S)
        except subprocess.TimeoutExpired as exc:
            _kill_tree(proc)
            logger.warning("resume parsing stopped after %s s", PARSE_TIMEOUT_S)
            raise ParseError("bad_file", "the file took too long to read") from exc
        stdout.seek(0)
        stderr.seek(0)
        output, errors = stdout.read(), stderr.read()
    if code != 0:
        logger.warning("resume parser process failed: %s", errors[-300:].decode("utf-8", "replace"))
        raise ParseError("bad_file", "the file could not be read")
    out = json.loads(output.decode("utf-8"))
    if out.get("error"):
        raise ParseError(out["error"], out.get("detail") or "")
    return ParsedResume(**out["parsed"])


def parse_plain_text(text: str) -> ParsedResume:
    """A pasted text profile treated like a resume (no-resume path)."""
    return ResumeParser().parse(text.encode("utf-8"), "profile.txt")
