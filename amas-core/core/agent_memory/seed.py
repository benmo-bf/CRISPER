# -*- coding: utf-8 -*-
"""
ARMS 种子加载器 — SeedLoader
著作权人：曹修达 v2.0

种子只写进记忆根目录。不碰工作区根上的 IDENTITY.md，
已有内容的 index.md 也不覆盖。
"""

import os

from .config import Config
from .utils import ensure_dir, write_md, read_md, today_str


class SeedLoader:
    """把空的专题模板放进记忆根目录。"""

    def __init__(self, config=None):
        self.config = config or Config()

    SEED_PROJECTS = """# 项目注册表

*由 ARMS 种子加载器初始化于 {date}*

---

## 进行中项目

| 项目 | 状态 | 说明 |
|------|------|------|
| | | |

## 已完成项目

| 项目 | 完成时间 | 说明 |
|------|----------|------|
| | | |
"""

    SEED_INFRA = """# 基础设施映射

*由 ARMS 种子加载器初始化于 {date}*

---

## 计算资源

| 设备 | 用途 | 连接方式 | 状态 |
|------|------|----------|------|

## 关键凭证

> 不要在版本控制里写明文密码。凭证放在仓库外。
"""

    SEED_LEARNINGS = """# 学习目录

*由 ARMS 种子加载器初始化于 {date}*

---

## 教训集

| # | 日期 | 教训 | 来源 |
|---|------|------|------|
| 1 | {date} | 每步操作之前：先想最坏结果 | 初始加载 |
"""

    SEED_TODOS = """# 待办管理

*由 ARMS 种子加载器初始化于 {date}*

---

## 高优先级

- [ ] 写第一条日记

## 已完成

（空）
"""

    SEED_INDEX = """# 记忆索引

> 节点是唯一读面。新节点只追加，不整篇重写。
> 由 ARMS 种子加载器初始化于 {date}

---
"""

    SEED_PRINCIPLES = """# 核心原则与承诺

*由 ARMS 种子加载器初始化于 {date}*

---

## 红线

- 不泄露私密信息
- 破坏性操作先问

## 承诺

- 每次交流都留下能接上的记录
"""

    def _templ(self, text):
        return text.format(date=today_str())

    def _templates(self):
        return {
            "projects.md": self._templ(self.SEED_PROJECTS),
            "infra.md": self._templ(self.SEED_INFRA),
            "learnings.md": self._templ(self.SEED_LEARNINGS),
            "todos.md": self._templ(self.SEED_TODOS),
            "principles.md": self._templ(self.SEED_PRINCIPLES),
            "index.md": self._templ(self.SEED_INDEX),
        }

    def load_seed(self, target_dir=None, overwrite=False):
        memory_dir = target_dir or self.config.memory_path
        ensure_dir(memory_dir)
        loaded = []
        for name, content in self._templates().items():
            path = os.path.join(memory_dir, name)
            if os.path.exists(path):
                if name == "index.md" and read_md(path).strip():
                    continue
                if not overwrite:
                    continue
            write_md(path, content)
            loaded.append(path)
        return loaded

    def seed_status(self, target_dir=None):
        memory_dir = target_dir or self.config.memory_path
        status = {}
        for name in self._templates():
            status[name] = os.path.exists(os.path.join(memory_dir, name))
        return status
