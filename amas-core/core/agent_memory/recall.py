# -*- coding: utf-8 -*-
"""
一次检索，三步都从同一个记忆根目录来。
著作权人：曹修达 v2.0

1. index.md 里的节点（七字段旧块、追加的新块、旧单行都能命中）
2. 倒排表 memory/.amas_index_map.json（没有就跳过，不报错）
3. 根目录里其余 markdown 的子串，不要求文件名落在最近 N 天
"""

import os
import sys

from .config import Config
from .index import IndexNetwork
from .store import MemoryStore


def _inverted(memory_dir, words, limit):
    bin_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "bin"))
    if bin_dir not in sys.path:
        sys.path.insert(0, bin_dir)
    try:
        import amas_index
    except ImportError:
        return []
    saved_mem = os.environ.get("AMAS_MEMORY")
    saved_map = os.environ.get("AMAS_INDEX_MAP")
    os.environ["AMAS_MEMORY"] = memory_dir
    os.environ["AMAS_INDEX_MAP"] = os.path.join(memory_dir, ".amas_index_map.json")
    try:
        return amas_index.query_hits(words, limit=limit)
    except OSError:
        return []
    finally:
        if saved_mem is None:
            os.environ.pop("AMAS_MEMORY", None)
        else:
            os.environ["AMAS_MEMORY"] = saved_mem
        if saved_map is None:
            os.environ.pop("AMAS_INDEX_MAP", None)
        else:
            os.environ["AMAS_INDEX_MAP"] = saved_map


def recall(query, config=None, limit=None):
    """返回 {"nodes", "files", "inverted"}。每一项都已截断。"""
    cfg = config or Config()
    cap = limit or cfg.MAX_SEARCH_RESULTS
    nodes = IndexNetwork(cfg).search(query)[:cap]
    files = MemoryStore(cfg).search_files(query, limit=cap)
    words = [w for w in (query or "").split() if w]
    inverted = _inverted(cfg.memory_path, words, cap) if words else []
    return {"nodes": nodes, "files": files, "inverted": inverted}
