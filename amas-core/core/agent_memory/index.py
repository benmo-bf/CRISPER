# -*- coding: utf-8 -*-
"""
ARMS 索引 — 一份节点，人和程序读同一份。
著作权人：曹修达 v2.0

v1 把索引写成四字段单行。2026-10-25 为了不抹掉七字段节点，
写入改去 index.md.rebuilt，结果新记忆进了没人读的文件。

v2 取消旁路文件。index.md 里的节点就是检索对象：
  旧的 **节点 / ·字段→ 块、### 节点 块、四字段单行，都能读。
  新节点以 ### 节点 追加到同一份文件末尾，不整篇重写。
  富索引上的 rebuild 直接拒绝，避免再把 167 个节点抹平。
"""

import hashlib
import os
import re
from collections import defaultdict

from .config import Config
from .utils import read_md, write_md, ensure_dir, parse_tags, strip_md, today_str

TAG_STOPWORDS = {
    "关键词", "标签", "节点", "文件", "引申", "情境", "情绪", "阶段", "时间",
    "完成", "todo", "TODO", "memory", "index", "MEMORY", "index.md",
    "MEMORY.md", "learnings.md", "projects.md", "todos.md", "workflows.md",
    "infra.md", "identity.md", "keywords.md", "skills.md", "ops-reference.md",
}
MAX_REBUILD_BYTES = 2_000_000
RICH_MARKERS = ("**节点", "### 节点", "·关键词→", "·情境→", "·引申→")
TAG_MEANINGFUL = re.compile(r"[\u4e00-\u9fff]{2}|[A-Za-z]{3,}")
FIELD_RE = re.compile(
    r"^\s*(?:[·•]\s*)?(?:-\s*)?(时间|关键词|阶段|情境|情绪|文件|引申)\s*[→:：]\s*(.*)$"
)
RICH_HEAD_RE = re.compile(r"^\*\*节点[：:](.+?)\*\*\s*$")
CANON_HEAD_RE = re.compile(r"^###\s+节点\s+(\S+)\s+·\s+(\d{4}-\d{2}-\d{2})\s*$")
DATE_RE = re.compile(r"(20\d{2}-\d{2}-\d{2})")

INDEX_HEADER = """# 记忆索引

> 节点是唯一读面。检索读这份文件，新节点只追加，不整篇重写。
> 检索命令：agent-memory search

---
"""


def normalize_tag(tag):
    """规整标签：去首尾空白与 # 号；纯数字、过短、停用词一律视为无效。"""
    t = (tag or "").strip().strip('"\'“”‘’—…·').lstrip("#").strip()
    if len(t) < 2:
        return ""
    if t.isdigit():
        return ""
    if t.lower() in {s.lower() for s in TAG_STOPWORDS}:
        return ""
    if not TAG_MEANINGFUL.search(t):
        return ""
    return t


def is_rich_index(content):
    """七字段节点或已追加的 ### 节点。这种文件禁止整篇重写。"""
    if not content:
        return False
    if len(content) > 20000:
        return True
    return any(m in content for m in RICH_MARKERS)


def _split_parts(value):
    out = []
    for part in re.split(r"\s*/\s*|、|，|,", value or ""):
        part = part.strip().strip("→").strip()
        if len(part) < 2 or part.isdigit():
            continue
        if part not in out:
            out.append(part)
    return out


def _is_head(line):
    s = line.strip()
    return s.startswith("**节点") or s.startswith("### 节点")


def make_node_id(tag, filepath, date, context):
    raw = "%s|%s|%s|%s" % (tag or "", filepath or "", date or "", (context or "")[:80])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


class MemoryNode:
    """一个记忆节点。tag / filepath / context 留着，兼容只认这四字段的调用方。"""

    def __init__(self, title="", keywords=None, time="", stage="", situation="",
                 emotion="", files=None, extension="", date="", tag="",
                 filepath="", context="", node_id=""):
        self.title = title or ""
        self.keywords = list(keywords or [])
        self.time = time or ""
        self.stage = stage or ""
        self.situation = situation or ""
        self.emotion = emotion or ""
        self.files = list(files or [])
        self.extension = extension or ""
        self.date = date or today_str()
        self.tag = tag or (self.keywords[0] if self.keywords else self.title)
        self.filepath = filepath or (self.files[0] if self.files else "")
        self.context = context or self.situation or self.extension or self.title
        self.id = node_id or make_node_id(self.tag, self.filepath, self.date, self.context)

    def haystack(self):
        parts = [self.title, self.tag, self.time, self.stage, self.situation,
                 self.emotion, self.extension, self.context, self.filepath, self.date]
        parts.extend(self.keywords)
        parts.extend(self.files)
        return "\n".join(p for p in parts if p)

    def label(self):
        if self.title and not re.fullmatch(r"[0-9a-f]{12}", self.title):
            return self.title
        if self.keywords:
            return " / ".join(self.keywords[:4])
        return self.tag or self.id


class IndexNode(MemoryNode):
    """v1 的四字段单行。解析后就是普通节点。"""

    def __init__(self, tag, filepath="", context="", date=""):
        super().__init__(
            title=tag, keywords=[tag] if tag else [], situation=context,
            date=date, tag=tag, filepath=filepath, context=context,
            files=[filepath] if filepath else [],
        )

    def to_line(self):
        return "- **#%s** — [%s](%s) — %s _(%s)_" % (
            self.tag, os.path.basename(self.filepath or ""), self.filepath,
            self.context, self.date,
        )

    @classmethod
    def from_line(cls, line):
        m = re.match(
            r"-\s+\*\*#(.+?)\*\*\s*—\s*\[(.+?)\]\((.+?)\)\s*—\s*(.+?)\s*_\((.+?)\)_",
            line,
        )
        if m:
            return cls(tag=m.group(1), filepath=m.group(3), context=m.group(4), date=m.group(5))
        m2 = re.match(r"-\s+\*\*#(.+?)\*\*", line)
        if m2:
            return cls(tag=m2.group(1))
        return None


def _node_from_fields(data, title, date, node_id=""):
    keywords = _split_parts(data.get("关键词", ""))
    files = _split_parts(data.get("文件", ""))
    found = DATE_RE.search(title or "")
    if found:
        date = found.group(1)
    elif data.get("时间"):
        t = DATE_RE.search(data["时间"])
        if t and not date:
            date = t.group(1)
    return MemoryNode(
        title=(title or "").strip(),
        keywords=keywords,
        time=data.get("时间", ""),
        stage=data.get("阶段", ""),
        situation=data.get("情境", ""),
        emotion=data.get("情绪", ""),
        files=files,
        extension=data.get("引申", ""),
        date=date or today_str(),
        node_id=node_id,
    )


def parse_nodes(text):
    """从 index.md 读出全部节点。不写文件。"""
    lines = text.splitlines()
    nodes = []
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        rich = RICH_HEAD_RE.match(stripped)
        if rich:
            data = {}
            j = i + 1
            while j < len(lines) and not _is_head(lines[j]):
                fm = FIELD_RE.match(lines[j])
                if fm:
                    data[fm.group(1)] = fm.group(2).strip()
                j += 1
            nodes.append(_node_from_fields(data, rich.group(1), ""))
            i = j
            continue
        canon = CANON_HEAD_RE.match(stripped)
        if canon:
            data = {}
            j = i + 1
            while j < len(lines):
                if not lines[j].strip():
                    j += 1
                    break
                if _is_head(lines[j]):
                    break
                fm = FIELD_RE.match(lines[j])
                if fm:
                    data[fm.group(1)] = fm.group(2).strip()
                j += 1
            title = data.get("关键词", "")
            nodes.append(_node_from_fields(data, title, canon.group(2), canon.group(1)))
            i = j
            continue
        thin = IndexNode.from_line(stripped)
        if thin and normalize_tag(thin.tag):
            nodes.append(thin)
        i += 1
    return nodes


def render_node(node):
    keywords = " / ".join(node.keywords) if node.keywords else (node.tag or "")
    files = " / ".join(node.files) if node.files else (node.filepath or "")
    return "\n".join([
        "### 节点 %s · %s" % (node.id, node.date or today_str()),
        "- 时间：%s" % (node.time or node.date or ""),
        "- 关键词：%s" % keywords,
        "- 阶段：%s" % (node.stage or ""),
        "- 情境：%s" % (node.situation or node.context or ""),
        "- 情绪：%s" % (node.emotion or ""),
        "- 文件：%s" % files,
        "- 引申：%s" % (node.extension or ""),
        "",
    ])


class IndexNetwork:
    """读 index.md 里的节点，并把新节点追加进同一份文件。"""

    def __init__(self, config=None):
        self.config = config or Config()
        self._nodes = []
        self._loaded = False

    def _load(self):
        self._nodes = parse_nodes(read_md(self.config.index_path))
        self._loaded = True

    def _ensure_loaded(self):
        if not self._loaded:
            self._load()

    def _append_block(self, node):
        path = self.config.index_path
        existing = read_md(path)
        if node.id and node.id in existing:
            return path
        if not existing.strip():
            existing = INDEX_HEADER
        if not existing.endswith("\n"):
            existing += "\n"
        ensure_dir(self.config.memory_path)
        write_md(path, existing + "\n" + render_node(node))
        return path

    def _write_canonical(self):
        """只用于空文件或 v1 四字段薄索引。富索引调用这里会抛错。"""
        path = self.config.index_path
        existing = read_md(path)
        if is_rich_index(existing):
            raise RuntimeError("拒绝重写富索引：%s" % path)
        body = [INDEX_HEADER.rstrip(), ""]
        for node in self._nodes:
            body.append(render_node(node).rstrip())
            body.append("")
        ensure_dir(self.config.memory_path)
        write_md(path, "\n".join(body).rstrip() + "\n")
        return path

    def _save(self, force=False):
        """兼容旧调用。富索引不重写；force 也不再表示覆盖。"""
        path = self.config.index_path
        if is_rich_index(read_md(path)):
            print("[AMaS] 富索引不整篇重写：%s" % path)
            return path
        return self._write_canonical()

    def add_tag(self, tag, filepath, context="", date=""):
        """追加一个节点。无效标签返回 None。同一标签同一文件不重复追加。"""
        tag = normalize_tag(tag)
        if not tag:
            return None
        self._ensure_loaded()
        for node in self._nodes:
            keys = set(node.keywords) | ({node.tag} if node.tag else set())
            if tag in keys and (node.filepath or "") == (filepath or ""):
                return node
        node = MemoryNode(
            title=tag,
            keywords=[tag],
            situation=context,
            context=context,
            files=[filepath] if filepath else [],
            filepath=filepath or "",
            date=date or today_str(),
            tag=tag,
        )
        self._nodes.append(node)
        if not getattr(self, "_batch", False):
            self._append_block(node)
        return node

    @staticmethod
    def _fallback_tags(text, limit=8):
        """没有 #标签 时，从标题、加粗、引号里取候选词。"""
        def ok(t, maxlen):
            if not t or len(t) > maxlen:
                return False
            if re.search(r"[0-9:：/|→\[\]（）()]", t):
                return False
            if any(ord(ch) > 0x1F000 for ch in t):
                return False
            return True

        terms, heads = [], []
        for line in text.split("\n"):
            s = line.strip()
            m = re.match(r"^#{1,6}\s+(.+)$", s)
            if m:
                heads.append(m.group(1).strip())
            for m2 in re.finditer(r"\*\*([^*]{2,16})\*\*", line):
                terms.append(m2.group(1).strip())
            for m3 in re.finditer(r"[「『]([^」』]{2,16})[」』]", line):
                terms.append(m3.group(1).strip())
        out = []
        for c in terms + heads:
            maxlen = 16 if c in terms else 12
            t = normalize_tag(c)
            t = re.sub(r"\s+", " ", t).strip()
            if ok(t, maxlen) and t not in out:
                out.append(t)
            if len(out) >= limit:
                break
        return out

    def add_tags_from_text(self, text, filepath, date=""):
        tags = [normalize_tag(t) for t in parse_tags(text)]
        tags = [t for t in tags if t]
        if not tags:
            tags = self._fallback_tags(text)
        lines = text.split("\n")
        for tag in tags:
            context = ""
            for line in lines:
                if ("#%s" % tag) in line or tag in line:
                    context = strip_md(line)[:80]
                    break
            self.add_tag(tag, filepath, context, date)

    def search(self, query):
        """在已加载的节点里找。查询按空白拆开，每一段都要出现。"""
        self._ensure_loaded()
        parts = [p for p in re.split(r"\s+", (query or "").strip().lower()) if p]
        if not parts:
            return []
        hits = []
        for node in self._nodes:
            hay = node.haystack().lower()
            if all(p in hay for p in parts):
                hits.append(node)
        return hits[:self.config.MAX_SEARCH_RESULTS]

    def get_network(self, tag):
        """同一文件里、带这个关键词的节点。"""
        self._ensure_loaded()
        files = set()
        for node in self._nodes:
            keys = set(node.keywords) | ({node.tag} if node.tag else set())
            if tag in keys and node.filepath:
                files.add(node.filepath)
        related = defaultdict(list)
        for node in self._nodes:
            if node.filepath in files:
                related[node.filepath].append(node)
        return dict(related)

    def list_tags(self):
        self._ensure_loaded()
        counts = defaultdict(int)
        for node in self._nodes:
            keys = node.keywords or ([node.tag] if node.tag else [])
            for key in keys:
                if key:
                    counts[key] += 1
        return sorted(counts.items(), key=lambda x: -x[1])

    def rebuild_from_memory(self, source_dir=None, force=False):
        """从日记和专题重建薄索引。

        文件里已经有七字段节点时直接返回，force 也不覆盖。
        """
        source_dir = source_dir or self.config.memory_path
        path = self.config.index_path
        existing = read_md(path)
        if is_rich_index(existing):
            self._load()
            print("[AMaS] 富索引已在，不重写。检索直接读 %s" % path)
            return True
        if not os.path.isdir(source_dir):
            return False
        self._nodes = []
        self._batch = True
        try:
            for fname in sorted(os.listdir(source_dir)):
                if not fname.endswith(".md") or fname in ("index.md", "keywords.md", "MEMORY.md"):
                    continue
                fpath = os.path.join(source_dir, fname)
                if not os.path.isfile(fpath):
                    continue
                try:
                    if os.path.getsize(fpath) > MAX_REBUILD_BYTES:
                        continue
                except OSError:
                    continue
                m = re.match(r"(\d{4})-(\d{2})-(\d{2})", fname)
                date = "%s-%s-%s" % m.groups() if m else ""
                self.add_tags_from_text(read_md(fpath), fpath, date)
        finally:
            self._batch = False
        out = self._write_canonical()
        print("[AMaS] rebuilt %d nodes -> %s" % (len(self._nodes), out))
        return True
