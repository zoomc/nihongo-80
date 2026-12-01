"""v10 回归：页面只留内容、练习一整块、小日语文字与注音、完成按钮→云端→skill。

这些断言锁住 2026-11-08 的重构，防止后续又把顶部控件、分段练习、学习口令加回来。
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def page(day, view="day"):
    return (ROOT / f"web/{view}-{day:03d}.html").read_text(encoding="utf-8")


def data(day):
    return json.loads((ROOT / ("web/data/day-%03d.json" % day)).read_text(encoding="utf-8"))


class TestSimplifiedPage(unittest.TestCase):
    def test_no_top_or_bottom_junk_on_every_day(self):
        junk = ("modeBtn", "背诵模式", "网页 42 分钟", "id=\"sentences\"", "综合小测",
                "再练7题", "翻页练习", "学习口令", "导出待同步记录", "导出作答",
                "保存本次作答", "lesson-nav", "study.js", "data-view", "studySync",
                "错题与复习集</a>", "id=\"quiz\"")
        for day in (1, 7, 10, 11, 21, 30):
            h = page(day)
            for word in junk:
                self.assertNotIn(word, h, "Day %d 仍含 %s" % (day, word))

    def test_only_two_blocks_and_one_finish_button(self):
        h = page(7)
        self.assertIn('id="grammar"', h)
        self.assertIn('href="/practice-007.html"', h)
        self.assertNotIn('id="questions"', h)
        self.assertNotIn('id="finish"', h)
        h = page(7, "practice")
        self.assertNotIn('id="grammar"', h)
        self.assertEqual(h.count('id="finish"'), 1)
        self.assertEqual(h.count('<button class="btn primary" id="finish"'), 1)
        self.assertIn("完成</button>", h)
        self.assertNotIn("accessKey", h)

    def test_masking_is_one_floating_control_for_whole_blocks(self):
        """遮盖只由右下角悬浮按钮控制，作用于整个大区，不做单项开关。"""
        h = page(7)
        self.assertNotIn('class="mask-switch"', h)
        grammar = h[h.index('id="grammar"'):h.index('</section>')]
        self.assertIn('data-role="ja"', grammar)
        self.assertIn('data-role="zh"', grammar)
        js = (ROOT / "web/assets/app.js").read_text(encoding="utf-8")
        for token in ("scope-fab", "SCOPE_NEXT", "activeScope", "mountFab", "fabLabel"):
            self.assertIn(token, js, "遮盖脚本缺 %s" % token)
        css = (ROOT / "web/assets/app.css").read_text(encoding="utf-8")
        self.assertIn(".scope-fab", css)
        self.assertNotIn(".mask-switch", css)

    def test_small_japanese_above_chinese_and_speakable_examples(self):
        h = page(7)
        self.assertGreater(h.count('class="ex-ja"'), 3, "语法例句不足")
        self.assertIn("data-speak=", h, "语法例句要有设备朗读按钮")


class TestMergedQuestions(unittest.TestCase):
    def test_all_days_cover_every_new_grammar(self):
        cur = json.loads((ROOT / "curriculum/curriculum.json").read_text(encoding="utf-8"))
        for d in cur["days"]:
            qs = data(d["day"])["questions"]
            covered = {k for q in qs for k in (q.get("knowledge_ids") or [])}
            need = set(d["new_grammar_ids"])
            self.assertFalse(need - covered, "Day %d 未覆盖：%s" % (d["day"], sorted(need - covered)[:5]))
            self.assertLessEqual(len(qs), 65)
            self.assertEqual(len({q["qid"] for q in qs}), len(qs))
            for q in qs:
                self.assertNotIn("answer", q)
                self.assertNotIn("rationale", q)
                self.assertEqual(len(q["options"]), 4 if d["day"] <= 10 else 3)
                self.assertIn(q["h"], q["oh"])

    def test_daily_question_quota_per_knowledge_point(self):
        from collections import Counter
        for day in (1, 7, 10):
            c = Counter(k for q in data(day)["questions"] for k in (q.get("knowledge_ids") or []))
            d = data(day)
            expected = {g["id"]: 3 for g in d["grammar"]}
            self.assertEqual(c, expected, "Day %d 每个考点题数" % day)

    def test_questions_have_a_separate_one_at_a_time_view(self):
        h = page(7, "practice")
        self.assertEqual(h.count('id="questions"'), 1)
        self.assertNotIn("data-view-panel", h)
        self.assertIn("上一题", h)
        self.assertIn("下一题", h)
        self.assertGreaterEqual(h.count('class="q" hidden'), 6)
        self.assertEqual(h.count('class="q"'), len(data(7)["questions"]))
        self.assertNotIn('"answer"', h, "页面里不能出现明文答案")


class TestProgressChain(unittest.TestCase):
    def test_finish_posts_to_progress_api_without_user_key(self):
        js = (ROOT / "web/assets/app.js").read_text(encoding="utf-8")
        self.assertIn("/api/course-progress", js)
        self.assertNotIn("X-NH80-Key", js, "页面不该再要求学习口令或密钥")
        self.assertNotIn("/api/events", js)
        self.assertIn("self_rating", js)
        self.assertIn("wrong_summary", js)
        self.assertIn("completed_at", js)

    def test_worker_and_migration_exist(self):
        ts = (ROOT / "deploy/worker/src/index.ts").read_text(encoding="utf-8")
        self.assertIn("/api/progress", ts)
        self.assertIn("study_progress", ts)
        self.assertTrue((ROOT / "deploy/migrations/0006_progress_120.sql").is_file())
        sql = (ROOT / "deploy/migrations/0006_progress_120.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE IF NOT EXISTS study_progress", sql)
        self.assertRegex(sql, r"day\s+INTEGER PRIMARY KEY")

    def test_skill_and_cli_available_to_any_agent(self):
        skill = ROOT / "skills/nh80-progress/SKILL.md"
        self.assertTrue(skill.is_file())
        self.assertTrue((ROOT / ".workbuddy/skills/nh80-progress/SKILL.md").is_file())
        self.assertTrue((Path.home() / ".workbuddy/skills/nh80-progress/SKILL.md").is_file())
        self.assertIn("name: nh80-progress", skill.read_text(encoding="utf-8"))
        self.assertIn("self_reported", skill.read_text(encoding="utf-8"))
        self.assertTrue((ROOT / "scripts/progress_read.py").is_file())
        r = subprocess.run([sys.executable, str(ROOT / "scripts/progress_read.py"), "--help"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("--latest", r.stdout)
        self.assertIn("--day", r.stdout)
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("nh80-progress", agents)

    def test_no_plaintext_answer_key_in_git(self):
        tracked = subprocess.run(["git", "ls-files", "deploy/worker/src/generated-key.json"],
                                 cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(tracked.stdout.strip(), "", "明文答案表不应入库")
        self.assertIn("generated-key.json", (ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_service_worker_bumped(self):
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertRegex(sw, r"nh80-v21-[0-9a-f]{12}")
        self.assertNotIn("nh80-v5.1-", sw)
        self.assertIn("/api/", sw)

    def test_release_guard_passes(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/release_guard.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('"paid_features": false', r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
