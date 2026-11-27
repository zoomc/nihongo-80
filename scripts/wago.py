"""Build the independent ten-word drills from the curated wago seed."""

import json
import re


def build_wago_html(words):
    fields = "id kana pitch kanji zh ko hook quiz_sentence distractors".split()
    if not words or len(words) % 10:
        raise ValueError("Wago needs groups of ten words")
    ids = {word["id"] for word in words}
    spellings = {word["kanji"] for word in words}
    if len(ids) != len(words) or len(spellings) != len(words):
        raise ValueError("Duplicate wago ID or spelling")
    for word in words:
        distractors = word["distractors"]
        if (set(word) != set(fields)
                or any(not isinstance(word[key], str) or not word[key].strip() for key in fields[:-1])
                or not re.fullmatch(r"[ぁ-ゖ]+", word["kana"])
                or not re.fullmatch(r"[⓪①②③④⑤⑥⑦⑧⑨⑩]", word["pitch"])
                or len(word["hook"]) > 30
                or word["quiz_sentence"].count("（　）") != 1
                or word["kanji"] in word["quiz_sentence"]
                or not isinstance(distractors, list)
                or len(distractors) != 3
                or len(set(distractors)) != 3
                or not set(distractors) <= spellings - {word["kanji"]}):
            raise ValueError(f"Invalid wago entry: {word['id']}")
    return ('<div class="wago" data-wago>'
            '<h1 tabindex="-1">和语高强度速背</h1>'
            '<div data-wago-view role="status">正在打开词组…</div>'
            '<script type="application/json" data-wago-data>'
            + json.dumps(words, ensure_ascii=False).replace("<", r"\u003c") + '</script></div>')
