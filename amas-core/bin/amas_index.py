#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""amas_index.py — AMaS 倒排索引（词 → 文件，tf·idf + 中文 2-gram）

只读：永不改动任何 .md。倒排表是缓存，不是另一份记忆。
记忆根目录：AMAS_MEMORY，其次 AMAS_MEMORY_DIR，再其次 ./memory，
最后才是这台机器上曾经用过的 /database/ai/crisper/memory（目录还在才用）。

用法:
  amas_index.py build
  amas_index.py query 污染 OOM
  amas_index.py stats
  amas_index.py coverage
"""
import json
import math
import os
import re
import sys
from collections import defaultdict

SKIP = {"index.md", "keywords.md"}
CJK = re.compile(r"[\u4e00-\u9fff]{2,}")
LAT = re.compile(r"[A-Za-z][A-Za-z0-9_.+-]{1,}")
HEAD = re.compile(r"^#{1,6}\s+(.+)$")
BOLD = re.compile(r"\*\*([^*]{2,40})\*\*")
QUOTE = re.compile(r"[「『]([^」』]{2,40})[」』]")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")

MAX_TERMS_PER_FILE = 60
RARE_DF = 5
MAX_FILE_BYTES = 2_000_000
GENERIC_DF_RATIO = 0.40
STOP = {"关键词", "标签", "节点", "文件", "引申", "情境", "情绪", "阶段", "时间", "完成"}
LEGACY_MEM = "/database/ai/crisper/memory"


def mem_dir():
    for key in ("AMAS_MEMORY", "AMAS_MEMORY_DIR"):
        value = os.environ.get(key)
        if value:
            return value
    here = os.path.join(os.getcwd(), "memory")
    if os.path.isdir(here):
        return here
    if os.path.isdir(LEGACY_MEM):
        return LEGACY_MEM
    return here


def map_path():
    explicit = os.environ.get("AMAS_INDEX_MAP")
    if explicit:
        return explicit
    return os.path.join(mem_dir(), ".amas_index_map.json")


def list_md():
    root = mem_dir()
    out = []
    if not os.path.isdir(root):
        return out
    for fn in sorted(os.listdir(root)):
        if not fn.endswith(".md") or fn in SKIP:
            continue
        path = os.path.join(root, fn)
        if not os.path.isfile(path):
            continue
        try:
            if os.path.getsize(path) > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        out.append(fn)
    return out


def bag_of(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except OSError:
        return {}
    hot = []
    for line in text.split("\n"):
        s = line.strip()
        m = HEAD.match(s)
        if m:
            hot.append(m.group(1))
        for found in BOLD.finditer(line):
            hot.append(found.group(1))
        for found in QUOTE.finditer(line):
            hot.append(found.group(1))
        if "关键词" in line or "标签" in line:
            hot.append(line)
    bag = defaultdict(int)
    for chunk in hot:
        for w in CJK.findall(chunk):
            bag[w] += 3
        for w in LAT.findall(chunk):
            bag[w.lower()] += 3
    for w in CJK.findall(text):
        bag[w] += 1
    for w in LAT.findall(text):
        bag[w.lower()] += 1
    for s in STOP:
        bag.pop(s, None)
    bag.pop("todo", None)
    return bag


def build():
    root = mem_dir()
    files = list_md()
    bags = {fn: bag_of(os.path.join(root, fn)) for fn in files}
    df = defaultdict(int)
    for bag in bags.values():
        for term in bag:
            df[term] += 1
    inv = {}
    pairs = 0
    for fn, bag in bags.items():
        top = sorted(bag.items(), key=lambda x: -x[1])[:MAX_TERMS_PER_FILE]
        keep = {t for t, _ in top} | {t for t in bag if df[t] <= RARE_DF}
        for term in keep:
            inv.setdefault(term, []).append([fn, bag[term]])
            pairs += 1
    for term in inv:
        inv[term].sort(key=lambda x: (-x[1], x[0]))
    df_out = {term: len(posts) for term, posts in inv.items()}
    data = {
        "built_from": root,
        "files": len(files),
        "n_files": len(files),
        "terms": len(inv),
        "pairs": pairs,
        "df": df_out,
        "index": inv,
    }
    out = map_path()
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, out)
    print("built %s: files=%d terms=%d pairs=%d size=%dKB"
          % (out, len(files), len(inv), pairs, os.path.getsize(out) // 1024))


def load():
    with open(map_path(), encoding="utf-8") as f:
        return json.load(f)


def _idf(data, term):
    n = data.get("n_files") or data.get("files") or 1
    freq = data.get("df", {}).get(term, 1)
    weight = math.log(1.0 + n / max(freq, 1))
    if freq > GENERIC_DF_RATIO * n:
        weight *= 0.15
    return weight


def _grams(word):
    """中文 2-gram；拉丁词整体保留。"""
    if re.fullmatch(r"[A-Za-z0-9_.+-]+", word):
        return [word.lower()]
    out = []
    for seg in CJK.findall(word):
        if len(seg) == 2:
            out.append(seg)
        else:
            out.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    out.extend(w.lower() for w in LAT.findall(word))
    return out


def _keys_for(idx, word):
    keys = [k for k in (word, word.lower()) if k in idx]
    if keys:
        return keys
    keys = [k for k in _grams(word) if k in idx]
    if keys:
        return keys
    low = word.lower()
    return [t for t in idx if len(t) > len(low) and low in t.lower()][:20]


def query_hits(words, limit=12):
    """返回 [(score, filename), ...]。倒排表不存在时返回空列表。"""
    if not words or not os.path.exists(map_path()):
        return []
    data = load()
    idx = data["index"]
    scores = defaultdict(float)
    covered = defaultdict(int)
    for word in words:
        keys = _keys_for(idx, word)
        if not keys:
            continue
        for key in keys:
            idf = _idf(data, key)
            for fn, tf in idx.get(key, []):
                scores[fn] += tf * idf
                covered[fn] += 1
    if not scores:
        return []
    need = max(1, len(_grams("".join(words))) // 2)
    rows = sorted(scores.items(), key=lambda x: -(x[1] * (1 + 0.5 * min(covered[x[0]], 3))))
    picked = []
    for fn, score in rows:
        if covered[fn] < min(need, 2) and len(rows) > 5:
            continue
        picked.append((score, fn))
        if len(picked) >= limit:
            break
    if not picked:
        picked = [(score, fn) for fn, score in rows[:limit]]
    return picked


def query(words, limit=12):
    rows = query_hits(words, limit=limit)
    if not rows:
        print("(no hit)")
        return
    for score, fn in rows:
        print("%8.2f  memory/%s" % (score, fn))


def stats():
    data = load()
    print("files=%d terms=%d pairs=%d built_from=%s"
          % (data["files"], data["terms"], data["pairs"], data["built_from"]))
    top = sorted(data["index"].items(), key=lambda kv: -len(kv[1]))[:10]
    for term, posts in top:
        print("  %-14s %d files" % (term, len(posts)))


def coverage():
    root = mem_dir()
    idx_path = os.path.join(root, "index.md")
    idx = ""
    if os.path.exists(idx_path):
        with open(idx_path, encoding="utf-8", errors="ignore") as f:
            idx = f.read()
    diaries = [fn for fn in list_md() if DATE.match(fn)]
    missing = [fn for fn in diaries if fn[:10] not in idx and fn not in idx]
    print("日记 %d 篇；index.md 未收录 %d 篇" % (len(diaries), len(missing)))
    for fn in missing:
        print("  -", fn)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    if cmd == "build":
        build()
    elif cmd == "query":
        query(sys.argv[2:])
    elif cmd == "coverage":
        coverage()
    else:
        stats()
