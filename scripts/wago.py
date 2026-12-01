"""Validate manually edited wago drills and embed the course data."""

from collections import defaultdict
import json
import re


# Godan stem endings for negative and conjunctive forms. The common
# non-regular spellings and honorific stems already have editorial forms.
GODAN = dict(zip("うくぐすつぬぶむる", zip("わかがさたなばまら",
                                          ("って", "いて", "いで", "して", "って",
                                           "んで", "んで", "んで", "って"))))


def regular_forms(word):
    word_class = word["verb"]
    ja = word["kanji"]
    ko = re.split(r" / |[（(]", word["ko"], maxsplit=1)[0].strip()
    if not ko.endswith("다"):
        raise ValueError(f"Expected Korean dictionary form: {word['id']}")
    stem = ja[:-1]
    if word_class == "一段动词":
        neg, conjunctive = stem, stem + "て"
    elif word_class == "五段动词":
        negative_ending, te = GODAN[word["kana"][-1]]
        neg, conjunctive = stem + negative_ending, stem + te
    else:
        raise ValueError(f"Missing editorial forms for an irregular verb: {word['id']}")
    ko_stem = ko[:-1]
    past = conjunctive[:-1] + ("だ" if conjunctive.endswith("で") else "た")
    return [
        [ko_stem + "지 않다", neg + "ない", "普通否定"],
        [ko_stem + "지 않았다", neg + "なかった", "普通否定过去"],
        [ko_stem + "고 나서", past + "後で", "用 た形连接后续动作"],
        [ko_stem + "기 전에", ja + "前に", "辞书形接「前に」"],
    ]


def editorial_rows(source):
    return [line.split("\t") for line in source.splitlines() if line and not line.startswith("#")]


def enrich_cards(words, homophone_source, relation_source, usage_source):
    readings = defaultdict(list)
    spellings = defaultdict(list)
    for word in words:
        readings[word["kana"]].append(word)
        spellings[word["kanji"]].append(word)
        spellings[f"{word['kanji']}（{word['kana']}）"].append(word)
        if word.get("verb") and not word.get("forms"):
            word["forms"] = regular_forms(word)

    homophones = dict(editorial_rows(homophone_source))
    if set(homophones) != {kana for kana, entries in readings.items() if len(entries) > 1}:
        raise ValueError("Homophone contexts must cover each shared reading")
    for kana, contexts in homophones.items():
        entries = readings[kana]
        for word, context in zip(entries, contexts.split("｜"), strict=True):
            word["homophone"] = context
            stem_context = context.split("／", 1)[0]
            if kana != "ある" and word["kanji"] in stem_context:
                masked = stem_context.replace(word["kanji"], "（　）")
                if masked.count("（　）") == 1:
                    word["homophone_prompt"] = masked
        for word in entries:
            word["homophones"] = [
                [other["kanji"], other["ko"], other["homophone"]]
                for other in entries if other is not word
            ]

    for labels, note in editorial_rows(relation_source):
        entries = []
        for label in labels.split(","):
            matches = spellings[label]
            if len(matches) != 1:
                raise ValueError(f"Missing or ambiguous related word: {label}")
            entries.append(matches[0])
        for word in entries:
            related = [[other["kanji"], other["kana"], other["ko"]]
                       for other in entries if other is not word]
            word.setdefault("related", []).append([related, note])


    seen = set()
    for line in usage_source.splitlines():
        if not line or line.startswith("#"):
            continue
        for entry in line.split("｜"):
            label, usage = entry.split("＝", 1)
            if label in seen or len(spellings[label]) != 1 or not usage:
                raise ValueError(f"Invalid or repeated Wago usage: {label}")
            seen.add(label)
            spellings[label][0]["usage"] = usage.split("／", 1)
    for word in words:
        if not any(word.get(key) for key in ("forms", "usage", "homophones", "related", "contrasts", "hook")):
            raise ValueError(f"Wago card has no study material beyond the gloss: {word['id']}")


def build_wago_html(words, catalog, practice_source, homophone_source, relation_source, usage_source):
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
                or not re.fullmatch(r"(?:[⓪①②③④⑤⑥⑦⑧⑨⑩](?:・[⓪①②③④⑤⑥⑦⑧⑨⑩]){0,3})?", word["pitch"])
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
    readings = sorted({word["kana"] for word in words})
    reading_choices = {kana: closest_readings(kana, readings) for kana in readings}
    practice = read_practice(practice_source, groups, words)
    enrich_cards(words, homophone_source, relation_source, usage_source)
    return ('<div class="wago" data-wago>'
            '<h1 tabindex="-1">和语高强度速背</h1>'
            '<div data-wago-view role="status">正在打开词组…</div>'
            '<script type="application/json" data-wago-data>'
            + json.dumps({"words": words, "topics": [group["topic"] for group in groups],
                          "readings": reading_choices, "practice": practice},
                         ensure_ascii=False).replace("<", r"\u003c") + '</script></div>')


def closest_readings(kana, readings):
    """Use actual readings of similar length and sound as plausible wrong choices."""
    sizes = range(max(1, len(kana) - 1), len(kana) + 2)
    pairs = set(zip(kana, kana[1:]))

    def score(candidate):
        shared = len(pairs.intersection(zip(candidate, candidate[1:])))
        return (shared * 4 + (candidate[0] == kana[0]) * 2
                + (candidate[-1] == kana[-1]) - abs(len(kana) - len(candidate)))

    candidates = [candidate for candidate in readings if candidate != kana and len(candidate) in sizes]
    if len(candidates) < 3:
        candidates = [candidate for candidate in readings if candidate != kana]
    return sorted(candidates, key=score, reverse=True)[:3]


def read_practice(source, groups, words):
    lines = [line.split("\t") for line in source.splitlines() if line and not line.startswith("#")]
    if len(lines) != len(groups):
        raise ValueError("Every Wago group needs an authored grammar and related-word question")
    practice = []
    group_prefix = {"core": "C", "life_work": "L", "n2": "N"}
    for index, (group, (label, grammar, related)) in enumerate(zip(groups, lines)):
        stage, number = group["id"].split("-")
        if label != group_prefix[stage] + number:
            raise ValueError(f"Unexpected practice group at {label}")
        questions = []
        for kind, raw in (("grammar", grammar), ("related", related)):
            slot, prompt, answer, wrong1, wrong2, note = raw.split("｜")
            options = [answer, wrong1, wrong2]
            if (not 1 <= int(slot) <= 10 or not prompt or not note
                    or len(set(options)) != 3 or not all(options)
                    or (len(answer) > 1 and answer in prompt)):
                raise ValueError(f"Invalid {kind} practice question: {label}")
            questions.append(dict(id=f"{label}:{kind}", word=words[index * 10 + int(slot) - 1]["id"],
                                  kind=kind, prompt=prompt, choices=options, note=note))
        practice.append(questions)
    return practice
