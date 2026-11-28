"""Validate manually edited wago drills and embed the course data."""

import json
import re


def build_wago_html(words, catalog):
    required = {"id", "kana", "pitch", "kanji", "zh", "ko"}
    optional = {"distractors", "verb", "forms", "contrasts", "hook", "quiz_sentence", "quiz_note", "quiz_choices"}
    if not words or len(words) % 10 or len(words) > 1500:
        raise ValueError("Wago needs complete groups of ten, up to 1500 words")
    groups = [group for stage in catalog["stages"] for group in stage["groups"]][:len(words) // 10]
    source = [(word["word"], word["kana"], word.get("verb_type")) for group in groups for word in group["words"]]
    published = [(word["kanji"], word["kana"], word.get("verb")) for word in words]
    if source != published:
        raise ValueError("Wago teaching deck does not match the catalog order, readings, or verb types")
    by_id = {word["id"]: word for word in words}
    if len(by_id) != len(words) or len({(w["kanji"], w["kana"]) for w in words}) != len(words):
        raise ValueError("Duplicate wago ID or word and reading")
    for word in words:
        distractors = word.get("distractors", [])
        choices = word.get("quiz_choices", [])
        sentence = word.get("quiz_sentence")
        if choices:
            if (not sentence or distractors or not isinstance(choices, list) or len(choices) != 4
                    or any(not isinstance(choice, str) or not choice.strip() or choice in sentence
                           for choice in choices)
                    or len(set(choices)) != 4):
                raise ValueError(f"Invalid contextual choices: {word['id']}")
        elif (not isinstance(distractors, list) or len(distractors) != 3
              or not set(distractors) <= by_id.keys() - {word["id"]}
              or len(set(distractors)) != 3):
            raise ValueError(f"Invalid distractors: {word['id']}")
        if (not required <= word.keys() <= required | optional
                or any(not isinstance(word[key], str) or not word[key].strip()
                       for key in required - {"pitch"})
                or not re.fullmatch(r"[ぁ-ゖー]+", word["kana"])
                or not re.fullmatch(r"[⓪①②③④⑤⑥⑦⑧⑨⑩]?", word["pitch"])
                or len(word.get("hook", "")) > 30
                or (sentence is not None and (sentence.count("（　）") != 1
                    or any(spelling in sentence for spelling in [word["kanji"], *(by_id[k]["kanji"] for k in distractors)])))
                or word.get("verb") not in (None, "五段动词", "一段动词", "不规则动词")):
            raise ValueError(f"Invalid wago entry: {word['id']}")
        for field in ("forms", "contrasts"):
            if any(not isinstance(row, list) or len(row) != 3 or
                   any(not isinstance(cell, str) or not cell.strip() for cell in row)
                   for row in word.get(field, [])):
                raise ValueError(f"Invalid {field}: {word['id']}")
        if word.get("forms") and not word.get("verb"):
            raise ValueError(f"Missing conjugation class: {word['id']}")
        if sentence is None:
            options = [word, *(by_id[k] for k in distractors)]
            if any(option["kana"] == word["kana"] for option in options[1:]):
                raise ValueError(f"Homophone in a bare-kana or listening quiz: {word['id']}")
            for lang in ("ko", "zh"):
                if len({option[lang] for option in options}) != 4:
                    raise ValueError(f"Identical {lang} glosses in meaning quiz: {word['id']}")
    for start in range(0, len(words), 10):
        if sum("quiz_sentence" in word for word in words[start:start + 10]) != 3:
            raise ValueError(f"Wago group {start // 10 + 1} needs three authored context questions")
    return ('<div class="wago" data-wago>'
            '<h1 tabindex="-1">和语高强度速背</h1>'
            '<div data-wago-view role="status">正在打开词组…</div>'
            '<script type="application/json" data-wago-data>'
            + json.dumps({"words": words, "topics": [group["topic"] for group in groups]},
                         ensure_ascii=False).replace("<", r"\u003c") + '</script></div>')
