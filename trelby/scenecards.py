import difflib
import json
from typing import Dict, List, Tuple

MAX_SUMMARY_LEN = 350
DEFAULT_CARD_COLOR = "white"

CARD_COLORS = (
    ("white", (255, 255, 255), (242, 244, 247), (178, 185, 194)),
    ("yellow", (255, 243, 176), (253, 230, 138), (217, 179, 43)),
    ("blue", (214, 238, 255), (186, 224, 255), (90, 169, 230)),
    ("green", (216, 245, 220), (183, 235, 192), (91, 185, 116)),
    ("pink", (255, 220, 229), (255, 194, 210), (229, 122, 150)),
    ("orange", (255, 229, 194), (255, 208, 153), (232, 152, 66)),
    ("purple", (233, 220, 255), (216, 194, 255), (157, 120, 224)),
)

VALID_COLORS = {c[0] for c in CARD_COLORS}
COLOR_MAP = {c[0]: (c[1], c[2], c[3]) for c in CARD_COLORS}


def get_color_label(key: str) -> str:
    labels = {
        "yellow": _("Yellow"),
        "blue": _("Light blue"),
        "green": _("Green"),
        "pink": _("Pink"),
        "orange": _("Orange"),
        "purple": _("Purple"),
        "white": _("White"),
    }
    return labels.get(key, _("White"))


class SceneCard:
    __slots__ = ("summary", "color", "heading")

    def __init__(
        self,
        summary: str = "",
        color: str = DEFAULT_CARD_COLOR,
        heading: str = "",
    ):
        self.summary = summary[:MAX_SUMMARY_LEN]
        self.color = color if color in VALID_COLORS else DEFAULT_CARD_COLOR
        self.heading = heading

    def isDefault(self) -> bool:
        return (not self.summary) and (self.color == DEFAULT_CARD_COLOR)

    def copy(self) -> "SceneCard":
        return SceneCard(self.summary, self.color, self.heading)


class SceneCards:
    def __init__(self):
        self.cards: Dict[int, SceneCard] = {}
        self._lastHeadings: List[str] = []

    def copy(self) -> "SceneCards":
        clone = SceneCards()
        clone.cards = {k: v.copy() for k, v in self.cards.items()}
        clone._lastHeadings = list(self._lastHeadings)
        return clone

    def get(self, index: int, heading: str = "") -> SceneCard:
        card = self.cards.get(index)
        if card is None:
            return SceneCard("", DEFAULT_CARD_COLOR, heading)
        return card

    def set(self, index: int, summary: str, color: str, heading: str = "") -> bool:
        summary = summary[:MAX_SUMMARY_LEN]
        if color not in VALID_COLORS:
            color = DEFAULT_CARD_COLOR

        existing = self.cards.get(index)
        if existing is not None:
            if existing.summary == summary and existing.color == color:
                existing.heading = heading
                return False
        elif not summary and color == DEFAULT_CARD_COLOR:
            return False

        card = SceneCard(summary, color, heading)
        if card.isDefault():
            self.cards.pop(index, None)
        else:
            self.cards[index] = card
        return True

    def sync(self, headings: List[str]) -> None:
        new_count = len(headings)
        old_headings = self._lastHeadings

        if not self.cards:
            self._lastHeadings = list(headings)
            return

        if not old_headings:
            pruned: Dict[int, SceneCard] = {}
            for idx, card in self.cards.items():
                if 0 <= idx < new_count:
                    card.heading = headings[idx]
                    pruned[idx] = card
            self.cards = pruned
            self._lastHeadings = list(headings)
            return

        if len(old_headings) == new_count:
            for idx, card in list(self.cards.items()):
                if 0 <= idx < new_count:
                    card.heading = headings[idx]
                else:
                    self.cards.pop(idx, None)
            self._lastHeadings = list(headings)
            return

        norm_old = [h.strip().upper() for h in old_headings]
        norm_new = [h.strip().upper() for h in headings]
        matcher = difflib.SequenceMatcher(None, norm_old, norm_new, autojunk=False)

        remapped: Dict[int, SceneCard] = {}
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for off in range(i2 - i1):
                    old_i = i1 + off
                    new_j = j1 + off
                    if old_i in self.cards:
                        card = self.cards[old_i]
                        card.heading = headings[new_j]
                        remapped[new_j] = card
            elif tag == "replace":
                span = min(i2 - i1, j2 - j1)
                for off in range(span):
                    old_i = i1 + off
                    new_j = j1 + off
                    if old_i in self.cards:
                        card = self.cards[old_i]
                        card.heading = headings[new_j]
                        remapped[new_j] = card

        self.cards = remapped
        self._lastHeadings = list(headings)

    def move(self, fromIdx: int, toIdx: int, newHeadings: List[str]) -> None:
        count = len(newHeadings)
        if (
            fromIdx == toIdx
            or fromIdx < 0
            or toIdx < 0
            or fromIdx >= count
            or toIdx >= count
        ):
            return

        ordered = [self.cards.get(i) for i in range(count)]
        moved = ordered.pop(fromIdx)
        ordered.insert(toIdx, moved)

        new_cards: Dict[int, SceneCard] = {}
        for idx, card in enumerate(ordered):
            if card is not None and not card.isDefault():
                card.heading = newHeadings[idx]
                new_cards[idx] = card

        self.cards = new_cards
        self._lastHeadings = list(newHeadings)

    def saveLines(self, headings: List[str]) -> List[str]:
        self.sync(headings)
        out: List[str] = []
        for idx in sorted(self.cards.keys()):
            if idx < 0 or idx >= len(headings):
                continue
            card = self.cards[idx]
            if card.isDefault():
                continue
            payload = {
                "i": idx,
                "h": headings[idx],
                "c": card.color,
                "s": card.summary,
            }
            out.append(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        return out

    def loadLine(self, val: str) -> None:
        try:
            data = json.loads(val)
        except (ValueError, TypeError):
            return
        if not isinstance(data, dict):
            return

        idx = data.get("i")
        if not isinstance(idx, int) or idx < 0:
            return

        color = data.get("c", DEFAULT_CARD_COLOR)
        if not isinstance(color, str) or color not in VALID_COLORS:
            color = DEFAULT_CARD_COLOR

        summary = data.get("s", "")
        if not isinstance(summary, str):
            summary = ""
        summary = summary[:MAX_SUMMARY_LEN]

        heading = data.get("h", "")
        if not isinstance(heading, str):
            heading = ""

        card = SceneCard(summary, color, heading)
        if not card.isDefault():
            self.cards[idx] = card
