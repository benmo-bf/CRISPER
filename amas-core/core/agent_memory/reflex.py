# -*- coding: utf-8 -*-
"""
ARMS 反射引擎模块 — ReflexEngine
著作权人：曹修达 v2.0

快系统是可选的本地规则，不是记忆本体。
匹配只读：不会在查询时改写 reflex.json。
仓库自带的默认规则是通用的。机器上的具体规矩写在本地 reflex.json，不要写进源码。
"""

import os
import json
import re
from dataclasses import dataclass
from typing import List, Optional

from .config import Config
from .utils import ensure_dir, read_md, write_md, today_str


@dataclass
class ReflexRule:
    """一条反射规则。trigger 支持正则，写坏了就按子串匹配。"""
    trigger: str = ""
    action: str = ""
    priority: int = 5
    enabled: bool = True
    count: int = 0
    category: str = "direct"

    def matches(self, text):
        try:
            return bool(re.search(self.trigger, text, re.IGNORECASE))
        except re.error:
            return self.trigger.lower() in text.lower()

    def to_dict(self):
        return {
            "trigger": self.trigger,
            "action": self.action,
            "priority": self.priority,
            "enabled": self.enabled,
            "count": self.count,
            "category": self.category,
        }

    @classmethod
    def from_dict(cls, d):
        return cls(
            trigger=d.get("trigger", ""),
            action=d.get("action", ""),
            priority=d.get("priority", 5),
            enabled=d.get("enabled", True),
            count=d.get("count", 0),
            category=d.get("category", "direct"),
        )


class ReflexEngine:
    """本地规则表。没有 reflex.json 时只用内存里的通用规则，不落盘。"""

    def __init__(self, config=None):
        self.config = config or Config()
        self._rules = []  # type: List[ReflexRule]
        self._loaded = False

    def load_rules(self):
        path = self.config.reflex_path
        if not os.path.exists(path):
            self._rules = self._default_rules()
            self._loaded = True
            return
        try:
            data = json.loads(read_md(path) or "[]")
            self._rules = [ReflexRule.from_dict(r) for r in data]
        except (json.JSONDecodeError, TypeError, ValueError):
            self._rules = self._default_rules()
        self._loaded = True

    def save_rules(self):
        ensure_dir(self.config.system_path)
        data = [r.to_dict() for r in self._rules]
        write_md(self.config.reflex_path, json.dumps(data, ensure_ascii=False, indent=2))

    def _default_rules(self):
        return [
            ReflexRule("记住这个|记一下", "追加到当日日记", 6, category="direct"),
            ReflexRule("不对", "先承认，再改", 7, category="direct"),
            ReflexRule("紧急|EMERGENCY|URGENT", "先停手，只做止损", 9, category="ask"),
        ]

    def add_rule(self, rule):
        if not self._loaded:
            self.load_rules()
        self._rules.append(rule)
        self.save_rules()

    def remove_rule(self, trigger):
        if not self._loaded:
            self.load_rules()
        self._rules = [r for r in self._rules if r.trigger != trigger]
        self.save_rules()

    def match(self, text):
        """返回最高优先级的规则。不增加计数，不写文件。"""
        matched = self.match_all(text)
        return matched[0] if matched else None

    def match_all(self, text):
        if not self._loaded:
            self.load_rules()
        matched = []
        for rule in self._rules:
            if rule.enabled and rule.matches(text):
                matched.append(rule)
        matched.sort(key=lambda r: -r.priority)
        return matched

    def note_hit(self, rule):
        """调用方确认这条规则被采纳之后，再记一次数。"""
        rule.count += 1
        self.save_rules()

    def export_as_markdown(self):
        if not self._loaded:
            self.load_rules()
        lines = [
            "# 快系统触发条件表",
            "",
            "| 触发条件 | 动作 | 优先级 | 触发次数 |",
            "|---------|------|--------|---------|",
        ]
        for r in sorted(self._rules, key=lambda x: -x.priority):
            status = "✅" if r.enabled else "⛔"
            lines.append("| %s %s | %s | %s | %s |" % (status, r.trigger, r.action, r.priority, r.count))
        lines.append("")
        lines.append("*共 %d 条规则 | 生成于 %s*" % (len(self._rules), today_str()))
        return "\n".join(lines)
