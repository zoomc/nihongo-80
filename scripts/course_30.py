"""The Korean-first grammar sprint and practical communication track."""
import json
import random
from pathlib import Path

from daily_questions import grammar_questions
from quiz_v5 import fnv

DAYS = 30
SEED = Path(__file__).resolve().parents[1] / "knowledge/seeds"

GRAMMAR = [
    ("判断与指代", (1, 2, 3, 4, 5, 6, 15, 16)),
    ("助词与位置", (7, 8, 9, 10, 11, 12, 13, 14)),
    ("动词与形容词活用", (17, 18, 19, 20, 21, 22, 23, 24)),
    ("请求、许可与意愿", (26, 29, 31, 32, 39, 46, 47, 60, 73)),
    ("时间、动作与状态", (27, 28, 30, 40, 41, 42, 51, 56, 69)),
    ("原因、条件与对照", (34, 37, 38, 54, 74, 75, 85, 88)),
    ("引述、判断与说明", (36, 43, 44, 45, 53, 58, 59, 118)),
    ("变更、授受与责任", (35, 48, 49, 50, 52, 64, 65, 108, 110)),
    ("会议与书面表达", (55, 76, 77, 78, 83, 277, 279, 281, 284)),
    ("敬语、进展与确认", (187, 191, 311, 312, 321, 333, 337)),
]


def read(name):
    return json.loads((SEED / name).read_text(encoding="utf-8"))


def situations():
    data = read("situations_life.json") + read("situations_work.json")
    if [row["day"] for row in data] != list(range(11, DAYS + 1)):
        raise ValueError("Expected exactly 20 sequential situation lessons")
    if any(len(row["items"]) != 15 or len(row["quiz"]) < 3 for row in data):
        raise ValueError("Each situation needs 15 sentences and at least three questions")
    if len({item[0] for row in data for item in row["items"]}) != 300:
        raise ValueError("Duplicate sentence in the 300-sentence course")
    return {row["day"]: row for row in data}


def questions(day, grammar, situation=None):
    number = day["day"]
    if situation:
        result = []
        for index, (prompt, answer, wrong1, wrong2, explanation) in enumerate(situation["quiz"], 1):
            qid = f"C30-{number:03d}-S{index:02d}"
            options = [answer, wrong1, wrong2]
            random.Random(qid).shuffle(options)
            result.append(dict(qid=qid, id=qid, type="mcq", prompt=prompt, options=options,
                               h=fnv(answer), oh=list(map(fnv, options)), answer=answer,
                               knowledge_ids=[], capability="usage", explanation=explanation))
        return result
    result = []
    for kid in day["new_grammar_ids"]:
        options = list(grammar_questions(number, grammar[kid], grammar.values()))
        question = next((q for q in options if q["qid"].endswith(("-use", "-form"))), options[-1])
        qid = f"C30-{number:03d}-{kid}"
        result.append(dict(question, id=qid, qid=qid))
    random.Random(number).shuffle(result)
    return result


def build():
    scenes = situations()
    days = []
    for number in range(1, DAYS + 1):
        scene = scenes.get(number)
        topic, ids = (scene["title"], ()) if scene else GRAMMAR[number - 1]
        stage = "语法速查" if not scene else "生活与社交" if number <= 20 else "商务与软件现场"
        days.append(dict(
            day=number, phase=stage, phase_name=stage, theme=topic, scene=topic,
            can_do=scene["goal"] if scene else "看到韩语提示，能说出对应的日语，并选对接续和语气。",
            minutes=35 if scene else 30, course_version=30,
            objectives=[scene["goal"] if scene else "辨认日语接续和语体"],
            completion="当天单选题全部作答且正确率 ≥70%",
            lesson_core=[dict(ja=ja, kana=kana, ko=ko, zh=zh)
                         for ja, kana, ko, zh in scene["items"][:3]] if scene else [],
            blocks=[{"type": "场景骨架句" if scene else "语法", "min": 25 if scene else 20,
                     "desc": "听读、韩语提示复述、替换任务信息" if scene else "对照韩语学习接续与语气"},
                    {"type": "情境练习" if scene else "语法练习", "min": 10, "desc": "完成单选并重练错题"}],
            new_grammar_ids=[f"G{x:04d}" for x in ids], new_vocab_ids=[], new_kanji_ids=[],
            core_vocab_ids=[], extension_vocab_ids=[], review_knowledge_ids=[], material_ids=[],
            question_ids=[], listening=False, assessment="none", practice_mode="choice",
            review_status="generated",
        ))
    return {"meta": {"version": "30.0", "days": DAYS,
                     "target": "10 天语法速查 + 20 天场景沟通"}, "days": days}


def write_notes(out, days):
    out.mkdir(parents=True, exist_ok=True)
    for path in out.glob("day-???.md"):
        if int(path.stem[4:]) > DAYS:
            path.unlink()
    for day in days:
        number = day["day"]
        (out / f"day-{number:03d}.md").write_text(
            f"# Day {number:03d} · {day['theme']}\n\n"
            f"{day['can_do']}\n\n"
            f"[打开当天日课](https://nihongo80.cmjfire.workers.dev/day-{number:03d}.html)\n",
            encoding="utf-8",
        )
    (out / "coverage_v5.md").write_text(
        f"# 30 天课程覆盖\n\n10 天 {sum(len(d['new_grammar_ids']) for d in days)} 条精选语法。"
        "20 天共 300 个场景骨架句。\n", encoding="utf-8",
    )
