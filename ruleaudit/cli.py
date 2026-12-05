"""命令行入口：python -m ruleaudit scan <path>"""

import argparse
import json
import sys

from . import scanner


def cmd_scan(args):
    findings, nfiles = scanner.scan(args.path)

    if args.json:
        out = [
            {
                "file": f.file,
                "rule": f.rule,
                "kind": f.kind,
                "severity": f.severity,
                "creds": f.creds,
            }
            for f in findings
        ]
        print(json.dumps({"files": nfiles, "findings": out}, ensure_ascii=False, indent=2))
    else:
        print(f"settings files scanned: {nfiles}")
        if not findings:
            print("no permission rules found")
        by_file = {}
        for f in findings:
            by_file.setdefault(f.file, []).append(f)
        for path, items in by_file.items():
            print(f"\n{path}")
            for f in items:
                creds = ", ".join(f.creds) if f.creds else "-"
                print(f"  {f.severity:<6} {f.kind:<10} creds={creds:<22} {f.body[:64]}")

    high = sum(1 for f in findings if f.severity == "HIGH")
    if high:
        sys.stdout.flush()
        print(f"\n{high} rule(s) carry a credential in literal form", file=sys.stderr)
    return 1 if high else 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="ruleaudit",
        description="Audit persisted permission rules for leaked credentials.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="scan a directory for .claude/settings*.json")
    s.add_argument("path", nargs="?", default=".", help="directory to scan (default: .)")
    s.add_argument("--json", action="store_true", help="emit JSON")
    s.set_defaults(func=cmd_scan)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
