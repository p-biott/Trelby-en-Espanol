import csv
import io
import re
from typing import Dict, List, Tuple

import trelby.charactercards as charactercards
import trelby.characterreport as characterreport
import trelby.locationreport as locationreport
import trelby.scenereport as scenereport
import trelby.screenplay as screenplay
import trelby.scriptreport as scriptreport
import trelby.util as util

_DAY_RE = re.compile(
    r"\b(?:D[IÍ]A|DAY|MA[ÑN]ANA|MORNING|TARDE|AFTERNOON|MEDIOD[IÍ]A|NOON)\b",
    re.IGNORECASE,
)
_NIGHT_RE = re.compile(
    r"\b(?:NOCHE|NIGHT|MADRUGADA|MEDIANOCHE|MIDNIGHT|EVENING)\b",
    re.IGNORECASE,
)
_TWILIGHT_RE = re.compile(
    r"\b(?:AMANECER|DAWN|SUNRISE|ATARDECER|DUSK|SUNSET|OCASO|CREP[UÚ]SCULO)\b",
    re.IGNORECASE,
)


def classify_int_ext(heading: str) -> str:
    up = heading.strip().upper()
    if up.startswith(("INT./EXT", "INT/EXT", "EXT./INT", "EXT/INT", "I/E")):
        return "INT/EXT"
    if up.startswith(("INT.", "INT ", "INT-", "INTERIOR")):
        return "INT"
    if up.startswith(("EXT.", "EXT ", "EXT-", "EXTERIOR")):
        return "EXT"
    return "-"


def classify_time_of_day(heading: str) -> str:
    if _NIGHT_RE.search(heading):
        return "NIGHT"
    if _DAY_RE.search(heading):
        return "DAY"
    if _TWILIGHT_RE.search(heading):
        return "TWILIGHT"
    return "OTHER"


def _csv_safe(value) -> str:
    s = str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def collect_report_data(sp) -> Dict:
    sp.paginate()
    sr = scenereport.SceneReport(sp)
    cr = characterreport.CharacterReport(sp)
    lr = locationreport.LocationReport(sr)

    total_lines = len(sp.lines)
    total_pages = max(1, len(sp.pages) - 1)

    type_counts: Dict[int, int] = {}
    total_words = 0
    for ln in sp.lines:
        type_counts[ln.lt] = type_counts.get(ln.lt, 0) + 1
        if ln.text:
            total_words += len(ln.text.split())

    action_lines = type_counts.get(screenplay.ACTION, 0)
    dialogue_lines = (
        type_counts.get(screenplay.DIALOGUE, 0)
        + type_counts.get(screenplay.CHARACTER, 0)
        + type_counts.get(screenplay.PAREN, 0)
    )
    other_lines = max(0, total_lines - action_lines - dialogue_lines)

    scenes_info = sp.getScenesInfo()
    start_by_num = {str(idx + 1): start for idx, _num, _h, start in scenes_info}

    int_cnt = ext_cnt = ie_cnt = other_ie = 0
    day_cnt = night_cnt = twilight_cnt = other_time = 0
    scene_rows = []

    for idx, si in enumerate(sr.scenes):
        heading = (si.name or "").strip().upper()
        if heading in ("", "(NO SCENE NAME)"):
            continue
        ie = classify_int_ext(heading)
        tod = classify_time_of_day(heading)

        if ie == "INT":
            int_cnt += 1
        elif ie == "EXT":
            ext_cnt += 1
        elif ie == "INT/EXT":
            ie_cnt += 1
        else:
            other_ie += 1

        if tod == "DAY":
            day_cnt += 1
        elif tod == "NIGHT":
            night_cnt += 1
        elif tod == "TWILIGHT":
            twilight_cnt += 1
        else:
            other_time += 1

        speakers = [
            charactercards.normalize_character_name(ch)
            for ch, _cnt in util.sortDict(si.chars)
        ]
        unique_speakers = list(dict.fromkeys(s for s in speakers if s))
        raw_num = str(si.number or "").strip()

        if raw_num.isdigit() and int(raw_num) > 0:
            display_num = "%02d" % int(raw_num)
            num_key = str(int(raw_num))
        else:
            display_num = "%02d" % (len(scene_rows) + 1)
            num_key = str(len(scene_rows) + 1)

        start_line = start_by_num.get(
            num_key,
            scenes_info[len(scene_rows)][3]
            if len(scene_rows) < len(scenes_info)
            else 0,
        )

        scene_rows.append(
            {
                "index": len(scene_rows),
                "number": display_num,
                "heading": heading,
                "int_ext": ie,
                "time": tod,
                "pages": str(si.pages),
                "page_count": len(si.pages),
                "lines": si.lines,
                "action_pct": util.pct(si.actionLines, si.lines),
                "speakers": unique_speakers,
                "start_line": start_line,
            }
        )

    char_merged: Dict[str, Dict] = {}
    for ci in cr.cinfo:
        key = charactercards.normalize_character_name(ci.name)
        if not key:
            continue
        entry = char_merged.get(key)
        if entry is None:
            entry = {
                "name": key,
                "speeches": 0,
                "lines": 0,
                "words": 0,
                "scenes": set(),
                "pages": set(),
            }
            char_merged[key] = entry
        entry["speeches"] += ci.speechCnt
        entry["lines"] += ci.lineCnt
        entry["words"] += ci.wordCnt
        entry["scenes"].update(ci.scenes.keys())
        entry["pages"].update(ci.pages.pages)

    first_lines = {name: line for name, line, _cnt in sp.getCharactersInfo()}
    total_spoken_lines = sum(c["lines"] for c in char_merged.values())
    char_rows = []
    for entry in sorted(
        char_merged.values(), key=lambda c: (-c["lines"], -c["speeches"], c["name"])
    ):
        pages_str = _format_page_ranges(entry["pages"])
        char_rows.append(
            {
                "name": entry["name"],
                "scenes": len(entry["scenes"]),
                "speeches": entry["speeches"],
                "lines": entry["lines"],
                "words": entry["words"],
                "pct": util.pct(entry["lines"], total_spoken_lines),
                "pages": pages_str,
                "first_line": first_lines.get(entry["name"]),
            }
        )

    loc_rows = []
    total_loc_lines = sum(li.lines for li in lr.locations)
    for li in lr.locations:
        name = li.scenes[0] if li.scenes else ""
        if name == "(NO SCENE NAME)":
            continue
        speakers = list(
            dict.fromkeys(
                charactercards.normalize_character_name(ch)
                for ch, _cnt in util.sortDict(li.chars)
                if charactercards.normalize_character_name(ch)
            )
        )
        loc_rows.append(
            {
                "name": name,
                "variants": len(li.scenes),
                "scenes": li.sceneCount,
                "lines": li.lines,
                "pct": util.pct(li.lines, total_loc_lines),
                "pages": str(li.pages),
                "speakers": speakers,
            }
        )

    return {
        "total_lines": total_lines,
        "total_pages": total_pages,
        "total_words": total_words,
        "est_minutes": total_pages,
        "action_lines": action_lines,
        "dialogue_lines": dialogue_lines,
        "other_lines": other_lines,
        "int_cnt": int_cnt,
        "ext_cnt": ext_cnt,
        "ie_cnt": ie_cnt,
        "other_ie": other_ie,
        "day_cnt": day_cnt,
        "night_cnt": night_cnt,
        "twilight_cnt": twilight_cnt,
        "other_time": other_time,
        "scenes": scene_rows,
        "characters": char_rows,
        "locations": loc_rows,
        "sr": sr,
        "cr": cr,
        "lr": lr,
    }


def _format_page_ranges(pages) -> str:
    if not pages:
        return ""
    nums: List[int] = []
    other: List[str] = []
    for raw in pages:
        s = str(raw).strip()
        if s.isdigit():
            nums.append(int(s))
        elif s:
            other.append(s)

    nums = sorted(set(nums))
    ranges: List[str] = []
    if nums:
        start = prev = nums[0]
        for p in nums[1:]:
            if p == prev + 1:
                prev = p
            else:
                ranges.append(str(start) if start == prev else "%d-%d" % (start, prev))
                start = prev = p
        ranges.append(str(start) if start == prev else "%d-%d" % (start, prev))

    ranges.extend(sorted(set(other)))
    return ", ".join(ranges)


def generate_pdf_for_area(sp, area: str) -> bytes:
    sp.paginate()
    if area == "overview":
        return scriptreport.ScriptReport(sp).generate()
    if area == "scenes":
        sr = scenereport.SceneReport(sp)
        for item in sr.inf:
            item.selected = True
        return sr.generate()
    if area == "locations":
        sr = scenereport.SceneReport(sp)
        lr = locationreport.LocationReport(sr)
        for item in lr.inf:
            item.selected = True
        return lr.generate()
    if area == "characters":
        cr = characterreport.CharacterReport(sp)
        for item in cr.inf:
            item.selected = True
        return cr.generate()
    return scriptreport.ScriptReport(sp).generate()


def export_csv_for_area(data: Dict, area: str) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)

    if area == "scenes":
        writer.writerow(
            [
                _("Scene #"),
                _("Heading"),
                _("Int/Ext"),
                _("Time"),
                _("Pages"),
                _("Lines"),
                _("% Action"),
                _("Characters"),
            ]
        )
        for row in data["scenes"]:
            writer.writerow(
                [
                    _csv_safe(row["number"]),
                    _csv_safe(row["heading"]),
                    _csv_safe(row["int_ext"]),
                    _csv_safe(time_label(row["time"])),
                    _csv_safe(row["pages"]),
                    row["lines"],
                    "%d%%" % row["action_pct"],
                    _csv_safe(", ".join(row["speakers"])),
                ]
            )
    elif area == "locations":
        writer.writerow(
            [
                _("Location"),
                _("Scenes"),
                _("Lines"),
                _("% Script"),
                _("Pages"),
                _("Characters"),
            ]
        )
        for row in data["locations"]:
            writer.writerow(
                [
                    _csv_safe(row["name"]),
                    row["scenes"],
                    row["lines"],
                    "%d%%" % row["pct"],
                    _csv_safe(row["pages"]),
                    _csv_safe(", ".join(row["speakers"])),
                ]
            )
    elif area == "characters":
        writer.writerow(
            [
                _("Character"),
                _("Scenes"),
                _("Dialogues"),
                _("Lines"),
                _("Words"),
                _("% Dialogue"),
                _("Pages"),
            ]
        )
        for row in data["characters"]:
            writer.writerow(
                [
                    _csv_safe(row["name"]),
                    row["scenes"],
                    row["speeches"],
                    row["lines"],
                    row["words"],
                    "%d%%" % row["pct"],
                    _csv_safe(row["pages"]),
                ]
            )
    else:
        writer.writerow([_("Metric"), _("Value")])
        writer.writerow([_("Pages"), data["total_pages"]])
        writer.writerow([_("Estimated duration (min)"), data["est_minutes"]])
        writer.writerow([_("Scenes"), len(data["scenes"])])
        writer.writerow([_("Locations"), len(data["locations"])])
        writer.writerow([_("Characters"), len(data["characters"])])
        writer.writerow([_("Lines"), data["total_lines"]])
        writer.writerow([_("Words"), data["total_words"]])
        writer.writerow(
            [_("Action"), "%d%%" % util.pct(data["action_lines"], data["total_lines"])]
        )
        writer.writerow(
            [
                _("Dialogue"),
                "%d%%" % util.pct(data["dialogue_lines"], data["total_lines"]),
            ]
        )
        writer.writerow([_("INT scenes"), data["int_cnt"]])
        writer.writerow([_("EXT scenes"), data["ext_cnt"]])
        writer.writerow([_("INT/EXT scenes"), data["ie_cnt"]])
        writer.writerow([_("Day scenes"), data["day_cnt"]])
        writer.writerow([_("Night scenes"), data["night_cnt"]])

    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_text_report(data: Dict, title: str = "") -> bytes:
    out: List[str] = []
    if title:
        out.append(title)
        out.append("=" * len(title))
        out.append("")

    out.append(_("Overview").upper())
    out.append("-" * 40)
    out.append("%s: %d" % (_("Pages"), data["total_pages"]))
    out.append("%s: ~%d min" % (_("Estimated duration"), data["est_minutes"]))
    out.append("%s: %d" % (_("Scenes"), len(data["scenes"])))
    out.append("%s: %d" % (_("Locations"), len(data["locations"])))
    out.append("%s: %d" % (_("Characters"), len(data["characters"])))
    out.append("%s: %d" % (_("Words"), data["total_words"]))
    out.append(
        "%s: %d%% / %s: %d%%"
        % (
            _("Action"),
            util.pct(data["action_lines"], data["total_lines"]),
            _("Dialogue"),
            util.pct(data["dialogue_lines"], data["total_lines"]),
        )
    )
    out.append(
        "INT: %d | EXT: %d | INT/EXT: %d"
        % (data["int_cnt"], data["ext_cnt"], data["ie_cnt"])
    )
    out.append(
        "%s: %d | %s: %d"
        % (_("Day"), data["day_cnt"], _("Night"), data["night_cnt"])
    )
    out.append("")

    out.append(_("Scenes").upper())
    out.append("-" * 40)
    for row in data["scenes"]:
        speakers = (", ".join(row["speakers"])) if row["speakers"] else "-"
        out.append(
            "%s  %s  [%s | %d %s | %s]"
            % (
                row["number"],
                row["heading"],
                row["pages"],
                row["lines"],
                _("lines"),
                speakers,
            )
        )
    out.append("")

    out.append(_("Locations").upper())
    out.append("-" * 40)
    for row in data["locations"]:
        out.append(
            "%s  (%d %s, %d%%, %s: %s)"
            % (
                row["name"],
                row["scenes"],
                _("scenes"),
                row["pct"],
                _("Pages"),
                row["pages"],
            )
        )
    out.append("")

    out.append(_("Characters").upper())
    out.append("-" * 40)
    for row in data["characters"]:
        out.append(
            "%s  (%d %s, %d %s, %d%%)"
            % (
                row["name"],
                row["speeches"],
                _("dialogues"),
                row["lines"],
                _("lines"),
                row["pct"],
            )
        )

    return ("\n".join(out) + "\n").encode("utf-8")


def time_label(code: str) -> str:
    labels = {
        "DAY": _("Day"),
        "NIGHT": _("Night"),
        "TWILIGHT": _("Dawn/Dusk"),
        "OTHER": "-",
    }
    return labels.get(code, "-")
