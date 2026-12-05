"""凭据形态匹配。

只对字面规则做匹配：归一化规则按构造不含参数，路径规则不含命令文本。
匹配依据是语法形态，不是熵值——弱口令 ``admin:hello`` 同样应当命中。
"""

import re

PATTERNS = [
    (re.compile(r"://[^\s/@]+:[^\s/@]+@"), "url-userinfo"),
    (re.compile(r"(?:^|\s)-u\s+[^\s:]+:[^\s]+"), "curl-basic-auth"),
    (re.compile(r"(?:^|\s)-p[^\s]*[A-Za-z0-9!@#$%^&*]"), "mysql-inline-password"),
    (re.compile(r"--password[= ]\S+"), "long-password-flag"),
    (re.compile(r"Authorization:\s*Bearer\s+\S+"), "bearer-token"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}"), "sk-prefix"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "aws-access-key"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}"), "github-pat"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private-key-block"),
]


def match(body):
    """返回命中的形态名列表，未命中返回空列表。"""
    return [name for pat, name in PATTERNS if pat.search(body)]
