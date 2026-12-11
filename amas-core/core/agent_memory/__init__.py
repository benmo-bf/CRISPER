# -*- coding: utf-8 -*-
"""
Agent 递归记忆管理系统 (ARMS) v2.0
著作权人：曹修达 | Copyright © 2026

一份记忆根目录。index.md 里的节点是人和程序共同的读面。
日记留原文，长期记忆只收决定、里程碑和教训，而且同一条只写一次。
"""

__version__ = "2.0.0"
__author__ = "曹修达"
__license__ = "专有软件"
__description__ = "AI Agent 记忆：一份节点，一条检索"

from .store import MemoryStore
from .consolidator import ConsolidationEngine, KeyEvent
from .index import IndexNetwork, IndexNode, MemoryNode
from .reflex import ReflexEngine, ReflexRule
from .seed import SeedLoader
from .config import Config
from .utils import ensure_dir, read_md, write_md, append_md

__all__ = [
    "MemoryStore", "ConsolidationEngine", "KeyEvent",
    "IndexNetwork", "IndexNode", "MemoryNode",
    "ReflexEngine", "ReflexRule",
    "SeedLoader", "Config",
    "ensure_dir", "read_md", "write_md", "append_md",
]
