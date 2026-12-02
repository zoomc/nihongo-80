"""The Korean-first grammar sprint and practical communication track."""
from functools import lru_cache
import json
import random
from pathlib import Path

from daily_questions import grammar_questions, question as build_question
from quiz_v5 import fnv

DAYS = 30
SEED = Path(__file__).resolve().parents[1] / "knowledge/seeds"

GRAMMAR = [
    ("判断与指代", (1, 2, 3, 4, 5, 6, 15, 16, 266, 267, 268)),
    ("助词与位置", (7, 8, 9, 10, 11, 12, 13, 14, 260, 261)),
    ("动词与形容词活用", (17, 18, 19, 20, 21, 22, 23, 24, 62, 63)),
    ("请求、许可与意愿", (26, 29, 31, 32, 33, 39, 46, 47, 60, 73, 106, 216)),
    ("时间、动作与状态", (27, 28, 30, 40, 41, 42, 51, 56, 57, 69, 131)),
    ("原因、条件与对照", (34, 37, 38, 54, 74, 75, 85, 88, 225, 230)),
    ("引述、判断与说明", (36, 43, 44, 45, 53, 58, 59, 70, 97, 118)),
    ("变更、授受与责任", (35, 48, 49, 50, 52, 64, 65, 108, 110, 215)),
    ("会议与书面表达", (55, 76, 77, 78, 83, 277, 279, 281, 284, 130)),
    ("敬语、进展与确认", (187, 191, 81, 84, 311, 312, 321, 333, 337)),
]


# Stage each N2 construction once. Existing core grammar and its question IDs
# stay on their current days so already-synced work remains usable.
N2_BY_DAY = [
    (288, 289, 290, 291, 317, 331, 342, 347),
    (278, 287, 310, 334, 338, 339, 340),
    (301, 320, 322, 323, 324, 326, 329, 354),
    (294, 295, 296, 297, 309, 325, 336, 348),
    (285, 286, 305, 306, 307, 313, 315, 328),
    (283, 303, 304, 308, 314, 316, 335, 353, 355),
    (280, 292, 298, 299, 300, 302, 330, 346),
    (293, 318, 319, 327, 332, 341, 344, 345),
    (277, 279, 281, 284, 282, 349, 352),
    (311, 312, 321, 333, 337, 343, 350, 351),
]


# Shared Korean endings require concrete contexts and plausible neighboring forms.
TRANSFER_QUESTIONS = {
    "G0260": ("책, 잡지 등 몇 가지 예를 들어 보세요.\n机の上に本（　）雑誌があります。",
              "や", ["か", "と", "だけ"], "「や」列举部分例子，对应「책이나 잡지 같은 것」。「と」会把这两样作为完整列举。"),
    "G0261": ("커피나 홍차 중 하나면 좋겠다고 말해 보세요.\n飲み物はコーヒー（　）紅茶がいいです。",
              "か", ["や", "と", "も"], "「か」提出二选一；「や」举例，可能还有其他选项。"),
    "G0017": ("‘이 책은 비싸지 않아요.’에 해당하는 표현은?\nこの本は（　）。",
              "高くないです", ["高かったです", "高くなかったです", "高いです"],
              "「高い」的现在否定是「高くない」。过去否定才是「高くなかった」。"),
    "G0018": ("‘여기는 조용하지 않아요.’에 해당하는 표현은?\nここは（　）。",
              "静かではありません", ["静かでした", "静かではありませんでした", "静かです"],
              "「静か」现在否定用「ではありません」；「ではありませんでした」是过去否定。"),
}


SCENE_GROUPS = (
    ("开口介绍", "听漏时怎么问", "换种表达、确认理解"),
    ("找路与找出口", "选车、换乘与买票", "过闸、下车与坐过站"),
    ("问价与选商品", "比较与付款", "凭证与售后"),
    ("进店与等位", "点餐与饮食要求", "确认饮食安全、外带和结账"),
    ("了解房源与预约看房", "居住规则与报修", "垃圾、快递和配送"),
    ("初诊和描述症状", "补充病情与用药信息", "复诊、药局和紧急求助"),
    ("说明来意和确认材料", "填写、提交与开账户", "汇款、寄件和通知"),
    ("搭话与开话题", "回应与交流经历", "表示共情、邀约和结束聊天"),
    ("邀约和定见面地点", "改期、迟到与打电话", "传话、回电与重拨"),
    ("描述遗失与寄错", "核对订单与协商时限", "找到替代方案和确认后续"),
    ("自我介绍与了解现状", "前台与客户现场规则", "联系人、权限和合作"),
    ("搭话、请人帮忙、接事项", "排优先级与同步进度", "转达、延期和收尾"),
    ("开会、给结论、请求澄清", "确认前提和形成决议", "分工、纪要和反馈"),
    ("了解对象、流程和目标", "厘清规则、权限与范围", "量化需求和明确验收"),
    ("复用、分层、试作和瓶颈", "解释工数、依赖和计划", "异常情况、影响和评审"),
    ("给出和回应评审意见", "测试覆盖与复现", "预期、实际和后续"),
    ("发布安排与预案", "切换、监控和回退", "分批开放与发布后确认"),
    ("初报故障、范围和状态", "收集证据、缓解和核对影响", "更新、复旧和复盘"),
    ("寒暄、约时间与改期", "回复承诺和范围协商", "预算、附件和邮件收尾"),
    ("演示流程和状态", "邀请反馈、试操作和看资料", "交接、负责人和会议收尾"),
)


def read(name):
    return json.loads((SEED / name).read_text(encoding="utf-8"))


def read_scene_rows(name):
    lines = (SEED / name).read_text(encoding="utf-8").splitlines()
    rows = {}
    for line in lines:
        if not line or line.startswith("#"):
            continue
        day, content = line.split("\t")
        if int(day) in rows:
            raise ValueError(f"Repeated scenario day {day} in {name}")
        rows[int(day)] = content.split("｜")
    return rows


@lru_cache(maxsize=1)
def ordering():
    rows = {}
    for line in (SEED / "grammar-order.tsv").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        kid, content = line.split("\t")
        if kid in rows:
            raise ValueError(f"Repeated grammar ordering item: {kid}")
        rows[kid] = content.split("｜")
    return rows


def scene_quiz(scene):
    core = list(scene["quiz"])
    core.append(scene["use_question"])
    if len({row[1] for row in core}) != len(core):
        raise ValueError(f"Repeated situation application answer: day {scene['day']}")
    items = scene["items"]
    # Compare expressions from the same scene. Every sentence gets its own
    # recall prompt without displaying the original Japanese in the stem.
    for i, (ja, _, ko, _) in enumerate(items):
        peers = [row[0] for j, row in enumerate(items) if abs(j - i) <= 3 and j != i]
        random.Random(f"{scene['day']}-{i}").shuffle(peers)
        core.append((f"다음 상황에서 쓸 일본어를 고르세요.\n{ko}", ja, *peers[:2], scene["notes"][i]))
    return core


def situations():
    data = read("situations_life.json") + read("situations_work.json")
    if [row["day"] for row in data] != list(range(11, DAYS + 1)):
        raise ValueError("Expected exactly 20 sequential situation lessons")
    if any(len(row["items"]) != 15 or len(row["quiz"]) < 3 for row in data):
        raise ValueError("Each situation needs 15 sentences and at least three questions")
    if len({item[0] for row in data for item in row["items"]}) != 300:
        raise ValueError("Duplicate sentence in the 300-sentence course")
    notes = read_scene_rows("situation-notes.tsv")
    usage = read_scene_rows("situation-practice.tsv")
    for row in data:
        day = row["day"]
        row["notes"] = notes[day]
        row["groups"] = SCENE_GROUPS[day - 11]
        row["use_question"] = usage[day]
        if len(notes[day]) != 15 or len(usage[day]) != 5:
            raise ValueError(f"Incomplete editorial content: day {day}")
    return {row["day"]: row for row in data}


def questions(day, grammar, situation=None):
    number = day["day"]
    if situation:
        result = []
        for index, (prompt, answer, wrong1, wrong2, explanation) in enumerate(scene_quiz(situation), 1):
            qid = f"C30-{number:03d}-S{index:02d}"
            options = [answer, wrong1, wrong2]
            random.Random(qid).shuffle(options)
            result.append(dict(qid=qid, id=qid, type="mcq", prompt=prompt, options=options,
                               h=fnv(answer), oh=list(map(fnv, options)), answer=answer,
                               knowledge_ids=[], capability="usage", explanation=explanation))
        random.Random(number).shuffle(result)
        return result
    result = []
    for kid in day["new_grammar_ids"]:
        options = list(grammar_questions(number, grammar[kid], grammar.values()))
        question = next((q for q in options if q["qid"].endswith(("-use", "-form"))), options[-1])
        qid = f"C30-{number:03d}-{kid}"
        result.append(dict(question, id=qid, qid=qid))
        transfer = next((q for q in options if q["qid"].endswith("-ko")), None)
        if transfer is None:
            item = grammar[kid]
            transfer = build_question(
                number, kid, "ko", f"한국어 「{item['ko_equiv']}」에 해당하는 일본어 문형은?",
                item["pattern"], (g["pattern"] for g in grammar.values()
                                  if g["id"] != kid and g["jlpt"] == item["jlpt"]
                                  and g["ko_equiv"] != item["ko_equiv"]), "usage")
        if kid in TRANSFER_QUESTIONS:
            prompt, answer, distractors, explanation = TRANSFER_QUESTIONS[kid]
            transfer = build_question(number, kid, "ko", prompt, answer, distractors, "usage")
            transfer["explanation"] = explanation
        meaning = options[0]
        if question["qid"].endswith("-form") and any(q["qid"].endswith("-context") for q in options):
            meaning = next(q for q in options if q["qid"].endswith("-context"))
        if kid in ordering():
            prompt, answer, a, b, c, diagnosis = ordering()[kid]
            meaning = build_question(number, kid, "order", prompt, answer, [a, b, c], "usage")
            meaning["explanation"] = diagnosis
        for suffix, extra in enumerate((transfer, meaning), 1):
            extra_id = f"{qid}-{suffix}"
            result.append(dict(extra, id=extra_id, qid=extra_id))
    if len({q["prompt"] for q in result}) != len(result):
        raise ValueError(f"Repeated grammar prompt: day {number}")
    random.Random(number).shuffle(result)
    return result


def build():
    scenes = situations()
    assigned = [number for row in N2_BY_DAY for number in row]
    expected = {int(item["id"][1:]) for item in map(json.loads, (SEED / "grammar.jsonl").read_text().splitlines())
                if item["jlpt"] == "N2"}
    if set(assigned) != expected or len(assigned) != len(expected):
        raise ValueError(f"Missing or duplicate N2 points: {expected - set(assigned)}")
    days = []
    for number in range(1, DAYS + 1):
        scene = scenes.get(number)
        topic, ids = (scene["title"], ()) if scene else GRAMMAR[number - 1]
        if not scene:
            ids = tuple(dict.fromkeys((*ids, *N2_BY_DAY[number - 1])))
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
