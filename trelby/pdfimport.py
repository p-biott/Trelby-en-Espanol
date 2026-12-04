import os
import re
import shutil
import subprocess
import zlib
from collections import Counter
from typing import Dict, List, Optional, Tuple

import trelby.screenplay as screenplay
import trelby.util as util
from trelby.line import Line

MAX_PDF_BYTES = 50 * 1024 * 1024
MAX_STREAM_DECOMPRESSED = 20 * 1024 * 1024
MAX_TOTAL_DECOMPRESSED = 80 * 1024 * 1024
PDF_SUBPROCESS_TIMEOUT = 30

_SCENE_NUM_PREFIX_RE = re.compile(r"^(\d+[A-Za-z]?[\.\)\-]?)\s+")
_SCENE_HEADING_RE = re.compile(
    r"^(?:"
    r"(?:INT|EXT)\.\s*/\s*(?:EXT|INT)\.|"
    r"(?:INT|EXT)\s*/\s*(?:EXT|INT)\b\.?|"
    r"I\s*/\s*E\.?(?:\s|$)|"
    r"(?:INT|EXT)\.(?:\s|$|-|/)|"
    r"(?:INT|EXT)\s*-\s*|"
    r"(?:INTERIOR|EXTERIOR)\b"
    r")",
    re.IGNORECASE,
)
_SCENE_BARE_PREFIX_RE = re.compile(r"^(?:INT|EXT)\s+\S")
_SCENE_TRAILING_NUM_RE = re.compile(r"\s{2,}\d+[A-Za-z]?\.?$")

_PAGE_NUM_RE = re.compile(
    r"^(?:-\s*)?\d+\.?(?:\s*-)?$|^(?:p[aá]g(?:ina)?\.?|page)\s*\d+(?:\s*/\s*\d+)?\.?$",
    re.IGNORECASE,
)
_CONT_MARKER_RE = re.compile(
    r"^(?:\(\s*(?:MORE|M[AÁ]S|CONTINUED|CONTIN[UÚ]A)\s*\)|"
    r"(?:CONTINUED|CONTIN[UÚ]A)\s*:?(?:\s*\(\d+\))?)$",
    re.IGNORECASE,
)
_TRANSITION_KNOWN_RE = re.compile(
    r"^(?:"
    r"(?:CORTA|CORTE|DISUELVE|FUNDE|FUNDIDO|ENCADENA|PASA)\s+A(?:\s+\w+)*:?|"
    r"FUNDE\s+(?:DESDE|A)\s+NEGRO\.?:?|"
    r"FUNDIDO\s+(?:DE\s+ENTRADA|DE\s+SALIDA|A\s+NEGRO)\.?|"
    r"A\s+NEGRO\.?|"
    r"(?:FADE\s+IN|FADE\s+OUT|FADE\s+TO\s+BLACK|FADE\s+TO)\.?.*|"
    r"(?:CUT|SMASH\s+CUT|MATCH\s+CUT|JUMP\s+CUT|DISSOLVE|WIPE|IRIS\s+IN|IRIS\s+OUT)\s+TO:.*|"
    r"INTERCUT:?|"
    r"(?:FIN|THE\s+END)\.?$"
    r")$",
    re.IGNORECASE,
)
_ACT_BREAK_RE = re.compile(
    r"^(?:(?:FIN\s+DEL\s+|END\s+OF\s+)?(?:ACTO|ACT)\s+[A-Z0-9]+|PR[OÓ]LOGO|EP[IÍ]LOGO|TEASER|TAG)\.?$",
    re.IGNORECASE,
)
_CHAR_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")
_CHAR_CONTD_RE = re.compile(r"\s*\(\s*CONT(?:'D|\.|IN[UÚ]A)\s*\)\s*$", re.IGNORECASE)
_CHAR_ABBREV_END_RE = re.compile(
    r"\b(?:SR|SRA|SRTA|DR|DRA|PROF|LIC|ING|CAP|TTE|SGTO|GRAL|MR|MRS|MS|ST)\.$"
)
_HAS_LETTER_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]")
_HAS_LOWER_RE = re.compile(r"[a-záéíóúüñ]")

_OBJ_RE = re.compile(rb"(\d+)\s+\d+\s+obj\b(.*?)endobj", re.DOTALL)
_STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\n?endstream", re.DOTALL)
_PDF_TOKEN_RE = re.compile(
    rb"""
    \((?:\\.|[^\\()])*\) |
    <[0-9A-Fa-f\s]*> |
    \[ | \] |
    /[^\s<>\[\]()/{}%]+ |
    [+-]?(?:\d+\.?\d*|\.\d+) |
    [A-Za-z'\"*]+
    """,
    re.VERBOSE | re.DOTALL,
)


def _decompress_flate(data: bytes, max_size: int) -> bytes:
    decomp = zlib.decompressobj()
    out = decomp.decompress(data, max_size + 1)
    if len(out) > max_size:
        raise ValueError("PDF stream exceeds safety size limit")
    tail = decomp.flush(max_size + 1 - len(out))
    out += tail
    if len(out) > max_size:
        raise ValueError("PDF stream exceeds safety size limit")
    return out


def _decode_pdf_literal(token: bytes) -> bytes:
    inner = token[1:-1]
    out = bytearray()
    i = 0
    n = len(inner)
    escape_map = {
        ord("n"): 10,
        ord("r"): 13,
        ord("t"): 9,
        ord("b"): 8,
        ord("f"): 12,
        ord("("): ord("("),
        ord(")"): ord(")"),
        ord("\\"): ord("\\"),
    }
    while i < n:
        ch = inner[i]
        if ch == ord("\\") and i + 1 < n:
            nxt = inner[i + 1]
            if nxt in escape_map:
                out.append(escape_map[nxt])
                i += 2
            elif nxt == 13:
                i += 3 if (i + 2 < n and inner[i + 2] == 10) else 2
            elif nxt == 10:
                i += 2
            elif 48 <= nxt <= 55:
                oct_digits = bytes([nxt])
                i += 2
                for _ in range(2):
                    if i < n and 48 <= inner[i] <= 55:
                        oct_digits += bytes([inner[i]])
                        i += 1
                    else:
                        break
                out.append(int(oct_digits, 8) & 0xFF)
            else:
                out.append(nxt)
                i += 2
        else:
            out.append(ch)
            i += 1
    return bytes(out)


def _decode_hex_bytes(token: bytes) -> bytes:
    hex_str = re.sub(rb"\s+", b"", token[1:-1])
    if len(hex_str) % 2 == 1:
        hex_str += b"0"
    try:
        return bytes.fromhex(hex_str.decode("ascii"))
    except ValueError:
        return b""


def _decode_utf16_hex(hex_bytes: bytes) -> str:
    raw = _decode_hex_bytes(b"<" + hex_bytes + b">")
    if not raw:
        return ""
    if len(raw) >= 2 and len(raw) % 2 == 0:
        try:
            return raw.decode("utf-16-be")
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1", errors="replace")


def _parse_tounicode_cmap(cmap_data: bytes) -> Tuple[Dict[int, str], int]:
    mapping: Dict[int, str] = {}
    code_len = 1

    for block in re.findall(rb"beginbfchar\s*(.*?)\s*endbfchar", cmap_data, re.DOTALL):
        for src_h, dst_h in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            code_len = max(code_len, len(src_h) // 2)
            mapping[int(src_h, 16)] = _decode_utf16_hex(dst_h)

    for block in re.findall(rb"beginbfrange\s*(.*?)\s*endbfrange", cmap_data, re.DOTALL):
        for m in re.finditer(
            rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(?:<([0-9A-Fa-f]+)>|\[(.*?)\])",
            block,
            re.DOTALL,
        ):
            start = int(m.group(1), 16)
            end = int(m.group(2), 16)
            code_len = max(code_len, len(m.group(1)) // 2)
            if end - start > 4096:
                continue
            if m.group(3) is not None:
                dst_base = int(m.group(3), 16)
                for offset in range(end - start + 1):
                    try:
                        mapping[start + offset] = chr(dst_base + offset)
                    except ValueError:
                        pass
            elif m.group(4) is not None:
                entries = re.findall(rb"<([0-9A-Fa-f]+)>", m.group(4))
                for offset, dst_h in enumerate(entries):
                    if start + offset <= end:
                        mapping[start + offset] = _decode_utf16_hex(dst_h)

    return mapping, code_len


def _decode_pdf_text(raw: bytes, cmap_info: Optional[Tuple[Dict[int, str], int]]) -> str:
    if not raw:
        return ""
    if cmap_info and cmap_info[0]:
        mapping, code_len = cmap_info
        chars: List[str] = []
        step = 2 if (code_len >= 2 and len(raw) % 2 == 0) else 1
        i = 0
        matched = False
        while i < len(raw):
            code = int.from_bytes(raw[i : i + step], "big")
            if code in mapping:
                chars.append(mapping[code])
                matched = True
            elif step == 1 and 32 <= code <= 126:
                chars.append(chr(code))
            i += step
        if matched:
            return "".join(chars)
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    return raw.decode("cp1252", errors="replace")


def _extract_stream_data(body: bytes, total_budget: List[int]) -> Optional[bytes]:
    m = _STREAM_RE.search(body)
    if not m:
        return None
    dict_part = body[: m.start()]
    raw = m.group(1)
    if b"/FlateDecode" in dict_part:
        if total_budget[0] <= 0:
            return None
        limit = min(MAX_STREAM_DECOMPRESSED, total_budget[0])
        try:
            data = _decompress_flate(raw, limit)
        except (zlib.error, ValueError):
            return None
        total_budget[0] -= len(data)
        return data
    if b"/Filter" in dict_part:
        return None
    return raw


def _parse_page_content(
    content: bytes,
    font_cmaps: Dict[bytes, Tuple[Dict[int, str], int]],
    fallback_cmap: Optional[Tuple[Dict[int, str], int]],
) -> str:
    tokens = _PDF_TOKEN_RE.findall(content)
    in_text = False
    tx = 0.0
    ty = 0.0
    line_x = 0.0
    line_y = 0.0
    leading = 12.0
    font_size = 12.0
    cur_font: Optional[bytes] = None
    operands: List[bytes] = []
    fragments: List[Tuple[float, float, str, float]] = []

    def cur_cmap():
        if cur_font and cur_font in font_cmaps:
            return font_cmaps[cur_font]
        return fallback_cmap

    def emit(text: str):
        nonlocal tx
        if text:
            fragments.append((ty, tx, text, font_size))
            tx += len(text) * (font_size * 0.6)

    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok == b"[":
            arr: List[bytes] = []
            i += 1
            while i < n and tokens[i] != b"]":
                arr.append(tokens[i])
                i += 1
            operands.append(b"__ARR__")
            operands.append(arr)  # type: ignore[arg-type]
            i += 1
            continue

        if (
            tok.startswith(b"(")
            or tok.startswith(b"<")
            or tok.startswith(b"/")
            or tok[0:1] in b"+-0123456789."
        ):
            operands.append(tok)
            i += 1
            continue

        op = tok
        if op == b"BT":
            in_text = True
            tx = ty = line_x = line_y = 0.0
        elif op == b"ET":
            in_text = False
        elif in_text:
            if op == b"Tf" and len(operands) >= 2:
                try:
                    font_size = abs(float(operands[-1])) or 12.0
                except (TypeError, ValueError):
                    font_size = 12.0
                if isinstance(operands[-2], bytes):
                    cur_font = operands[-2]
            elif op == b"TL" and operands:
                try:
                    leading = float(operands[-1])
                except (TypeError, ValueError):
                    pass
            elif op == b"Tm" and len(operands) >= 6:
                try:
                    tx = line_x = float(operands[-2])
                    ty = line_y = float(operands[-1])
                except (TypeError, ValueError):
                    pass
            elif op in (b"Td", b"TD") and len(operands) >= 2:
                try:
                    dx = float(operands[-2])
                    dy = float(operands[-1])
                    if op == b"TD":
                        leading = -dy
                    line_x += dx
                    line_y += dy
                    tx, ty = line_x, line_y
                except (TypeError, ValueError):
                    pass
            elif op == b"T*":
                line_y -= leading
                tx, ty = line_x, line_y
            elif op == b"Tj" and operands and isinstance(operands[-1], bytes):
                raw_s = operands[-1]
                raw = (
                    _decode_pdf_literal(raw_s)
                    if raw_s.startswith(b"(")
                    else _decode_hex_bytes(raw_s)
                )
                emit(_decode_pdf_text(raw, cur_cmap()))
            elif op == b"'" and operands and isinstance(operands[-1], bytes):
                line_y -= leading
                tx, ty = line_x, line_y
                raw_s = operands[-1]
                raw = (
                    _decode_pdf_literal(raw_s)
                    if raw_s.startswith(b"(")
                    else _decode_hex_bytes(raw_s)
                )
                emit(_decode_pdf_text(raw, cur_cmap()))
            elif op == b'"' and len(operands) >= 3 and isinstance(operands[-1], bytes):
                line_y -= leading
                tx, ty = line_x, line_y
                raw_s = operands[-1]
                raw = (
                    _decode_pdf_literal(raw_s)
                    if raw_s.startswith(b"(")
                    else _decode_hex_bytes(raw_s)
                )
                emit(_decode_pdf_text(raw, cur_cmap()))
            elif (
                op == b"TJ"
                and len(operands) >= 2
                and operands[-2] == b"__ARR__"
                and isinstance(operands[-1], list)
            ):
                cmap = cur_cmap()
                buf: List[str] = []
                for item in operands[-1]:
                    if item.startswith(b"("):
                        buf.append(_decode_pdf_text(_decode_pdf_literal(item), cmap))
                    elif item.startswith(b"<"):
                        buf.append(_decode_pdf_text(_decode_hex_bytes(item), cmap))
                    else:
                        try:
                            adj = float(item)
                            if adj <= -180.0:
                                buf.append(" ")
                        except ValueError:
                            pass
                emit("".join(buf))

        operands.clear()
        i += 1

    if not fragments:
        return ""

    fragments.sort(key=lambda f: (-round(f[0] / 2.5), f[1]))
    grouped: List[List[Tuple[float, float, str, float]]] = []
    for frag in fragments:
        if not grouped or abs(grouped[-1][0][0] - frag[0]) > 3.0:
            grouped.append([frag])
        else:
            grouped[-1].append(frag)

    grouped.sort(key=lambda row: -row[0][0])
    min_x = min(f[1] for row in grouped for f in row)
    char_w = max(4.5, min(9.0, grouped[0][0][3] * 0.6))

    out_lines: List[str] = []
    prev_y: Optional[float] = None
    for row in grouped:
        row.sort(key=lambda f: f[1])
        cur_y = row[0][0]
        if prev_y is not None and (prev_y - cur_y) > (row[0][3] * 1.65):
            out_lines.append("")
        prev_y = cur_y

        line_chars: List[str] = []
        cursor_col = 0
        for _, x, txt, _ in row:
            col = max(0, int(round((x - min_x) / char_w)))
            if col > cursor_col:
                line_chars.append(" " * (col - cursor_col))
                cursor_col = col
            elif cursor_col > 0 and line_chars and not line_chars[-1].endswith(" "):
                if txt and not txt.startswith(" ") and (col >= cursor_col - 1):
                    pass
            line_chars.append(txt)
            cursor_col += len(txt)

        out_lines.append("".join(line_chars).rstrip())

    return "\n".join(out_lines)


def _extract_pdf_pure_python(raw_bytes: bytes) -> str:
    objects: Dict[int, bytes] = {}
    for m in _OBJ_RE.finditer(raw_bytes):
        objects[int(m.group(1))] = m.group(2)

    total_budget = [MAX_TOTAL_DECOMPRESSED]
    cmaps_by_obj: Dict[int, Tuple[Dict[int, str], int]] = {}
    merged_cmap: Dict[int, str] = {}
    merged_code_len = 1

    for obj_num, body in objects.items():
        if b"stream" not in body:
            continue
        data = _extract_stream_data(body, total_budget)
        if data and (b"beginbfchar" in data or b"beginbfrange" in data):
            cmap, clen = _parse_tounicode_cmap(data)
            if cmap:
                cmaps_by_obj[obj_num] = (cmap, clen)
                merged_cmap.update(cmap)
                merged_code_len = max(merged_code_len, clen)

    font_obj_to_cmap: Dict[int, Tuple[Dict[int, str], int]] = {}
    for obj_num, body in objects.items():
        m = re.search(rb"/ToUnicode\s+(\d+)\s+\d+\s+R", body)
        if m:
            tu_obj = int(m.group(1))
            if tu_obj in cmaps_by_obj:
                font_obj_to_cmap[obj_num] = cmaps_by_obj[tu_obj]

    font_name_cmaps: Dict[bytes, Tuple[Dict[int, str], int]] = {}
    for body in objects.values():
        for fname, fobj in re.findall(rb"(/[A-Za-z0-9_+.-]+)\s+(\d+)\s+\d+\s+R", body):
            fnum = int(fobj)
            if fnum in font_obj_to_cmap:
                font_name_cmaps[fname] = font_obj_to_cmap[fnum]

    fallback_cmap = (merged_cmap, merged_code_len) if merged_cmap else None

    page_objs: List[int] = []
    pages_nodes = [
        num
        for num, body in objects.items()
        if re.search(rb"/Type\s*/Pages\b", body) and b"/Parent" not in body
    ]

    visited = set()

    def collect_pages(node_num: int):
        if node_num in visited or node_num not in objects:
            return
        visited.add(node_num)
        body = objects[node_num]
        if re.search(rb"/Type\s*/Page\b", body) and not re.search(
            rb"/Type\s*/Pages\b", body
        ):
            page_objs.append(node_num)
            return
        m_kids = re.search(rb"/Kids\s*\[(.*?)\]", body, re.DOTALL)
        if m_kids:
            for kid in re.findall(rb"(\d+)\s+\d+\s+R", m_kids.group(1)):
                collect_pages(int(kid))

    for root_pages in pages_nodes:
        collect_pages(root_pages)

    if not page_objs:
        for num, body in sorted(objects.items()):
            if re.search(rb"/Type\s*/Page\b", body) and not re.search(
                rb"/Type\s*/Pages\b", body
            ):
                page_objs.append(num)

    page_texts: List[str] = []
    for pnum in page_objs:
        body = objects[pnum]
        content_refs: List[int] = []
        m_arr = re.search(rb"/Contents\s*\[(.*?)\]", body, re.DOTALL)
        if m_arr:
            content_refs = [int(x) for x in re.findall(rb"(\d+)\s+\d+\s+R", m_arr.group(1))]
        else:
            m_one = re.search(rb"/Contents\s+(\d+)\s+\d+\s+R", body)
            if m_one:
                content_refs = [int(m_one.group(1))]

        chunks: List[bytes] = []
        for cref in content_refs:
            cbody = objects.get(cref)
            if cbody:
                cdata = _extract_stream_data(cbody, total_budget)
                if cdata:
                    chunks.append(cdata)

        if chunks:
            page_texts.append(
                _parse_page_content(b"\n".join(chunks), font_name_cmaps, fallback_cmap)
            )

    if not any(t.strip() for t in page_texts):
        for num, body in sorted(objects.items()):
            if num in cmaps_by_obj or b"stream" not in body:
                continue
            cdata = _extract_stream_data(body, total_budget)
            if cdata and b"BT" in cdata and (b"Tj" in cdata or b"TJ" in cdata):
                txt = _parse_page_content(cdata, font_name_cmaps, fallback_cmap)
                if txt.strip():
                    page_texts.append(txt)

    return "\f".join(page_texts)


def _find_pdftotext() -> Optional[str]:
    found = shutil.which("pdftotext")
    if found:
        return found
    for candidate in ("/usr/bin/pdftotext", "/usr/local/bin/pdftotext"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def extract_pdf_layout_text(file_path: str) -> str:
    if not os.path.isfile(file_path):
        raise ValueError("PDF file not found.")

    size = os.path.getsize(file_path)
    if size == 0:
        raise ValueError("File is empty.")
    if size > MAX_PDF_BYTES:
        raise ValueError("PDF file exceeds maximum allowed size.")

    with open(file_path, "rb") as f:
        header = f.read(1024)
        if b"%PDF-" not in header:
            raise ValueError("Invalid PDF file.")

    pdftotext_bin = _find_pdftotext()
    if pdftotext_bin:
        try:
            proc = subprocess.run(
                [pdftotext_bin, "-layout", "-enc", "UTF-8", "--", file_path, "-"],
                capture_output=True,
                timeout=PDF_SUBPROCESS_TIMEOUT,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                text = proc.stdout.decode("utf-8", errors="replace")
                if text.strip():
                    return text
        except (OSError, subprocess.SubprocessError):
            pass

    for mod_name in ("pypdf", "PyPDF2"):
        try:
            mod = __import__(mod_name)
            reader = mod.PdfReader(file_path)
            pages = []
            for page in reader.pages:
                try:
                    txt = page.extract_text(extraction_mode="layout") or ""
                except TypeError:
                    txt = page.extract_text() or ""
                pages.append(txt)
            combined = "\f".join(pages)
            if combined.strip():
                return combined
        except Exception:
            pass

    with open(file_path, "rb") as f:
        raw = f.read(MAX_PDF_BYTES + 1)
    if len(raw) > MAX_PDF_BYTES:
        raise ValueError("PDF file exceeds maximum allowed size.")

    return _extract_pdf_pure_python(raw)


def _clean_text(s: str) -> str:
    s = util.removeFancyUnicode(s)
    s = s.replace("\u00a0", " ")
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", s)
    return util.toInputStr(s)


def _is_mostly_upper(s: str) -> bool:
    if not _HAS_LETTER_RE.search(s):
        return False
    return not _HAS_LOWER_RE.search(s)


def _is_scene_heading(stripped: str) -> Tuple[bool, str]:
    cleaned = stripped
    had_num = False
    m_num = _SCENE_NUM_PREFIX_RE.match(cleaned)
    if m_num:
        rest = cleaned[m_num.end() :].lstrip()
        if _SCENE_HEADING_RE.match(rest) or (
            _SCENE_BARE_PREFIX_RE.match(rest) and _is_mostly_upper(rest)
        ):
            cleaned = rest
            had_num = True

    is_scene = bool(_SCENE_HEADING_RE.match(cleaned)) or (
        bool(_SCENE_BARE_PREFIX_RE.match(cleaned)) and _is_mostly_upper(cleaned)
    )
    if not is_scene:
        return False, stripped

    cleaned = _SCENE_TRAILING_NUM_RE.sub("", cleaned).strip()
    if had_num:
        cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return True, cleaned


def _is_transition(stripped: str, rel_indent: int) -> bool:
    if len(stripped) > 45:
        return False
    if not _is_mostly_upper(stripped):
        return False
    if _TRANSITION_KNOWN_RE.match(stripped):
        return True
    if rel_indent >= 25 and stripped.endswith(":"):
        return True
    return False


def _is_character_candidate(stripped: str) -> bool:
    if not stripped or len(stripped) > 55:
        return False
    if stripped.startswith("("):
        return False

    base = _CHAR_SUFFIX_RE.sub("", stripped).strip()
    if not base or not _is_mostly_upper(base):
        return False

    if base[-1] in ".,;!?" and not _CHAR_ABBREV_END_RE.search(base):
        return False

    if len(base.split()) > 6:
        return False

    return True


def _clean_character_name(stripped: str) -> str:
    cleaned = _CHAR_CONTD_RE.sub("", stripped).strip()
    return cleaned or stripped


def _strip_page_artifacts(raw_pages: List[str]) -> List[Tuple[int, str]]:
    page_lines_list: List[List[str]] = []
    first_line_sigs: Counter = Counter()

    for page in raw_pages:
        plines = [_clean_text(ln.expandtabs(4)).rstrip() for ln in page.splitlines()]
        while plines and not plines[0].strip():
            plines.pop(0)
        while plines and not plines[-1].strip():
            plines.pop()
        if not plines:
            continue
        first_sig = re.sub(r"\d+", "#", plines[0].strip())
        first_line_sigs[first_sig] += 1
        page_lines_list.append(plines)

    repeated_headers = {
        sig
        for sig, cnt in first_line_sigs.items()
        if cnt >= 3 and len(page_lines_list) >= 3
    }

    items: List[Tuple[int, str]] = []
    for plines in page_lines_list:
        if plines:
            first_s = plines[0].strip()
            first_sig = re.sub(r"\d+", "#", first_s)
            if _PAGE_NUM_RE.match(first_s) or (
                first_sig in repeated_headers and not _is_scene_heading(first_s)[0]
            ):
                plines = plines[1:]

        if plines and _PAGE_NUM_RE.match(plines[-1].strip()):
            plines = plines[:-1]

        for raw_ln in plines:
            stripped = raw_ln.strip()
            if not stripped:
                items.append((-1, ""))
                continue
            if _CONT_MARKER_RE.match(stripped):
                continue
            indent = len(raw_ln) - len(raw_ln.lstrip(" "))
            items.append((indent, stripped))

        if items and items[-1][1] != "":
            items.append((-1, ""))

    return items


def _estimate_layout_metrics(
    items: List[Tuple[int, str]]
) -> Tuple[int, bool, Optional[int], Optional[int]]:
    action_indents: Counter = Counter()
    all_indents: Counter = Counter()

    for indent, text in items:
        if indent < 0 or not text:
            continue
        all_indents[indent] += 1
        is_sc, _ = _is_scene_heading(text)
        if not is_sc or not _SCENE_NUM_PREFIX_RE.match(text):
            action_indents[indent] += 1

    if not all_indents:
        return 0, False, None, None

    total = sum(all_indents.values())
    threshold = max(2, int(total * 0.04))
    candidates = [ind for ind, cnt in action_indents.items() if cnt >= threshold]
    if candidates:
        base_indent = min(candidates)
    else:
        base_indent = min(all_indents.keys())

    rel_counts: Counter = Counter()
    char_indents: Counter = Counter()
    for indent, text in items:
        if indent < 0 or not text:
            continue
        rel = max(0, indent - base_indent)
        rel_counts[rel] += 1
        if rel >= 10 and _is_character_candidate(text) and not _is_scene_heading(text)[0]:
            char_indents[rel] += 1

    has_indent_layout = any(r >= 6 and cnt >= 2 for r, cnt in rel_counts.items())
    char_indent_est = char_indents.most_common(1)[0][0] if char_indents else None

    dlg_indents: Counter = Counter()
    for r, cnt in rel_counts.items():
        if 4 <= r < (char_indent_est if char_indent_est is not None else 25):
            dlg_indents[r] += cnt
    dlg_indent_est = dlg_indents.most_common(1)[0][0] if dlg_indents else None

    return base_indent, has_indent_layout, char_indent_est, dlg_indent_est


def parse_screenplay_lines(text: str) -> List[Line]:
    text = util.fixNL(text)
    raw_pages = text.split("\f")
    items = _strip_page_artifacts(raw_pages)
    if not items:
        return []

    base_indent, has_layout, char_est, dlg_est = _estimate_layout_metrics(items)
    n = len(items)

    def next_non_empty(start: int) -> Tuple[Optional[int], int]:
        blanks = 0
        for j in range(start + 1, n):
            if items[j][1] == "":
                blanks += 1
            else:
                return j, blanks
        return None, blanks

    ret: List[Line] = []
    prev_type: Optional[int] = None
    had_blank = True
    in_open_paren = False
    last_char_rel = char_est if char_est is not None else 18

    for idx, (indent, stripped) in enumerate(items):
        if indent < 0 or not stripped:
            if ret:
                ret[-1].lb = screenplay.LB_LAST
            had_blank = True
            in_open_paren = False
            continue

        rel = max(0, indent - base_indent)
        lt: Optional[int] = None
        out_text = stripped

        is_sc, sc_text = _is_scene_heading(stripped)
        if is_sc:
            lt = screenplay.SCENE
            out_text = sc_text
            in_open_paren = False

        elif _is_transition(stripped, rel):
            lt = screenplay.TRANSITION
            in_open_paren = False

        elif _ACT_BREAK_RE.match(stripped) and (not has_layout or rel >= 10):
            lt = screenplay.ACTBREAK
            in_open_paren = False

        elif in_open_paren:
            lt = screenplay.PAREN
            if ")" in stripped:
                in_open_paren = False

        elif stripped.startswith("(") and (
            prev_type in (screenplay.CHARACTER, screenplay.DIALOGUE, screenplay.PAREN)
            or (has_layout and rel >= 6)
        ):
            lt = screenplay.PAREN
            in_open_paren = ")" not in stripped

        else:
            is_char = False
            if _is_character_candidate(stripped):
                nxt_idx, blanks_to_nxt = next_non_empty(idx)
                if nxt_idx is not None and blanks_to_nxt <= 1:
                    nxt_indent, nxt_text = items[nxt_idx]
                    nxt_rel = max(0, nxt_indent - base_indent)
                    nxt_is_sc, _ = _is_scene_heading(nxt_text)
                    nxt_is_tr = _is_transition(nxt_text, nxt_rel)

                    if not nxt_is_sc and not nxt_is_tr:
                        if has_layout:
                            char_min = (
                                max(8, char_est - 6) if char_est is not None else 10
                            )
                            dlg_min = max(3, dlg_est - 4) if dlg_est is not None else 4
                            if rel >= char_min and (
                                nxt_text.startswith("(")
                                or (dlg_min <= nxt_rel <= rel + 2)
                            ):
                                is_char = True
                        else:
                            if had_blank and (
                                nxt_text.startswith("(")
                                or not _is_mostly_upper(nxt_text)
                            ):
                                is_char = True

            if is_char:
                lt = screenplay.CHARACTER
                out_text = _clean_character_name(stripped)
                last_char_rel = rel

            elif prev_type in (screenplay.CHARACTER, screenplay.PAREN) and (
                not had_blank or (has_layout and rel >= 4)
            ):
                if has_layout and rel <= 2 and (dlg_est is None or dlg_est >= 6):
                    lt = screenplay.ACTION
                else:
                    lt = screenplay.DIALOGUE

            elif prev_type == screenplay.DIALOGUE and not had_blank:
                if has_layout and rel <= 2 and (dlg_est is None or dlg_est >= 6):
                    lt = screenplay.ACTION
                elif (
                    has_layout
                    and rel >= max(last_char_rel - 2, 14)
                    and _is_character_candidate(stripped)
                ):
                    lt = screenplay.CHARACTER
                    out_text = _clean_character_name(stripped)
                    last_char_rel = rel
                else:
                    lt = screenplay.DIALOGUE
            else:
                lt = screenplay.ACTION

        if ret:
            same_elem = (
                not had_blank
                and ret[-1].lt == lt
                and lt in (screenplay.ACTION, screenplay.DIALOGUE, screenplay.PAREN)
            )
            if not same_elem:
                ret[-1].lb = screenplay.LB_LAST

        ret.append(Line(screenplay.LB_SPACE, lt, out_text))
        prev_type = lt
        had_blank = False

    if ret:
        ret[-1].lb = screenplay.LB_LAST

    return ret
