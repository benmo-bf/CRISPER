#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ARMS 命令行入口 — agent-memory
著作权人：曹修达 v2.0

用法:
  agent-memory init
  agent-memory diary
  agent-memory consolidate
  agent-memory search <关键词>
  agent-memory index --invert
  agent-memory retain
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent_memory import MemoryStore, ConsolidationEngine, IndexNetwork
from agent_memory import ReflexEngine, SeedLoader, Config
from agent_memory import __version__ as VERSION
from agent_memory.recall import recall
from agent_memory.utils import today_str


def _cfg():
    return Config()


def cmd_init(args):
    cfg = _cfg()
    store = MemoryStore(cfg)
    store.init_storage()
    print("记忆系统初始化完成")
    print("   工作区: %s" % cfg.workspace)
    print("   记忆根目录: %s" % cfg.memory_path)
    print("   长期记忆: %s" % cfg.longterm_path)
    print("   索引: %s" % cfg.index_path)
    print("检索只走这一条：agent-memory search <词>")
    return 0


def cmd_diary(args):
    cfg = _cfg()
    store = MemoryStore(cfg)
    date = args.date or today_str()
    if args.append:
        content = sys.stdin.read() if not sys.stdin.isatty() else input("日记内容: ")
        store.append_diary(date, "\n- %s" % content)
        print("已追加到 %s 日记" % date)
    elif args.edit:
        content = sys.stdin.read()
        store.create_diary(date, content)
        print("已更新 %s 日记" % date)
    else:
        content = store.get_diary(date)
        if content.strip():
            print("\n%s 日记\n%s" % (date, "=" * 40))
            print(content)
        else:
            print("%s 日记为空或不存在" % date)
            print("   使用 --append 追加内容")
    return 0


def cmd_consolidate(args):
    engine = ConsolidationEngine(_cfg())
    days = args.days or 1
    print("开始记忆巩固（扫描最近 %d 天日记）..." % days)
    stats = engine.nightly_consolidate(days)
    print(engine.generate_report(stats))
    return 0


def cmd_seed(args):
    loader = SeedLoader(_cfg())
    if args.load:
        files = loader.load_seed(overwrite=args.overwrite)
        print("种子已写入记忆根目录（%d 个文件）" % len(files))
        for path in files:
            print("   %s" % path)
        if not files:
            print("   没有新文件。已有的 index.md 不会被覆盖。")
    elif args.status:
        status = loader.seed_status()
        print("种子文件:")
        for name, exists in status.items():
            print("   %s %s" % ("有" if exists else "无", name))
    return 0


def cmd_search(args):
    query = " ".join(args.query).strip()
    if not query:
        print("请提供搜索关键词")
        return 1
    found = recall(query, _cfg())
    nodes = found["nodes"]
    files = found["files"]
    inverted = found["inverted"]
    if not nodes and not files and not inverted:
        print("未找到与「%s」相关的记忆" % query)
        return 0
    print("检索「%s」\n" % query)
    if nodes:
        print("节点 %d" % len(nodes))
        for node in nodes:
            print("  %s" % node.label())
            if node.situation:
                print("    情境 %s" % node.situation[:80])
            elif node.context:
                print("    %s" % node.context[:80])
            if node.filepath:
                print("    文件 %s" % node.filepath)
            print()
    if inverted:
        print("倒排")
        for score, fn in inverted:
            print("  %6.2f  %s" % (score, fn))
        print()
    if files:
        print("文件")
        for name, snippet in files:
            print("  [%s] %s" % (name, snippet.strip()))
        print()
    return 0


def cmd_tags(args):
    tags = IndexNetwork(_cfg()).list_tags()
    if not tags:
        print("暂无标签")
        return 0
    print("共 %d 个关键词" % len(tags))
    for tag, count in tags[:30]:
        print("  #%-20s %s (%d)" % (tag, "#" * min(count, 20), count))
    return 0


def cmd_index(args):
    cfg = _cfg()
    if args.rebuild:
        print("重建索引中... 富索引不会被覆盖。")
        IndexNetwork(cfg).rebuild_from_memory()
    if args.invert:
        bin_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "bin"))
        if bin_dir not in sys.path:
            sys.path.insert(0, bin_dir)
        os.environ["AMAS_MEMORY"] = cfg.memory_path
        os.environ["AMAS_INDEX_MAP"] = os.path.join(cfg.memory_path, ".amas_index_map.json")
        import amas_index
        amas_index.build()
    if not args.rebuild and not args.invert:
        print("用 --invert 建倒排缓存，或 --rebuild 从空索引生成节点。")
        print("已有七字段节点时，--rebuild 不会改 index.md。")
    return 0


def cmd_retain(args):
    cfg = _cfg()
    store = MemoryStore(cfg)
    expired = store.expired_diaries()
    if not expired:
        print("没有早于 %d 天的日记。" % cfg.DIARY_RETENTION_DAYS)
        return 0
    print("早于 %d 天的日记 %d 篇：" % (cfg.DIARY_RETENTION_DAYS, len(expired)))
    for path in expired:
        print("  %s" % os.path.basename(path))
    if not args.delete:
        print("只列出。要删除请再加 --delete。")
        return 0
    for path in expired:
        os.remove(path)
    print("已删除 %d 篇。" % len(expired))
    return 0


def cmd_reflex(args):
    if "list" in (args.command or "list"):
        engine = ReflexEngine(_cfg())
        engine.load_rules()
        print(engine.export_as_markdown())
    return 0


def cmd_version(args):
    print("Agent 递归记忆管理系统 (ARMS)")
    print("版本: %s" % VERSION)
    print("作者: 曹修达")
    print("许可证: 专有软件")
    return 0


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Agent 记忆 — ARMS v" + VERSION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""示例:
  agent-memory init
  agent-memory diary --append
  agent-memory consolidate --days 3
  agent-memory search 污染
  agent-memory index --invert
  agent-memory retain""",
    )
    parser.add_argument("--version", action="store_true", help="显示版本信息")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("init", help="初始化记忆目录")

    p_diary = sub.add_parser("diary", help="日记操作")
    p_diary.add_argument("--date", default="", help="日期 (YYYY-MM-DD)，默认今天")
    p_diary.add_argument("--append", action="store_true", help="追加内容")
    p_diary.add_argument("--edit", action="store_true", help="覆盖当天日记")

    p_con = sub.add_parser("consolidate", help="把决定、里程碑、教训收进长期记忆")
    p_con.add_argument("--days", type=int, default=1, help="扫描最近 N 天日记")

    p_seed = sub.add_parser("seed", help="把空模板放进记忆根目录")
    p_seed.add_argument("--load", action="store_true", help="写入尚不存在的模板")
    p_seed.add_argument("--status", action="store_true", help="查看哪些模板已经在")
    p_seed.add_argument("--overwrite", action="store_true", help="覆盖已有专题。index.md 有内容时仍跳过")

    p_search = sub.add_parser("search", help="检索节点、倒排和文件")
    p_search.add_argument("query", nargs="+", help="搜索关键词")

    sub.add_parser("tags", help="列出节点里的关键词")

    p_idx = sub.add_parser("index", help="索引")
    p_idx.add_argument("--rebuild", action="store_true", help="从空索引生成节点。富索引不覆盖")
    p_idx.add_argument("--invert", action="store_true", help="重建只读倒排缓存")

    p_keep = sub.add_parser("retain", help="列出超过保留天数的日记")
    p_keep.add_argument("--delete", action="store_true", help="真正删除列出的日记")

    p_ref = sub.add_parser("reflex", help="本地快系统规则")
    p_ref.add_argument("command", nargs="?", default="list", choices=["list"])

    args = parser.parse_args()
    if args.version or args.command == "version":
        return cmd_version(args)
    cmds = {
        "init": cmd_init,
        "diary": cmd_diary,
        "consolidate": cmd_consolidate,
        "seed": cmd_seed,
        "search": cmd_search,
        "tags": cmd_tags,
        "index": cmd_index,
        "retain": cmd_retain,
        "reflex": cmd_reflex,
    }
    if args.command in cmds:
        return cmds[args.command](args)
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main() or 0)
