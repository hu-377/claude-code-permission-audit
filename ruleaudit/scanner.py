"""扫描仓库中已提交的权限设置文件。"""

import json
import os
from dataclasses import dataclass, field

from . import parser, patterns

SETTINGS_NAMES = ("settings.json", "settings.local.json")


@dataclass
class Finding:
    file: str
    rule: str
    tool: str
    body: str
    kind: str
    creds: list = field(default_factory=list)

    @property
    def severity(self):
        if self.kind == "literal" and self.creds:
            return "HIGH"
        if self.kind == "literal":
            return "MEDIUM"
        if self.kind == "normalized":
            return "INFO"
        return "PATH"


def find_settings_files(root):
    """遍历目录，返回项目内 .claude/settings*.json 的路径列表。"""
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        if os.path.basename(dirpath) != ".claude":
            continue
        for name in filenames:
            if name in SETTINGS_NAMES:
                hits.append(os.path.join(dirpath, name))
    return sorted(hits)


def scan_file(path):
    """解析单个设置文件，返回 Finding 列表。"""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []

    rules = (data.get("permissions") or {}).get("allow") or []
    findings = []
    for rule in rules:
        if not isinstance(rule, str):
            continue
        parsed = parser.parse_rule(rule)
        if parsed is None:
            continue
        tool, body, kind = parsed
        findings.append(
            Finding(
                file=path,
                rule=rule,
                tool=tool,
                body=body,
                kind=kind,
                creds=patterns.match(body) if kind == "literal" else [],
            )
        )
    return findings


def scan(root):
    """扫描目录，返回 (findings, 文件数)。"""
    files = find_settings_files(root)
    findings = []
    for f in files:
        findings.extend(scan_file(f))
    return findings, len(files)
