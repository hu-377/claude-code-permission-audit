"""权限规则文本解析。

Claude Code 把审批结果持久化为形如 ``Bash(curl *)`` 的规则字符串。
括号内可能出现嵌套括号与引号，例如 ``Bash(bash -c 'curl ... | head -1')``。
用 ``Bash\\((.*)\\)`` 这类贪婪正则会在一行内的第一个右括号处截断，
把一条高危规则切成两段无害文本。本模块按引号状态做括号配对。
"""

import re

_TOOLS = ("Bash", "Read", "Edit", "Write", "WebFetch", "WebSearch")
_PATH_PREFIX = re.compile(r"^(?:/|\./|~/|[A-Za-z]:[\\/])")
_SHELL_META = set("|&;<>()`$")


def split_rules(text):
    """从 ``Tool(a) Tool(b)`` 形式的文本中切出每条规则的括号内内容。

    返回 ``[(tool, body), ...]``。引号内的括号不参与配对。
    """
    out = []
    i, n = 0, len(text)
    while i < n:
        m = re.match(r"\s*([A-Za-z]+)\(", text[i:])
        if not m:
            i += 1
            continue
        tool = m.group(1)
        j = i + m.end()
        depth, quote, buf = 1, None, ""
        while j < n:
            ch = text[j]
            if quote:
                buf += ch
                if ch == quote:
                    quote = None
            elif ch in "\"'":
                quote = ch
                buf += ch
            elif ch == "(":
                depth += 1
                buf += ch
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
                buf += ch
            else:
                buf += ch
            j += 1
        out.append((tool, buf))
        i = j
    return out


def classify(body):
    """判定规则形态。

    normalized  归一化形态，形如 ``curl *`` 或 ``/usr/bin/curl *``
    path        路径授权，形如 ``/tmp`` 或 ``./build``
    literal     字面形态，保留完整命令原文
    """
    b = body.strip()
    if not b:
        return "literal"

    parts = b.split()
    if parts and parts[-1] == "*" and len(parts) <= 2:
        head = parts[0]
        if not (set(head) & _SHELL_META):
            return "normalized"

    if len(parts) == 1 and b.endswith("*") and len(b) > 1:
        head = b[:-1]
        if head and not (set(head) & _SHELL_META):
            return "normalized"

    if _PATH_PREFIX.match(b) and " " not in b:
        return "path"

    return "literal"


def parse_rule(rule):
    """解析单条规则字符串，返回 ``(tool, body, kind)``；无法解析时返回 None。"""
    pairs = split_rules(rule)
    if len(pairs) != 1:
        return None
    tool, body = pairs[0]
    return tool, body, classify(body)
