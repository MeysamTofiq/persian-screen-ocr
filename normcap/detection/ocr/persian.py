"""Reconcile Persian and bilingual OCR of the same screenshot by word position."""

import re
from collections import Counter
from collections.abc import Callable
from itertools import groupby
from operator import itemgetter

from normcap.office import is_rtl, normalize_persian

_DIRECTION_MARKS = str.maketrans("", "", "\u200e\u200f")
_LATIN_WORD = re.compile(r"[A-Za-z]+")
_CODE_WITH_NUMERIC_PREFIX = re.compile(r"[\u06f0-\u06f9\u0660-\u0669]\d*(-[0-9]+)")
_CONFIDENT_LATIN = 93
_CONFIRMED_ENGLISH = 85
_CONFIDENT_PERSIAN = 60
_WEAK_READING = 40
_CONFIDENCE_MARGIN = 12
_SHORT_WORD_LENGTH = 3
_MIN_PROSE_WORDS = 3
_MAX_CODE_RETRIES = 3
_MIN_OVERLAP = 0.5


def _needs_check(word: dict) -> bool:
    # Exclude URLs, alphanumeric identifiers and high-confidence English.
    text = word["text"].strip(".,;:!?()«»،؛؟")
    return word["conf"] < _CONFIDENT_LATIN and bool(
        _LATIN_WORD.fullmatch(text)
        or _CODE_WITH_NUMERIC_PREFIX.fullmatch(word["text"])
        or _mixed_digits(text)
        or re.fullmatch(r"[,،]\d", word["text"])
    )


def _mixed_digits(text: str) -> bool:
    return text.isdecimal() and not text.isascii() and bool(re.search("[0-9]", text))


def _check_broken_code(word: dict, read_code: Callable[[dict], str | None]) -> None:
    # A poor reading containing both digit scripts and a slash can mask a
    # Latin product name. Never rewrite a recognized alphanumeric identifier.
    text = word["text"]
    if not (
        word["conf"] < _WEAK_READING
        and "/" in text
        and _mixed_digits(text.replace("/", ""))
    ):
        return
    code = read_code(word)
    if code and re.fullmatch(r"[A-Za-z]+[0-9]+[A-Za-z]+", code):
        word["text"] = code


def _overlap(a: dict, b: dict) -> float:
    left = max(a["left"], b["left"])
    top = max(a["top"], b["top"])
    right = min(a["left"] + a["width"], b["left"] + b["width"])
    bottom = min(a["top"] + a["height"], b["top"] + b["height"])
    area = max(a["width"] * a["height"], b["width"] * b["height"], 1)
    return max(0, right - left) * max(0, bottom - top) / area


def _matching_word(word: dict, alternatives: list[dict]) -> dict | None:
    match = max(alternatives, key=lambda w: _overlap(word, w), default=None)
    return match if match and _overlap(word, match) >= _MIN_OVERLAP else None


def _recover_split_label(word: dict, english: list[dict]) -> None:
    """Recover an acronym and a separate number fused into mixed-script digits."""
    parts = sorted(
        (
            w
            for w in english
            if word["left"] <= w["left"] < word["left"] + word["width"]
            and word["top"] <= w["top"] + w["height"] / 2 < word["top"] + word["height"]
        ),
        key=itemgetter("left"),
    )
    expected_parts = 3
    if len(parts) != expected_parts:
        return
    name, separator, number = parts
    if (
        re.fullmatch("[A-Z]{2,}", name["text"])
        and separator["text"] in {".", ",", "،"}
        and number["text"].isdecimal()
        and number["text"] in word["text"]
        and min(name["conf"], number["conf"]) >= _CONFIRMED_ENGLISH
        and number["left"] + number["width"] <= word["left"] + word["width"]
    ):
        word.update(
            text=number["text"] + separator["text"] + " " + name["text"],
            conf=min(name["conf"], number["conf"]),
        )


def _prefer_persian(
    word: dict, match: dict, latin: dict | None, confirmed: set[str]
) -> bool:
    text = match["text"]
    if not is_rtl(text) or re.search(r"[A-Za-z\d]", text):
        return False
    if (
        latin
        and latin["conf"] >= _CONFIRMED_ENGLISH
        and latin["text"] == word["text"]
        and not (
            word["text"].istitle()
            and len(word["text"]) <= _SHORT_WORD_LENGTH
            and match["conf"] >= word["conf"] + _CONFIDENCE_MARGIN
            and match["conf"] > latin["conf"]
        )
        and (not word["text"].islower() or match["conf"] + 2 < word["conf"])
    ):
        return False
    if match["conf"] >= _CONFIDENT_PERSIAN:
        return match["conf"] + _CONFIDENCE_MARGIN >= word["conf"]
    # Low-confidence Persian needs independent support from another occurrence
    # or a poor English reading over the same pixels.
    return text in confirmed or (
        latin is not None
        and latin["conf"] < _WEAK_READING
        and match["conf"] >= _WEAK_READING
        and match["conf"] > latin["conf"] + _CONFIDENCE_MARGIN
    )


def _prose_digits(line: list[dict], joined: Callable[[dict], bool]) -> list[dict]:
    """Find short numeral lookalikes embedded in continuous Persian prose."""
    if sum(is_rtl(w["text"]) for w in line) < _MIN_PROSE_WORDS:
        return []
    physical = sorted(line, key=itemgetter("left"))
    suspects = []
    for i, word in enumerate(physical[1:-1], 1):
        text = word["text"]
        if not re.fullmatch(r"[1-9][0-9]{0,2}", text):
            continue
        left, right = physical[i - 1], physical[i + 1]
        if not _in_prose(left["text"], right["text"], word["conf"]):
            continue
        gap = max(
            word["left"] - left["left"] - left["width"],
            right["left"] - word["left"] - word["width"],
        )
        if gap > word["height"] or not joined(word):
            continue
        # A one-letter conjunction extends below the baseline. A full-height
        # digit next to words must keep its original value.
        if (
            len(text) == 1
            and word["top"] <= max(left["top"], right["top"]) + word["height"] / 6
        ):
            continue
        suspects.append(word)
    return suspects


def _in_prose(left: str, right: str, confidence: float) -> bool:
    if is_rtl(right):
        return any(c.isalpha() for c in left) or bool(
            _CODE_WITH_NUMERIC_PREFIX.fullmatch(left)
        )
    return confidence < _CONFIDENT_PERSIAN and is_rtl(left) and right.startswith(".")


def _check_joined_number(
    word: dict,
    match: dict,
    latin: dict | None,
    read_persian: Callable[[dict], str | None] | None,
) -> None:
    candidate = match["text"]
    if not is_rtl(candidate):
        return
    if match["conf"] >= _CONFIDENT_PERSIAN and candidate.isalpha():
        word.update(text=candidate, conf=match["conf"])
    elif (
        read_persian
        and word["conf"] < _CONFIDENT_PERSIAN
        and latin
        and latin["text"].isalpha()
        and re.search(r"[هة][\u064b-\u0654]+$", candidate)
    ):
        # A detached diacritic can make a joined word look like several digits.
        # Require a second Persian reading of just that box to agree on the stem.
        stem = re.sub(r"[هة][\u064b-\u0654]+$", "\u0647", candidate)
        if stem.isalpha() and normalize_persian(read_persian(word) or "") == stem:
            word.update(text=stem, conf=match["conf"])


def _correct_words(
    suspects: list[dict],
    recheck: Callable[[str], list[dict]],
    read_persian: Callable[[dict], str | None],
) -> None:
    alternatives: list[dict] = [
        dict(w, text=normalize_persian(w["text"].translate(_DIRECTION_MARKS)))
        for w in recheck("fas")
    ]
    english = recheck("eng")
    confirmed = {w["text"] for w in alternatives if w["conf"] >= _CONFIDENT_PERSIAN}
    counts = Counter(w["text"] for w in alternatives)
    confirmed.update(text for text, count in counts.items() if count > 1)
    retries = 0
    for word in suspects:
        if _mixed_digits(word["text"]):
            _recover_split_label(word, english)
            continue
        latin = _matching_word(word, english)
        if code := _CODE_WITH_NUMERIC_PREFIX.fullmatch(word["text"]):
            # Only recover a misread Latin prefix when the entire suffix agrees.
            if (
                latin
                and latin["conf"] >= _CONFIRMED_ENGLISH
                and re.fullmatch(r"[A-Z]+" + re.escape(code[1]), latin["text"])
            ):
                word.update(text=latin["text"], conf=latin["conf"])
            continue
        match = _matching_word(word, alternatives)
        if not match:
            continue
        if word["text"].isascii() and word["text"].isdecimal():
            _check_joined_number(
                word,
                match,
                latin,
                read_persian if retries < _MAX_CODE_RETRIES else None,
            )
            if match["conf"] < _CONFIDENT_PERSIAN:
                retries += 1
            continue
        if _prefer_persian(word, match, latin, confirmed):
            word.update(text=match["text"], conf=match["conf"])


def _reading_order(line: list[dict]) -> list[dict]:
    # OCR boxes are visual positions. Restore logical Unicode order for the
    # paragraph, keeping English phrases and their model numbers together.
    ordered = []
    line.sort(key=itemgetter("left"), reverse=True)
    for word in line:
        text = word["text"]
        if re.fullmatch(r"\.[A-Za-z]+/[A-Za-z]+", text):
            word["text"] = text[1:] + "."
    for latin, run in groupby(
        line, key=lambda w: bool(re.search("[A-Za-z]", w["text"]))
    ):
        group = list(run)
        ordered.extend(reversed(group) if latin else group)
    return ordered


def reconcile(
    words: list[dict],
    recheck: Callable[[str], list[dict]],
    *,
    read_code: Callable[[dict], str | None],
    read_persian: Callable[[dict], str | None],
    joined: Callable[[dict], bool],
) -> list[dict]:
    """Recheck ambiguous words on Persian lines once per language."""
    lines = []
    suspects = []
    broken_codes = []
    for _, group in groupby(words, key=itemgetter("block_num", "par_num", "line_num")):
        line: list[dict] = [
            dict(w, text=normalize_persian(w["text"].translate(_DIRECTION_MARKS)))
            for w in group
        ]
        if any(is_rtl(w["text"]) for w in line):
            suspects.extend(w for w in line if _needs_check(w))
            suspects.extend(_prose_digits(line, joined))
            broken_codes.extend(
                w for w in line if "/" in w["text"] and w["conf"] < _WEAK_READING
            )
        lines.append(line)

    if suspects:
        _correct_words(suspects, recheck, read_persian)
    for word in broken_codes[:_MAX_CODE_RETRIES]:
        _check_broken_code(word, read_code)
    result = []
    previous_item = None
    for line in lines:
        rtl = is_rtl(" ".join(w["text"] for w in line)) or (
            is_rtl(max(line, key=itemgetter("left"))["text"])
            and is_rtl(min(line, key=itemgetter("left"))["text"])
        )
        ordered = line
        if rtl:
            ordered = _reading_order(line)
            # A leading decimal point can be a real number. Only move it if it
            # continues a numbered list with the same visual right margin.
            previous_item = _list_label(ordered[0], previous_item)
        result.extend(ordered)
    return result


def _list_label(word: dict, previous: tuple[int, int] | None) -> tuple[int, int] | None:
    text = word["text"]
    right = word["left"] + word["width"]
    if re.fullmatch(r"[1-9][0-9]{0,2}\.", text):
        return int(text[:-1]), right
    if (
        previous
        and text == f".{previous[0] + 1}"
        and abs(previous[1] - right) <= word["height"]
    ):
        word["text"] = text[1:] + "."
        return previous[0] + 1, right
    return previous
