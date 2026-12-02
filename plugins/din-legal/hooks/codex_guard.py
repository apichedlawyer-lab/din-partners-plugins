#!/usr/bin/env python3
"""codex_guard.py — PreToolUse hook ของ plugin din-legal: กันการเรียก Codex CLI ตรง ๆ จากคำสั่ง Bash

เหตุผล: ด่านนโยบายทีมและด่านตัวบทอยู่ใน scripts/ask · ถ้าเรียก codex ตรง ข้อมูลออกไปโดยไม่ผ่านด่าน
วิธีตรวจ: แยกคำสั่งตามไวยากรณ์ shell (shlex) · ตัด heredoc · ตรวจคำสั่งซ้อนใน $(...) และ `...` แยกอีกชั้น
  ชื่อโปรแกรมในตำแหน่งคำสั่งเป็น codex / codex.exe / $CODEX_BIN (หลังตัดเครื่องหมายคำพูด) = บล็อก
  เว้น codex login · logout · --version · -V · --help · -h (ตรวจคำสั่งซ้อนในอาร์กิวเมนต์ด้วย)
  คำสั่งที่ขึ้นต้นด้วย wrapper (command exec env nohup time sudo xargs nice stdbuf timeout builtin) ตรวจทุกคำจนจบคำสั่งย่อย
อ่านข้อมูล hook ไม่ได้ หรือแยกคำสั่งที่มีคำว่า codex ไม่ได้ = บล็อก (fail-closed) · คำสั่งที่ไม่มีคำว่า codex เลย = อนุญาตทันที
ข้อจำกัด: ชื่อโปรแกรมที่สร้างขณะรัน (eval ตัวแปรอื่น สคริปต์อื่น alias) ตรวจไม่ได้ · ด่านหลักคือ scripts/ask
"""
import json
import os
import re
import shlex
import sys

SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "|&", ";;", "\n", "!", "{", "}"}
WRAPPERS = {"command", "exec", "env", "nohup", "time", "sudo", "xargs", "nice", "stdbuf", "timeout", "builtin"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until"}
ALLOWED_SUB = {"login", "logout", "--version", "-V", "--help", "-h"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
REASON = ("plugin din-legal: ห้ามเรียก Codex CLI ตรง เพราะข้ามด่านนโยบายทีมและด่านตัวบท "
          "ใช้ \"${CLAUDE_PLUGIN_ROOT}/scripts/ask\" gpt แทน (สกิล team-rules ข้อ 2) · "
          "คำสั่งที่อนุญาต: codex login · codex logout · codex --version")


def strip_heredocs(cmd):
    """ตัดเนื้อหา heredoc ออก (เนื้อหาเป็นข้อมูล ไม่ใช่คำสั่ง) · เหลือบรรทัดคำสั่ง"""
    lines = cmd.split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        delims = [m.group(2) for m in HEREDOC.finditer(line)]
        i += 1
        for d in delims:
            while i < len(lines) and lines[i].strip() != d:
                i += 1
            i += 1  # ข้ามบรรทัดปิด
    return "\n".join(out)


def substitutions(cmd):
    """คืนข้อความใน $(...) และ `...` ทุกชั้น (นับวงเล็บ) · ไม่สนใจว่าอยู่ในเครื่องหมายคำพูดคู่หรือไม่ เพราะ bash รันทั้งสองแบบ"""
    found = []
    i = 0
    while i < len(cmd):
        if cmd.startswith("$(", i) and not cmd.startswith("$((", i):
            depth, j = 1, i + 2
            while j < len(cmd) and depth:
                if cmd[j] == "(":
                    depth += 1
                elif cmd[j] == ")":
                    depth -= 1
                j += 1
            found.append(cmd[i + 2:j - 1])
            i = j
        elif cmd[i] == "`":
            j = cmd.find("`", i + 1)
            if j == -1:
                found.append(cmd[i + 1:])
                break
            found.append(cmd[i + 1:j])
            i = j + 1
        else:
            i += 1
    return found


def is_codex(word):
    w = word.strip("\"'")
    if w in ("$CODEX_BIN", "${CODEX_BIN}"):
        return True
    base = re.split(r"[/\\]", w)[-1]
    return base in ("codex", "codex.exe")


def blocked(cmd, depth=0):
    """True = มีการเรียก codex ที่ไม่ได้รับอนุญาต · ValueError = แยกคำสั่งไม่ได้"""
    if depth > 8:
        raise ValueError("คำสั่งซ้อนลึกเกินไป")
    body = strip_heredocs(cmd)
    for sub in substitutions(body):
        if blocked(sub, depth + 1):
            return True
    lex = shlex.shlex(body, posix=True, punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    lex.commenters = "#"
    tokens = list(lex)
    at_cmd = True
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t in SEPARATORS or set(t) <= set(";&|()"):
            at_cmd = True
            i += 1
            continue
        if at_cmd:
            if ASSIGN.match(t) or t in KEYWORDS:
                i += 1
                continue
            if t in WRAPPERS:
                # wrapper มี option ที่รับค่าได้หลายแบบ (sudo -u ชื่อ · xargs -I {}) จึงตรวจทุกคำจนจบคำสั่งย่อย
                # พบ codex ที่ไม่ได้รับอนุญาตคำใดคำหนึ่ง = บล็อก (ยอมบล็อกเกินในกรณีอย่าง xargs grep codex)
                j = i + 1
                while j < len(tokens) and not (tokens[j] in SEPARATORS or set(tokens[j]) <= set(";&|()")):
                    if is_codex(tokens[j]):
                        nxt = tokens[j + 1] if j + 1 < len(tokens) else ""
                        if nxt not in ALLOWED_SUB:
                            return True
                    j += 1
                i = j
                continue
            if is_codex(t):
                nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
                if nxt not in ALLOWED_SUB:
                    return True
            at_cmd = False
        i += 1
    return False


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))
    return 0


def main():
    try:
        data = json.load(sys.stdin)
    except Exception as exc:  # noqa: BLE001
        return deny(f"codex_guard อ่านข้อมูล hook ไม่ได้ ({exc}) จึงไม่อนุญาตคำสั่งนี้ · ลองใหม่ หรือแจ้งผู้ดูแล plugin")
    cmd = (data.get("tool_input") or {}).get("command", "") if isinstance(data, dict) else None
    if not isinstance(cmd, str):
        return deny("codex_guard: ข้อมูลคำสั่งไม่ใช่ข้อความ จึงไม่อนุญาต")
    plain = re.sub(r"[\"'\\]", "", cmd).lower()
    if "codex" not in plain:
        return 0
    try:
        if blocked(cmd):
            return deny(REASON)
    except ValueError as exc:
        return deny(f"codex_guard แยกคำสั่งที่มีคำว่า codex ไม่ได้ ({exc}) จึงไม่อนุญาต · เขียนคำสั่งให้ชัดขึ้น หรือใช้ scripts/ask")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        for _s in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(_s, "reconfigure"):
                _s.reconfigure(encoding="utf-8")
    sys.exit(main())
