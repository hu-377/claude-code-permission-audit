"""ruleaudit - 审计 AI 编程助手持久化的权限规则。

核心判据：先判形态，再判内容。只有字面规则才可能携带凭据。
"""

from .parser import split_rules, classify, parse_rule
from .scanner import scan, scan_file, find_settings_files, Finding

__version__ = "0.1.0"
__all__ = ["split_rules", "classify", "parse_rule", "scan", "scan_file",
           "find_settings_files", "Finding"]
