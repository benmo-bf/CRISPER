# amas-core

AMaS（Agent Memory Architecture）记忆层，v2。

著作权人：曹修达。v1 源码来自 2026-06-06 的 `AMaS_mod_v1.0.zip`。
2026-10-25 加过三处保护。2026-12-11 把读和写收成一条。

## 一条读面

记忆只有一个根目录。

- 命令行不传 workspace 时，根目录是环境变量 `AMAS_MEMORY`（旧名 `AMAS_MEMORY_DIR` 仍可用）。
- 没设置环境变量时，用当前目录下的 `memory/`。
- 日记、`MEMORY.md`、`index.md` 都在这个目录里。v1 把长期记忆放在工作区根上；那个文件只在新的 `MEMORY.md` 还空着时读一次，之后只写新位置。

`index.md` 里的节点就是检索对象。下面三种写法都能读：

- 旧的七字段块：`**节点：…**` 加 `·关键词→` / `·情境→` / `·引申→`
- v2 追加的块：`### 节点 <id> · <日期>`
- v1 的四字段单行

新节点追加到同一份 `index.md` 末尾。不再写 `index.md.rebuilt`。
文件里已经有七字段节点时，`rebuild` 直接返回，`force` 也不覆盖。

检索只有一条命令：

```bash
PYTHONPATH=core python3 -m agent_memory search 污染
```

它依次查节点、倒排缓存、记忆根目录里的其余 markdown。
倒排缓存不存在就跳过。日记不要求文件名落在最近几十天里。

倒排缓存用下面的命令重建。它只写 `.amas_index_map.json`，不改任何 markdown。

```bash
python3 bin/amas_index.py build
python3 bin/amas_index.py query 污染
```

`agent-memory index --invert` 是同一件事。

## 巩固

```bash
PYTHONPATH=core python3 -m agent_memory consolidate --days 3
```

只把决定、里程碑、教训写进 `MEMORY.md`。普通段落留在日记里。
每一行带 `<!--amas:ID-->`。再跑一次，同一条不会写第二遍。
纯数字标签（`#62` 这种）不会进索引。

日记默认不删。`agent-memory retain` 只列出早于 90 天的日记，加上 `--delete` 才删除。

群聊里不要加载长期记忆。进程环境 `AMAS_SESSION=group` 时，`read_longterm()` 返回空。

## 目录

```
core/agent_memory/
├── index.py         读三种节点，新节点只追加
├── recall.py        search 的唯一入口
├── store.py         日记和 MEMORY.md
├── consolidator.py  可重复的巩固
├── reflex.py        本地规则。匹配不写盘。默认规则不含机器上的私事
├── seed.py          空模板写进记忆根目录，不覆盖已有 index.md，不碰 IDENTITY.md
├── config.py        记忆根目录
└── main.py          命令行
bin/amas_index.py    只读倒排缓存
tests/               富节点可读、巩固不重复、旧日记能被搜到
```

## 测试

```bash
cd amas-core
PYTHONPATH=core python3 tests/test_index_guard.py
PYTHONPATH=core python3 tests/test_v2.py
PYTHONPATH=core python3 tests/test_basic.py
```

## 快系统

`reflex.json` 放在工作区的 `.agent-memory/`，不要提交。
源码里的默认规则只有「记住这个」「不对」「紧急」三条。
机器上的路径、口令和暗号写在本地文件里，不写进这个仓库。

## 许可

源码著作权归曹修达。仓库是公开的，方便自己换机器时能拿到。
不要把日记、密钥、口令提交进来。
