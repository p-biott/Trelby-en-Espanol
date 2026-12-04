import json
import re
from typing import Dict, List

import trelby.scenecards as scenecards

MAX_BIO_LEN = 20000
MAX_NAME_LEN = 80
DEFAULT_CHAR_COLOR = "yellow"

_CHAR_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")


def normalize_character_name(name: str) -> str:
    cleaned = _CHAR_SUFFIX_RE.sub("", name.strip()).strip()
    return cleaned.upper()[:MAX_NAME_LEN]


class CharacterCard:
    __slots__ = ("name", "bio", "color", "manual")

    def __init__(
        self,
        name: str,
        bio: str = "",
        color: str = DEFAULT_CHAR_COLOR,
        manual: bool = False,
    ):
        self.name = name.strip().upper()[:MAX_NAME_LEN]
        self.bio = bio[:MAX_BIO_LEN]
        self.color = (
            color if color in scenecards.VALID_COLORS else DEFAULT_CHAR_COLOR
        )
        self.manual = bool(manual)

    def isDefault(self) -> bool:
        return (
            (not self.bio)
            and (self.color == DEFAULT_CHAR_COLOR)
            and (not self.manual)
        )

    def copy(self) -> "CharacterCard":
        return CharacterCard(self.name, self.bio, self.color, self.manual)


class CharacterCards:
    def __init__(self):
        self.cards: Dict[str, CharacterCard] = {}

    def copy(self) -> "CharacterCards":
        clone = CharacterCards()
        clone.cards = {k: v.copy() for k, v in self.cards.items()}
        return clone

    def get(self, name: str) -> CharacterCard:
        key = normalize_character_name(name)
        card = self.cards.get(key)
        if card is None:
            return CharacterCard(key)
        return card

    def set(
        self,
        name: str,
        bio: str,
        color: str,
        manual: bool = False,
    ) -> bool:
        key = normalize_character_name(name)
        if not key:
            return False

        bio = bio[:MAX_BIO_LEN]
        if color not in scenecards.VALID_COLORS:
            color = DEFAULT_CHAR_COLOR

        existing = self.cards.get(key)
        keep_manual = bool(manual or (existing.manual if existing else False))

        if existing is not None:
            if (
                existing.bio == bio
                and existing.color == color
                and existing.manual == keep_manual
            ):
                return False
        elif not bio and color == DEFAULT_CHAR_COLOR and not keep_manual:
            return False

        card = CharacterCard(key, bio, color, keep_manual)
        if card.isDefault():
            self.cards.pop(key, None)
        else:
            self.cards[key] = card
        return True

    def addManual(self, name: str) -> str:
        key = normalize_character_name(name)
        if not key:
            return ""
        if key not in self.cards:
            self.cards[key] = CharacterCard(key, "", DEFAULT_CHAR_COLOR, manual=True)
        return key

    def remove(self, name: str) -> bool:
        key = normalize_character_name(name)
        return self.cards.pop(key, None) is not None

    def allNames(self, scriptNames: List[str]) -> List[str]:
        seen = set()
        result: List[str] = []

        for raw in scriptNames:
            key = normalize_character_name(raw)
            if key and key not in seen:
                seen.add(key)
                result.append(key)

        extras = sorted(k for k in self.cards.keys() if k not in seen)
        result.extend(extras)
        return result

    def saveLines(self) -> List[str]:
        out: List[str] = []
        for key in sorted(self.cards.keys()):
            card = self.cards[key]
            if card.isDefault():
                continue
            payload = {
                "n": card.name,
                "c": card.color,
                "b": card.bio,
            }
            if card.manual:
                payload["m"] = True
            out.append(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        return out

    def loadLine(self, val: str) -> None:
        try:
            data = json.loads(val)
        except (ValueError, TypeError):
            return
        if not isinstance(data, dict):
            return

        name = data.get("n")
        if not isinstance(name, str):
            return
        key = normalize_character_name(name)
        if not key:
            return

        color = data.get("c", DEFAULT_CHAR_COLOR)
        if not isinstance(color, str) or color not in scenecards.VALID_COLORS:
            color = DEFAULT_CHAR_COLOR

        bio = data.get("b", "")
        if not isinstance(bio, str):
            bio = ""
        bio = bio[:MAX_BIO_LEN]

        manual = bool(data.get("m", False))
        card = CharacterCard(key, bio, color, manual)
        if not card.isDefault():
            self.cards[key] = card
