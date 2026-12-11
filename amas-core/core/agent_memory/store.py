# -*- coding: utf-8 -*-
"""
ARMS 核心存储模块 — MemoryStore
著作权人：曹修达 v2.0

日记、长期记忆、索引都在同一个记忆根目录。
长期记忆的写入只进 memory/MEMORY.md。工作区根上的旧 MEMORY.md 只在新文件还空着时读一次。
"""

import os
from datetime import datetime, timedelta

from .config import Config
from .utils import ensure_dir, read_md, write_md, append_md, today_str, list_md_files

SKIP_SCAN = {"index.md", "keywords.md"}
LONGTERM_HEADER = """# MEMORY.md — 长期记忆

*初始化于 {date}*

只收决定、里程碑、教训。同一条不写第二次。日记原文留在当天的文件里。

---
"""


class MemoryStore:
    """日记和长期记忆的读写。"""

    def __init__(self, config=None):
        self.config = config or Config()

    def create_diary(self, date_str=None, content=""):
        date_str = date_str or today_str()
        path = self.config.diary_path(date_str)
        if os.path.exists(path) and not content:
            return path
        write_md(path, content)
        return path

    def get_diary(self, date_str=None):
        date_str = date_str or today_str()
        return read_md(self.config.diary_path(date_str))

    def append_diary(self, date_str=None, content=""):
        date_str = date_str or today_str()
        path = self.config.diary_path(date_str)
        append_md(path, content)
        return path

    def list_diaries(self, days=30):
        """最近 N 个日历日里实际存在的日记。最新在前。"""
        result = []
        now = datetime.now()
        for i in range(days):
            d = now - timedelta(days=i)
            ds = d.strftime("%Y-%m-%d")
            path = self.config.diary_path(ds)
            if os.path.exists(path):
                result.append((ds, path))
        return result

    def search_diaries(self, keyword, days=90):
        result = []
        for ds, path in self.list_diaries(days):
            content = read_md(path)
            pos = content.lower().find(keyword.lower())
            if pos < 0:
                continue
            start = max(0, pos - 40)
            end = min(len(content), pos + len(keyword) + 40)
            result.append((ds, content[start:end].replace("\n", " ")))
        return result

    def search_files(self, keyword, limit=8):
        """在记忆根目录的全部 markdown 里找，不要求文件名是最近的日期。"""
        root = self.config.memory_path
        if not keyword or not os.path.isdir(root):
            return []
        key = keyword.lower()
        hits = []
        for fn in sorted(os.listdir(root)):
            if not fn.endswith(".md") or fn in SKIP_SCAN:
                continue
            path = os.path.join(root, fn)
            if not os.path.isfile(path):
                continue
            try:
                if os.path.getsize(path) > self.config.MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            content = read_md(path)
            pos = content.lower().find(key)
            if pos < 0:
                continue
            start = max(0, pos - 40)
            end = min(len(content), pos + len(keyword) + 40)
            hits.append((fn, content[start:end].replace("\n", " ")))
            if len(hits) >= limit:
                break
        return hits

    def expired_diaries(self, days=None):
        """文件名日期早于保留天数的日记。只列出，不删除。"""
        days = self.config.DIARY_RETENTION_DAYS if days is None else days
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        found = []
        root = self.config.memory_path
        if not os.path.isdir(root):
            return found
        for fn in sorted(os.listdir(root)):
            if len(fn) == 13 and fn.endswith(".md") and fn[:10] < cutoff and fn[4] == "-" and fn[7] == "-":
                found.append(os.path.join(root, fn))
        return found

    def _session_is_group(self):
        return os.environ.get("AMAS_SESSION", "main") == "group"

    def read_longterm(self):
        """群聊会话不返回长期记忆。主会话优先读记忆根目录里的 MEMORY.md。"""
        if self._session_is_group():
            return ""
        text = read_md(self.config.longterm_path)
        if text.strip():
            return text
        legacy = self.config.legacy_longterm_path
        if os.path.abspath(legacy) != os.path.abspath(self.config.longterm_path):
            return read_md(legacy)
        return text

    def _longterm_base(self):
        content = read_md(self.config.longterm_path)
        if content.strip():
            return content
        legacy = self.config.legacy_longterm_path
        if os.path.abspath(legacy) != os.path.abspath(self.config.longterm_path):
            old = read_md(legacy)
            if old.strip():
                return old
        return LONGTERM_HEADER.format(date=today_str())

    def update_longterm(self, events):
        """把一组事件追加到记忆根目录的 MEMORY.md。已有同一句则跳过。"""
        content = self._longterm_base()
        if not content.endswith("\n"):
            content += "\n"
        for ev in events:
            summary = ev.get("summary", "")
            if summary and summary in content:
                continue
            tag_str = " ".join("`#%s`" % t for t in ev.get("tags", []))
            line = "- **%s** — %s %s\n" % (ev["date"], summary, tag_str)
            content += line
        write_md(self.config.longterm_path, content)
        return True

    def append_longterm(self, text):
        content = self._longterm_base()
        if not content.endswith("\n"):
            content += "\n"
        write_md(self.config.longterm_path, content + text.strip() + "\n")
        return True

    def get_thematic(self, name):
        return read_md(os.path.join(self.config.memory_path, "%s.md" % name))

    def list_thematics(self):
        files = list_md_files(self.config.memory_path)
        skip = {"index", "MEMORY"}
        return [f[:-3] for f in files if f[:-3] not in skip and not _is_diary_name(f)]

    def update_thematic(self, name, content, append=False):
        path = os.path.join(self.config.memory_path, "%s.md" % name)
        if append and os.path.exists(path):
            append_md(path, "\n---\n%s" % content)
        else:
            write_md(path, content)
        return path

    def init_storage(self):
        ensure_dir(self.config.memory_path)
        ensure_dir(self.config.system_path)
        if not os.path.exists(self.config.longterm_path):
            legacy = self.config.legacy_longterm_path
            old = ""
            if os.path.abspath(legacy) != os.path.abspath(self.config.longterm_path):
                old = read_md(legacy)
            if old.strip():
                write_md(self.config.longterm_path, old)
            else:
                write_md(self.config.longterm_path, LONGTERM_HEADER.format(date=today_str()))
        if not os.path.exists(self.config.index_path):
            write_md(
                self.config.index_path,
                "# 记忆索引\n\n> 节点是唯一读面。新节点只追加，不整篇重写。\n\n*初始化于 %s*\n\n---\n" % today_str(),
            )
        return True


def _is_diary_name(filename):
    stem = filename[:-3] if filename.endswith(".md") else filename
    return len(stem) == 10 and stem[4] == "-" and stem[7] == "-" and stem.replace("-", "").isdigit()
