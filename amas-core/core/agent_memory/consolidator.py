# -*- coding: utf-8 -*-
"""
ARMS 记忆巩固引擎 — ConsolidationEngine
著作权人：曹修达 v2.0

从日记里挑出决定、里程碑、教训，写进同一份 MEMORY.md 和 index.md。
同一条事件有稳定 id，再跑一次不会追加第二遍。
普通段落留在日记里，不进长期记忆。
"""

import hashlib
import re
from dataclasses import dataclass, field
from typing import List

from .config import Config
from .utils import read_md, today_str, now_str
from .index import IndexNetwork, normalize_tag
from .store import MemoryStore


@dataclass
class KeyEvent:
    """从日记中提取的一段。category 决定它会不会进入长期记忆。"""
    date: str = ""
    summary: str = ""
    category: str = "general"  # decision | milestone | lesson | todo | general
    tags: List[str] = field(default_factory=list)
    priority: int = 0
    source_file: str = ""

    @property
    def event_id(self):
        raw = "%s|%s|%s" % (self.date, self.category, self.summary[:160])
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


PROMOTABLE = {"decision", "milestone", "lesson"}


class ConsolidationEngine:
    """把日记里值得留下的句子收进长期记忆。"""

    CATEGORY_KEYWORDS = {
        "decision": ["决定", "选了", "改用", "换成", "决定采用", "decide", "chose", "switch to"],
        "milestone": ["完成", "上线", "发布", "搞定", "跑通", "里程碑", "finished", "launched", "v1.0", "done"],
        "lesson": ["教训", "血的教训", "学到", "下次注意", "lesson", "learned", "never again", "切记"],
        "todo": ["需要", "还没", "待做", "下一步", "计划", "todo", "pending", "next step"],
    }

    def __init__(self, config=None):
        self.config = config or Config()
        self.store = MemoryStore(self.config)
        self.index = IndexNetwork(self.config)

    def load_diaries(self, days=1):
        result = {}
        for date_str, path in self.store.list_diaries(days):
            content = read_md(path)
            if content.strip():
                result[date_str] = content
        return result

    def extract_key_events(self, diary_text, date=""):
        """按标题把日记分成块。这一步只切分，不决定写不写进长期记忆。"""
        events = []
        if not diary_text.strip():
            return events
        current_section = "general"
        buffer = []
        for line in diary_text.split("\n"):
            stripped = line.strip()
            heading = re.match(r"#{1,3}\s+(.+)", stripped)
            if heading:
                if buffer:
                    ev = self._make_event("\n".join(buffer), date, current_section)
                    if ev:
                        events.append(ev)
                    buffer = []
                current_section = self._categorize(heading.group(1))
                continue
            if stripped and not stripped.startswith(">"):
                buffer.append(stripped)
        if buffer:
            ev = self._make_event("\n".join(buffer), date, current_section)
            if ev:
                events.append(ev)
        return events

    def _categorize(self, text):
        text_lower = text.lower()
        for cat, keywords in self.CATEGORY_KEYWORDS.items():
            if any(kw in text_lower for kw in keywords):
                return cat
        return "general"

    def _make_event(self, text, date, category):
        text = text.strip()
        if not text or len(text) < 10:
            return None
        tags = []
        for raw in re.findall(r"#([\w\u4e00-\u9fff]+)", text):
            tag = normalize_tag(raw)
            if tag and tag not in tags:
                tags.append(tag)
        priority = 0
        if "!" in text or "！" in text or "❗" in text or "⚠️" in text:
            priority += 2
        if len(tags) >= 2:
            priority += 1
        if category in ("milestone", "lesson", "decision"):
            priority += 1
        summary = re.sub(r"\s+", " ", text).strip()[:200]
        return KeyEvent(
            date=date or today_str(),
            summary=summary,
            category=category,
            tags=tags,
            priority=min(priority, 5),
        )

    def promote(self, events):
        """决定、里程碑、教训留下。普通段落里带强调号、优先级到 2 的也留下。待办不进长期记忆。"""
        kept = []
        for ev in events:
            if ev.category == "todo":
                continue
            if ev.category in PROMOTABLE or ev.priority >= 2:
                kept.append(ev)
        kept.sort(key=lambda e: -e.priority)
        return kept

    def merge_to_longterm(self, events):
        """写入带 id 的一行。id 已在文件里则跳过。返回新写入的条数。"""
        if not events:
            return 0
        content = self.store._longterm_base()
        if not content.endswith("\n"):
            content += "\n"
        added = 0
        for ev in events:
            marker = "<!--amas:%s-->" % ev.event_id
            if marker in content:
                continue
            summary = re.sub(r"#\d+\b", "", ev.summary)
            summary = re.sub(r"\s+", " ", summary).strip()
            tag_str = " ".join("#%s" % t for t in ev.tags[:5])
            line = "- **%s** [%s] %s %s %s" % (ev.date, ev.category, marker, summary, tag_str)
            content += line.strip() + "\n"
            added += 1
        if added:
            from .utils import write_md
            write_md(self.store.config.longterm_path, content)
        return added

    def update_index(self, events):
        """给留下的事件追加节点。标签先过滤，纯数字不会进索引。"""
        count = 0
        for ev in events:
            tags = list(ev.tags)
            if not tags:
                tags = IndexNetwork._fallback_tags(ev.summary, limit=3)
            for tag in tags:
                node = self.index.add_tag(
                    tag=tag,
                    filepath="memory/%s.md" % ev.date,
                    context=ev.summary[:80],
                    date=ev.date,
                )
                if node is not None:
                    count += 1
        return count

    def nightly_consolidate(self, days=1):
        stats = {
            "diaries_read": 0,
            "events_extracted": 0,
            "events_kept": 0,
            "merged": 0,
            "tags_added": 0,
        }
        diaries = self.load_diaries(days)
        stats["diaries_read"] = len(diaries)
        all_events = []
        for date_str, content in diaries.items():
            all_events.extend(self.extract_key_events(content, date_str))
        kept = self.promote(all_events)
        stats["events_extracted"] = len(all_events)
        stats["events_kept"] = len(kept)
        stats["merged"] = self.merge_to_longterm(kept)
        stats["tags_added"] = self.update_index(kept)
        return stats

    def generate_report(self, stats):
        return "\n".join([
            "# 记忆巩固报告",
            "",
            "**执行时间:** %s" % now_str(),
            "**扫描日记:** %s 篇" % stats["diaries_read"],
            "**切出段落:** %s 条" % stats["events_extracted"],
            "**值得留下:** %s 条" % stats["events_kept"],
            "**新写入长期记忆:** %s 条" % stats["merged"],
            "**追加索引节点:** %s 个" % stats["tags_added"],
            "",
            "同一条再跑不会写第二次。日记没有删除。",
            "",
            "---",
            "*ARMS ConsolidationEngine v2.0*",
        ])
