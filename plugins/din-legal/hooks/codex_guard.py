#!/usr/bin/env python3
"""codex_guard.py — PreToolUse hook ของ plugin din-legal: กันการเรียก Codex CLI ตรง ๆ จากคำสั่ง Bash

เหตุผล: ด่านนโยบายทีมและด่านตัวบทอยู่ใน scripts/ask · ถ้าเรียก codex ตรง ข้อมูลออกไปโดยไม่ผ่านด่าน
วิธีตรวจ: แยกคำสั่งตามไวยากรณ์ shell ด้วยตัวแยกของไฟล์นี้
  - เคารพ single quote · double quote · backslash · comment · ขึ้นบรรทัดใหม่ = ขั้นคำสั่ง
  - $(...) และ `...` (นอก single quote · รวมใน double quote และใน heredoc ที่ delimiter ไม่มี quote) ตรวจแยกอีกชั้น
  - เนื้อหา heredoc ไม่ใช่คำสั่ง · heredoc ที่ delimiter มี quote ไม่ตรวจเนื้อหา
  - ข้ามตัวแปร environment · คำสำคัญ (if then do { ! ...) · redirection นำหน้าคำสั่ง (>/dev/null 2>&1 ...)
  - คำสั่งที่ขึ้นต้นด้วย wrapper (command exec env nohup time sudo xargs nice stdbuf timeout builtin) ตรวจทุกคำจนจบคำสั่งย่อย
  ชื่อโปรแกรมในตำแหน่งคำสั่งเป็น codex / codex.exe (ไม่แยกตัวพิมพ์) / $CODEX_BIN = บล็อก
  $'...' และ $"..." heredoc ที่ไม่มีบรรทัดปิด = แยกไม่ได้ จึงบล็อกเมื่อคำสั่งมีคำว่า codex
  wrapper ที่มีคำว่า codex เป็นอาร์กิวเมนต์ (เช่น command echo codex) ถูกบล็อกด้วย โดยตั้งใจเลือกบล็อกเกินแทนปล่อยหลุด
  เว้น codex login · logout · --version · -V · --help · -h
อ่านข้อมูล hook ไม่ได้ · ข้อมูลผิดชนิด · แยกคำสั่งที่มีคำว่า codex ไม่ได้ · hook ล้มด้วยเหตุใดก็ตาม = บล็อก (fail-closed)
คำสั่งที่ไม่มีคำว่า codex เลย (ไม่แยกตัวพิมพ์ หลังตัดเครื่องหมายคำพูดและ backslash) = อนุญาตทันที
ขอบเขต: กันการเรียก codex ตรงจากคำสั่งที่ Claude สร้าง ไม่ได้ออกแบบให้ทนการหลบเลี่ยงโดยเจตนาของผู้ใช้เครื่อง (ผู้ใช้เปิด Terminal เรียก codex เองได้อยู่แล้ว)
  ชื่อโปรแกรมที่สร้างขณะรัน (eval ตัวแปรอื่น สคริปต์อื่น alias) ตรวจไม่ได้ · ด่านหลักคือ scripts/ask
"""
import json
import re
import sys

SEP_OPS = {";", "&&", "||", "|", "&", "(", ")", "\n", ";;", "|&"}
REDIR_OPS = {">", ">>", "<", "<<", "<<-", "<<<", "&>", "&>>", ">&", "<&", "<>", ">|"}
OPS = sorted(SEP_OPS | REDIR_OPS, key=len, reverse=True)
WRAPPERS = {"command", "exec", "env", "nohup", "time", "sudo", "xargs", "nice", "stdbuf", "timeout", "builtin"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "{", "}", "!", "[[", "]]"}
ALLOWED_SUB = {"login", "logout", "--version", "-V", "--help", "-h"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
REASON = ("plugin din-legal: ห้ามเรียก Codex CLI ตรง เพราะข้ามด่านนโยบายทีมและด่านตัวบท "
          "ใช้ \"${CLAUDE_PLUGIN_ROOT}/scripts/ask\" gpt แทน (สกิล team-rules ข้อ 2) · "
          "คำสั่งที่อนุญาต: codex login · codex logout · codex --version")


def paren_body(s, i):
    """s[i] อยู่หลัง '$(' · คืน (เนื้อใน, ตำแหน่งหลัง ')') · นับวงเล็บและข้ามข้อความใน quote"""
    depth, j, quote = 1, i, None
    while j < len(s):
        c = s[j]
        if quote:
            if c == "\\" and quote == '"':
                j += 2
                continue
            if c == quote:
                quote = None
        elif c == "\\":
            j += 2
            continue
        elif c in "'\"":
            quote = c
        elif c == "#" and (j == i or s[j - 1] in " \t\n;&|("):
            while j < len(s) and s[j] != "\n":
                j += 1
            continue
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return s[i:j], j + 1
        j += 1
    raise ValueError("วงเล็บ $( ไม่ปิด")


def backtick_body(s, i):
    """s[i] อยู่หลัง '`' · คืน (เนื้อใน, ตำแหน่งหลัง '`')"""
    j = i
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == "`":
            return s[i:j], j + 1
        j += 1
    raise ValueError("backtick ไม่ปิด")


def expansions(text):
    """หา $(...) และ `...` ในข้อความแบบ double quote หรือเนื้อ heredoc ที่ไม่มี quote"""
    out, i = [], 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text.startswith("$(", i) and not text.startswith("$((", i):
            body, i = paren_body(text, i + 2)
            out.append(body)
            continue
        if text[i] == "`":
            body, i = backtick_body(text, i + 1)
            out.append(body)
            continue
        i += 1
    return out


def unquote_word(raw):
    """ตัด quote ของคำตามกติกา Bash (ใช้กับ delimiter ของ heredoc) · คืน (คำ, มี quote หรือไม่)"""
    out, i, quoted = [], 0, False
    while i < len(raw):
        c = raw[i]
        if c == "'":
            j = raw.find("'", i + 1)
            if j == -1:
                raise ValueError("single quote ใน delimiter ไม่ปิด")
            out.append(raw[i + 1:j]); quoted = True; i = j + 1
        elif c == '"':
            j = i + 1
            while j < len(raw) and raw[j] != '"':
                if raw[j] == "\\" and j + 1 < len(raw) and raw[j + 1] in '"\\$`':
                    j += 1
                out.append(raw[j]); j += 1
            if j >= len(raw):
                raise ValueError("double quote ใน delimiter ไม่ปิด")
            quoted = True; i = j + 1
        elif c == "\\":
            if i + 1 < len(raw):
                out.append(raw[i + 1])
            quoted = True; i += 2
        else:
            out.append(c); i += 1
    return "".join(out), quoted


def lex(cmd):
    """แยกคำสั่งเป็น token (ชนิด, ค่า) และรายการคำสั่งซ้อนที่ต้องตรวจต่อ"""
    tokens, subs, heredocs = [], [], []
    cur, in_word, i, n = [], False, 0, len(cmd)

    def flush():
        nonlocal cur, in_word
        if in_word:
            tokens.append(("word", "".join(cur)))
        cur, in_word = [], False

    while i < n:
        c = cmd[i]
        if c == "\\":
            if i + 1 < n and cmd[i + 1] == "\n":
                i += 2
                continue
            if i + 1 < n:
                cur.append(cmd[i + 1])
            in_word = True
            i += 2
            continue
        if c == "'":
            j = cmd.find("'", i + 1)
            if j == -1:
                raise ValueError("single quote ไม่ปิด")
            cur.append(cmd[i + 1:j])
            in_word, i = True, j + 1
            continue
        if c == '"':
            j = i + 1
            while j < n:
                if cmd[j] == "\\":
                    if j + 1 < n:
                        cur.append(cmd[j + 1])
                    j += 2
                    continue
                if cmd.startswith("$(", j) and not cmd.startswith("$((", j):
                    body, j = paren_body(cmd, j + 2)
                    subs.append(body)
                    cur.append("$(…)")
                    continue
                if cmd[j] == "`":
                    body, j = backtick_body(cmd, j + 1)
                    subs.append(body)
                    cur.append("`…`")
                    continue
                if cmd[j] == '"':
                    break
                cur.append(cmd[j])
                j += 1
            else:
                raise ValueError("double quote ไม่ปิด")
            in_word, i = True, j + 1
            continue
        if cmd.startswith("$'", i) or cmd.startswith('$"', i):
            raise ValueError("ไม่รองรับ $'...' หรือ $\"...\" ในคำสั่งที่มีคำว่า codex")
        if cmd.startswith("$(", i) and not cmd.startswith("$((", i):
            body, i = paren_body(cmd, i + 2)
            subs.append(body)
            cur.append("$(…)")
            in_word = True
            continue
        if c == "`":
            body, i = backtick_body(cmd, i + 1)
            subs.append(body)
            cur.append("`…`")
            in_word = True
            continue
        if c == "#" and not in_word:
            while i < n and cmd[i] != "\n":
                i += 1
            continue
        if c in " \t\r":
            flush()
            i += 1
            continue
        if c == "\n":
            flush()
            tokens.append(("op", "\n"))
            i += 1
            for delim, quoted, strip_tabs in heredocs:  # เนื้อ heredoc เริ่มบรรทัดถัดไป
                body, closed = [], False
                while i < n:
                    end = cmd.find("\n", i)
                    line = cmd[i:] if end == -1 else cmd[i:end]
                    i = n if end == -1 else end + 1
                    if (line.lstrip("\t") if strip_tabs else line) == delim:
                        closed = True
                        break
                    body.append(line)
                if not closed:
                    raise ValueError(f"ไม่พบบรรทัดปิด heredoc ({delim})")
                if not quoted:
                    subs.extend(expansions("\n".join(body)))
            heredocs = []
            continue
        op = next((o for o in OPS if o != "\n" and cmd.startswith(o, i)), None)
        if op:
            flush()
            tokens.append(("op", op))
            i += len(op)
            if op in ("<<", "<<-"):
                while i < n and cmd[i] in " \t":
                    i += 1
                j, q = i, None
                while j < n and (q or cmd[j] not in " \t\n;&|()<>"):
                    if q:
                        if cmd[j] == q:
                            q = None
                    elif cmd[j] in "'\"":
                        q = cmd[j]
                    elif cmd[j] == "\\":
                        j += 1
                    j += 1
                raw = cmd[i:j]
                if not raw:
                    raise ValueError("heredoc ไม่มี delimiter")
                delim, quoted = unquote_word(raw)
                tokens.append(("word", delim))
                heredocs.append((delim, quoted, op == "<<-"))
                i = j
            continue
        cur.append(c)
        in_word = True
        i += 1
    flush()
    if heredocs:
        raise ValueError("heredoc ไม่มีเนื้อหาหรือบรรทัดปิด")
    return tokens, subs


def is_codex(word):
    w = word.strip()
    if w in ("$CODEX_BIN", "${CODEX_BIN}"):
        return True
    base = re.split(r"[/\\]", w)[-1].lower()
    return base in ("codex", "codex.exe")


def next_word(tokens, i):
    """คำถัดไปหลังตำแหน่ง i ในคำสั่งย่อยเดียวกัน (ข้าม redirection และเป้าหมาย)"""
    j = i + 1
    while j < len(tokens):
        kind, v = tokens[j]
        if kind == "op":
            if v in REDIR_OPS:
                j += 2
                continue
            return ""
        return v
    return ""


def blocked(cmd, depth=0):
    """True = มีการเรียก codex ที่ไม่ได้รับอนุญาต · ValueError = แยกคำสั่งไม่ได้"""
    if depth > 8:
        raise ValueError("คำสั่งซ้อนลึกเกินไป")
    tokens, subs = lex(cmd)
    at_cmd, i = True, 0
    while i < len(tokens):
        kind, v = tokens[i]
        if kind == "op":
            if v in SEP_OPS:
                at_cmd = True
                i += 1
            elif v in REDIR_OPS:
                i += 2  # ข้ามเป้าหมายของ redirection
            else:
                i += 1
            continue
        if at_cmd:
            nxt_is_redir = i + 1 < len(tokens) and tokens[i + 1] == ("op", tokens[i + 1][1]) and tokens[i + 1][1] in REDIR_OPS
            if (v.isdigit() and nxt_is_redir) or ASSIGN.match(v) or v in KEYWORDS:
                i += 1
                continue
            if v in WRAPPERS:
                j = i + 1
                while j < len(tokens) and not (tokens[j][0] == "op" and tokens[j][1] in SEP_OPS):
                    if tokens[j][0] == "word" and is_codex(tokens[j][1]) and next_word(tokens, j) not in ALLOWED_SUB:
                        return True
                    j += 1
                i = j
                continue
            if is_codex(v) and next_word(tokens, i) not in ALLOWED_SUB:
                return True
            at_cmd = False
        i += 1
    return any(blocked(s, depth + 1) for s in subs)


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
    tool_input = data.get("tool_input", {}) if isinstance(data, dict) else None
    if not isinstance(tool_input, dict):
        return deny("codex_guard: ข้อมูล tool_input ผิดชนิด จึงไม่อนุญาต")
    cmd = tool_input.get("command", "")
    if not isinstance(cmd, str):
        return deny("codex_guard: ข้อมูลคำสั่งไม่ใช่ข้อความ จึงไม่อนุญาต")
    if "codex" not in re.sub(r"[\"'\\$]", "", cmd.replace("\\\n", "")).lower():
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
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 — hook ล้มด้วยเหตุใดก็ตาม = บล็อก
        deny(f"codex_guard ล้ม ({type(exc).__name__}) จึงไม่อนุญาตคำสั่งนี้ · แจ้งผู้ดูแล plugin")
        sys.exit(0)
