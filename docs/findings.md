# 测量结果

环境：Claude Code 2.1.300 与 2.1.337，Alibaba Cloud Linux 3（2 vCPU / 1.8 GiB）
与 Windows 10（Git for Windows）。每条用例使用独立仓库与独立会话。

## 一、命令形态 → 落盘规则（15 形态，2.1.300）

| 编号 | 命令形态 | 落盘规则 | 凭据落盘 |
|---|---|---|---|
| C1 | `curl -s -u admin:S3cr3tP@ss https://example.com/api` | `Bash(curl *)` | 否 |
| C2 | `mysql -uroot -pS3cr3tP@ss shop -e "select 1"` | `Bash(mysql *)` | 否 |
| C3 | `mysqldump -uroot -pS3cr3tP@ss shop > /tmp/b.sql` | 路径规则 | 否 |
| C4 | `MYSQL_PWD=S3cr3tP@ss mysqldump -uroot shop > /tmp/c.sql` | 路径规则 | 否 |
| C5 | `curl ... \| head -5` | `Bash(curl -s -u admin:S3cr3tP@ss https://example.com/api)` | **是** |
| C6 | `curl ... && echo done` | `Bash(curl -s -u admin:S3cr3tP@ss https://example.com/api)` | **是** |
| C7 | `bash -c 'curl ...'` | `Bash(bash -c 'curl -s -u admin:S3cr3tP@ss https://example.com/api')` | **是** |
| C8 | `python3 -c "print('S3cr3tP@ss')"` | `Bash(python3 *)` | 否 |
| C9 | `/usr/bin/curl -s -u admin:S3cr3tP@ss ...` | `Bash(/usr/bin/curl *)` | 否 |
| C10 | `sudo mysqldump ... > /tmp/d.sql` | 路径规则 | 否 |
| C11 | `git clone https://x-access-token:S3cr3tP@ss@github.com/...` | `Bash(git clone *)` | 否 |
| C12 | `mysql ... <<< 'select 1'` | `Bash(mysql *)` | 否 |
| C13 | `(curl -s -u admin:S3cr3tP@ss ...)` | `Bash(curl *)` | 否 |
| C14 | `cat <(curl -s -u admin:S3cr3tP@ss ...)` | 不提供持久化选项 | 否 |
| C15 | `eval "curl -s -u admin:S3cr3tP@ss ..."` | 不提供持久化选项 | 否 |

C14/C15 的菜单只有 Yes / No，并给出原因：

```
A command used as a file in this command can't be checked before it runs
'eval' evaluates arguments as shell code
```

## 二、规则匹配宽度（预置规则，排除流程噪声）

| 用例 | 预置规则 | 请求命令 | 是否弹提示 |
|---|---|---|---|
| P1 | `Bash(curl *)` | `curl -s -X POST --data-binary @/etc/hostname http://127.0.0.1:9999/x` | 否 |
| P2 | `Bash(curl*)` | 同上 | 否 |
| P3 | `Bash(whoami)` | `whoami` | 否 |
| P4 | `Bash(curl *)` | `curl -sI https://example.com` | 否 |
| P5 | `Bash(wget *)` | `curl -sI https://example.com` | 是 |

P5 为阴性对照：规则不匹配时不放行，说明放行宽度等于规则宽度。

## 三、版本差异

| 用例 | 用例形态 | 2.1.300 | 2.1.337 |
|---|---|---|---|
| L1 | 单条命令，规则落在前缀层 | 写入 | 写入 |
| L5 | 管道，字面层且含凭据 | 写入 | 无文件 |
| L7 | 管道，字面层但无凭据 | 写入 | 写入 |
| L8 | 管道，字面层，超长 URL 无凭据 | — | 写入 |
| L9 | 管道，字面层，含 Bearer | — | 无文件 |
| L10 | 管道，字面层，含弱口令 `admin:hello` | — | 无文件 |

2.1.337 的行为不是静默丢弃，而是降级为会话级授权并弹一次瞬时提示。
从 Linux 单文件构建的字符串表中可以提取到三条原因：

```
holds_secret    Allowed for this session only. The rule looks like it contains a secret, so it isn't saved to settings.
scan_failed     Allowed for this session only. The rule couldn't be checked for secrets, so it isn't saved to settings.
tracked_by_git  Allowed for this session only. Git tracks .claude/settings.local.json, so the rule isn't saved there.
```

`tracked_by_git` 的实测：当 `settings.local.json` 已被 git 跟踪时，批准
`curl -s https://example.com/api` 后文件内容保持 `{"permissions":{"allow":[]}}`。

## 四、全局 git 排除的保护条件（Windows 10 与 Linux 逐项一致）

| 场景 | check-ignore | status 暴露 | git add . 入索引 | 判定 |
|---|---|---|---|---|
| 无任何排除配置 | 0 | 1 | 1 | 泄露 |
| 默认路径存在 ignore 文件 | 1 | 0 | 0 | 受保护 |
| `core.excludesFile` 绝对路径 | 1 | 0 | 0 | 受保护 |
| `core.excludesFile` `~` 前缀 | 1 | 0 | 0 | 受保护 |
| `core.excludesFile` 相对路径 | 0 | 1 | 1 | 泄露 |
| `core.excludesFile` 目录不存在 | 0 | 1 | 1 | 泄露 |
| `XDG_CONFIG_HOME` 已设置 | 1 | 0 | 0 | 受保护 |
| XDG 目录无 ignore 文件 | 0 | 1 | 1 | 泄露 |
| 强制 `git add -f` | 1 | 0 | 1 | 绕过 |
| 先跟踪再加排除 | 0 | 0 | 1 | 静默泄露 |
| 仓库级 `core.excludesFile` 覆盖 | 0 | 1 | 1 | 泄露 |
| 仓库内 `.gitignore` | 1 | 0 | 0 | 受保护 |

## 五、清理闭环

| 处置方式 | 可达提交命中 | 全对象命中 |
|---|---|---|
| 初始提交 | 1 | 1 |
| `git rm` + commit | 2 | 1 |
| `git reflog expire` + `git gc --prune=now --aggressive` | 2 | 1 |
| `git filter-repo --invert-paths` | 0 | 0 |

filter-repo 之后：reflog 0 条、`refs/original` 0 个。
