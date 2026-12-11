# -*- coding: utf-8 -*-
"""v2：巩固可重复，检索能打到不在最近日历窗口里的文件，群聊读不到长期记忆。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))

from agent_memory.config import Config
from agent_memory.store import MemoryStore
from agent_memory.consolidator import ConsolidationEngine
from agent_memory.recall import recall
from agent_memory.reflex import ReflexEngine


class TestV2(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = Config(workspace=self.tmp)
        self.store = MemoryStore(self.cfg)
        self.store.init_storage()

    def test_consolidate_is_idempotent_and_drops_numeric_tags(self):
        self.store.create_diary(
            "2099-01-01",
            "今天天气不错大家随便聊聊就好了吧\n\n"
            "## 教训\n卦序 #62 不能当标签。下次要先备份再改索引。\n",
        )
        # 2099 不在「最近 1 天」里，改用今天的文件名由调用方保证。
        # 这里直接把巩固的读取换成这份日记：写到今天。
        from agent_memory.utils import today_str
        today = today_str()
        os.replace(
            self.cfg.diary_path("2099-01-01"),
            self.cfg.diary_path(today),
        )
        engine = ConsolidationEngine(self.cfg)
        engine.nightly_consolidate(1)
        first = self.store.read_longterm()
        engine.nightly_consolidate(1)
        second = self.store.read_longterm()
        self.assertEqual(first, second)
        self.assertEqual(first.count("<!--amas:"), 1)
        self.assertNotIn("#62", first)
        self.assertIn("[lesson]", first)
        self.assertNotIn("天气不错", first)

    def test_search_finds_old_diary(self):
        path = self.cfg.diary_path("2020-01-01")
        with open(path, "w", encoding="utf-8") as f:
            f.write("端粒组装在旧日记里，不在最近九十天。\n")
        found = recall("端粒组装", self.cfg)
        names = [name for name, _ in found["files"]]
        self.assertIn("2020-01-01.md", names)

    def test_group_session_hides_longterm(self):
        self.store.update_longterm([
            {"date": "2026-12-11", "summary": "只在主会话出现的句子", "tags": []},
        ])
        self.assertIn("只在主会话出现的句子", self.store.read_longterm())
        old = os.environ.get("AMAS_SESSION")
        os.environ["AMAS_SESSION"] = "group"
        try:
            self.assertEqual(MemoryStore(self.cfg).read_longterm(), "")
        finally:
            if old is None:
                os.environ.pop("AMAS_SESSION", None)
            else:
                os.environ["AMAS_SESSION"] = old

    def test_reflex_match_does_not_write(self):
        engine = ReflexEngine(self.cfg)
        rule = engine.match("记住这个")
        self.assertIsNotNone(rule)
        self.assertIn("日记", rule.action)
        self.assertFalse(os.path.exists(self.cfg.reflex_path))

    def test_inverted_index_is_on_the_search_path(self):
        with open(self.cfg.diary_path("2024-05-01"), "w", encoding="utf-8") as f:
            f.write("# 小畜\n端粒酶在这篇旧笔记里只出现一次。\n")
        bin_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "bin"))
        if bin_dir not in sys.path:
            sys.path.insert(0, bin_dir)
        import amas_index
        os.environ["AMAS_MEMORY"] = self.cfg.memory_path
        os.environ["AMAS_INDEX_MAP"] = os.path.join(self.cfg.memory_path, ".amas_index_map.json")
        try:
            amas_index.build()
            found = recall("端粒酶", self.cfg)
        finally:
            os.environ.pop("AMAS_MEMORY", None)
            os.environ.pop("AMAS_INDEX_MAP", None)
        names = [fn for _, fn in found["inverted"]]
        self.assertIn("2024-05-01.md", names)

    def test_seed_does_not_touch_identity_or_rich_index(self):
        from agent_memory.seed import SeedLoader
        identity = os.path.join(self.tmp, "IDENTITY.md")
        with open(identity, "w", encoding="utf-8") as f:
            f.write("原来的身份\n")
        with open(self.cfg.index_path, "w", encoding="utf-8") as f:
            f.write("**节点：保持不动**\n  ·关键词→ 不要覆盖\n")
        SeedLoader(self.cfg).load_seed(overwrite=True)
        self.assertEqual(open(identity, encoding="utf-8").read(), "原来的身份\n")
        self.assertIn("不要覆盖", open(self.cfg.index_path, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main(verbosity=2)
