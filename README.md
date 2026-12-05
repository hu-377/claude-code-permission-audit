# ruleaudit

审计 AI 编程助手持久化的权限规则，定位被写进配置文件里的凭据。

针对 Claude Code 的 `.claude/settings.json` 与 `.claude/settings.local.json`，
但判据本身与产品无关：任何把审批结果落成 `Tool(...)` 形式规则的工具都适用。

## 为什么不能直接 grep

Claude Code 在用户选择"不再询问"时，写入的不是命令，而是命令的**归一化形式**：

```
$ curl -s -u admin:S3cr3tP@ss https://example.com/api
  → Bash(curl *)
```

密码不在文件里。只有当归一化失败、规则退化为**完整命令原文**时，凭据才会落盘：

```
$ curl -s -u admin:S3cr3tP@ss https://example.com/api | head -5
  → Bash(curl -s -u admin:S3cr3tP@ss https://example.com/api)
```

所以在配置目录里 grep `password` 会同时产生两类错误：把大量正常的前缀规则误报，
又可能漏掉 `-p` 粘连、userinfo、Bearer 这些不同写法。

## 判据

先判形态，再判内容。

```
规则文本
  ├─ 归一化形态（单 token + 通配，如 curl *）  → 不含凭据，记录放行宽度
  ├─ 路径形态（如 /tmp）                        → 不含命令文本
  └─ 字面形态（保留完整命令）                   → 才做凭据匹配
        ├─ 命中凭据形态 → HIGH
        └─ 未命中       → MEDIUM
```

形态判定与凭据匹配都在 `ruleaudit/parser.py` 与 `ruleaudit/patterns.py`。
凭据匹配依据语法形态而非熵值，弱口令 `admin:hello` 同样命中。

## 安装

无第三方依赖，Python 3.8+ 即可。

```bash
git clone <this-repo>
cd claude-code-permission-audit
python -m ruleaudit scan .
```

也可以直接放进 PATH：

```bash
pip install -e .
ruleaudit scan /path/to/repo
```

## 使用

```bash
# 扫描目录（默认当前目录）
python -m ruleaudit scan .

# JSON 输出，便于接入 CI
python -m ruleaudit scan . --json
```

输出示例：

```
settings files scanned: 1

samples/leaked/.claude/settings.local.json
  HIGH   literal    creds=mysql-inline-password  mysql -uroot -pS3cr3tP@ss shop
  HIGH   literal    creds=curl-basic-auth        curl -s -u admin:S3cr3tP@ss https://example.com/api
  MEDIUM literal    creds=-                      curl -s https://example.com
  INFO   normalized creds=-                      curl *
```

退出码：发现 HIGH 时为 `1`，否则为 `0`，可直接用于 CI 门禁。

### 严重级别

| 级别 | 含义 |
|---|---|
| HIGH | 字面规则且命中凭据形态，凭据已进入工作区文件 |
| MEDIUM | 字面规则但未命中凭据，放行面已扩大到整条命令 |
| INFO | 归一化规则，不含凭据，但放行了整个命令族（如 `curl *`） |
| PATH | 路径授权，不含命令文本 |

INFO 不等于安全。`Bash(curl *)` 放行任意 curl 调用，包括把本地文件 POST 到外部地址。
本工具只报告宽度，是否收紧由使用者判断。

## 解析的坑

`Bash(...)` 的括号内可以再出现括号和引号：

```
Bash(bash -c 'curl -s https://a.com | head -1')
Bash(python3 -c "print(1)")
Bash(cat <(curl -s https://example.com))
```

用 `Bash\((.*)\)` 这种贪婪正则会在第一个右括号处截断，把一条高危规则切成两段无害文本。
本项目按引号状态做括号配对，`tests/test_parser.py` 覆盖了这些情形。

## 局限

- 只解析 `permissions.allow`，不处理 `deny` 与 `ask`
- 凭据形态表是启发式，不认识的写法会漏报
- 不检查 git 历史，只看工作区当前文件。历史残留需要另外扫描，
  见 `experiments/scan_objects.py`
- 形态判定基于对 2.1.300 与 2.1.337 的实测，其他版本未验证

## 配套测量

`docs/findings.md` 记录了 15 种命令形态的落盘矩阵、规则匹配宽度、
版本差异、全局 git 排除的 12 个保护条件，以及清理闭环的实测结果。
`experiments/` 下是产出这些数据的脚本。

## 许可

MIT
