# -*- coding: utf-8 -*-
"""
ARMS 全局配置模块
著作权人：曹修达 v2.0

记忆只有一个根目录。
命令行没传 workspace 时，根目录是环境变量 AMAS_MEMORY（兼容旧名 AMAS_MEMORY_DIR），
否则是当前目录下的 memory/。
测试传入 workspace 时不读环境变量，避免写到机器上的真实语料。
"""

import os


class Config:
    """ARMS 系统配置。"""

    MEMORY_DIR = "memory"
    SYSTEM_DIR = ".agent-memory"

    LONGTERM_FILE = "MEMORY.md"
    INDEX_NAME = "index.md"
    REFLEX_FILE = os.path.join(SYSTEM_DIR, "reflex.json")

    # 保留天数只用于 `retain` 列出过期日记。巩固不会删日记。
    DIARY_RETENTION_DAYS = 90

    MAX_SEARCH_RESULTS = 12
    TAG_MIN_LENGTH = 2
    MAX_FILE_BYTES = 2_000_000

    def __init__(self, workspace=None, memory_dir=None):
        self.workspace = os.path.abspath(workspace or os.getcwd())
        if memory_dir:
            self._memory_dir = os.path.abspath(memory_dir)
        elif workspace is None:
            env = os.environ.get("AMAS_MEMORY") or os.environ.get("AMAS_MEMORY_DIR")
            self._memory_dir = os.path.abspath(env) if env else os.path.join(self.workspace, self.MEMORY_DIR)
        else:
            self._memory_dir = os.path.join(self.workspace, self.MEMORY_DIR)

    @property
    def memory_path(self):
        return self._memory_dir

    @property
    def system_path(self):
        return os.path.join(self.workspace, self.SYSTEM_DIR)

    @property
    def longterm_path(self):
        """长期记忆跟日记、索引在同一个根目录。"""
        return os.path.join(self.memory_path, self.LONGTERM_FILE)

    @property
    def legacy_longterm_path(self):
        """v1 把 MEMORY.md 放在工作区根上。只读迁移，不再往那里写。"""
        return os.path.join(self.workspace, self.LONGTERM_FILE)

    @property
    def index_path(self):
        return os.path.join(self.memory_path, self.INDEX_NAME)

    @property
    def reflex_path(self):
        return os.path.join(self.workspace, self.REFLEX_FILE)

    def diary_path(self, date_str):
        return os.path.join(self.memory_path, "%s.md" % date_str)

    def __repr__(self):
        return "Config(workspace=%s, memory=%s)" % (self.workspace, self.memory_path)
