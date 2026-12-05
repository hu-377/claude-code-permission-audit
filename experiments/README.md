# 实验脚本

这些脚本用于测量 Claude Code 的权限持久化行为。它们不是审计工具的一部分，
而是产出 `docs/findings.md` 中数据的原始实验代码。

## 依赖

- Linux：`tmux`（2.6+）、`git`、`python3`
- Windows：Python 3.8+，仅 `win_console.py` 需要

## git-excludes-matrix.sh

测量全局 git 排除对 `.claude/settings.local.json` 的保护条件。

每个场景使用独立的 `HOME` 与 `GIT_CONFIG_GLOBAL`，互不污染。
12 个场景覆盖：无配置、默认路径、`core.excludesFile` 的绝对/`~`/相对路径、
目录不存在、XDG 变量、`git add -f`、先跟踪后加排除、仓库级覆盖、仓库内 `.gitignore`。

```bash
bash git-excludes-matrix.sh /tmp/excl-out
```

输出为 TSV：`case  ignored  exposed  add_dot_idx  force_idx  mode`。

## permission-shape-matrix.sh

测量不同命令形态会落成什么规则。需要目标机器上已安装并配置好 Claude Code。

脚本用 tmux 提供伪终端驱动交互式 TUI，逐用例：新开会话 → 切到 manual 模式 →
提交命令 → 选择"不再询问" → 读取 `settings.local.json`。

```bash
bash permission-shape-matrix.sh
```

注意：默认权限模式可能是 `auto`，该模式会直接放行而不产生规则。脚本会校验
状态栏并切到 `manual`，若你的版本状态栏文案不同，需要调整匹配字符串。

## win_console.py

Windows 侧的 TUI 驱动组件。tmux 在 Windows 上没有对应物，改为直接操作控制台：

- `AttachConsole` + `WriteConsoleInput` 注入按键
- `ReadConsoleOutputCharacter` 读回屏幕缓冲区，用于判断界面状态
- `PrintWindow` 抓取窗口图像

一个实测坑：读缓冲区时弯引号占两格但只回填一个字符，`don't ask again` 会读成
`don’task again`，按原文字符串匹配会漏判。判断时用 `ask again` 这类不含标点的片段。

## scan_objects.py

统计 git 对象里是否残留某个字符串，用于验证清理是否彻底。

```bash
python3 scan_objects.py /path/to/repo "S3cr3tP@ss"
```

与 `git rev-list --all` 遍历的区别：本脚本用 `git cat-file --batch-all-objects`，
能覆盖已打包、未打包和游离对象。
