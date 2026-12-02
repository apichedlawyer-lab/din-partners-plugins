#!/usr/bin/env python3
"""codex_guard.py — PreToolUse hook ของ plugin din-legal: กันการเรียก Codex CLI ตรง ๆ จากคำสั่ง Bash

เหตุผล: ด่านนโยบายทีมและด่านตัวบทอยู่ใน scripts/ask · ถ้าเรียก codex ตรง ข้อมูลออกไปโดยไม่ผ่านด่าน
บล็อกเมื่อ codex (หรือ codex.exe) อยู่ในตำแหน่งคำสั่งของคำสั่ง Bash · อนุญาต codex login / logout / --version / -V / --help
ข้อจำกัด: ตรวจข้อความคำสั่งเท่านั้น คำสั่งที่สร้างชื่อโปรแกรมขณะรัน (ตัวแปร eval สคริปต์อื่น) ตรวจไม่ได้ · ด่านหลักคือ scripts/ask
อ่าน JSON ของ hook ไม่ได้ = ปล่อยผ่านพร้อมคำเตือน (ด่านนี้เป็นด่านเสริม ไม่บล็อกคำสั่ง Bash ทั้งหมดเมื่อ hook มีปัญหา)
"""
import json
import re
import sys

# ตำแหน่งคำสั่ง: ต้นบรรทัด หรือหลัง ; & | ( ` หรือหลัง exec/xargs/env/command/nohup/time/sudo · มีตัวแปร environment นำหน้าได้ · มีพาธนำหน้าได้
CMD_POS = r"(?:^|[;&|(`\n]|\b(?:exec|xargs|env|command|nohup|time|sudo)\s)"
ASSIGN = r"(?:\s*[A-Za-z_][A-Za-z0-9_]*=(?:'[^']*'|\"[^\"]*\"|\S*))*"
CODEX = re.compile(CMD_POS + ASSIGN + r"\s*[\"']?(?:(?:[^\s;&|()`\"']*[/\\])?codex(?:\.exe)?|\$\{?CODEX_BIN\}?)[\"']?(?=\s|$|[;&|)`])(?P<rest>[^;&|\n]*)")
ALLOWED = re.compile(r"^\s*(?:login|logout|--version|-V|--help|-h)(?:\s|$)")


def main():
    try:
        data = json.load(sys.stdin)
        cmd = (data.get("tool_input") or {}).get("command") or ""
    except Exception as exc:  # noqa: BLE001
        print(f"codex_guard: อ่านข้อมูล hook ไม่ได้ ({exc}) · ปล่อยผ่าน", file=sys.stderr)
        return 0
    for m in CODEX.finditer(cmd):
        if ALLOWED.match(m.group("rest")):
            continue
        reason = ("plugin din-legal: ห้ามเรียก Codex CLI ตรง เพราะข้ามด่านนโยบายทีมและด่านตัวบท "
                  "ใช้ \"${CLAUDE_PLUGIN_ROOT}/scripts/ask\" gpt แทน (ดูสกิล team-rules ข้อ 2) · "
                  "คำสั่งที่อนุญาต: codex login · codex logout · codex --version")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}, ensure_ascii=False))
        return 0
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        for _s in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(_s, "reconfigure"):
                _s.reconfigure(encoding="utf-8")
    sys.exit(main())
