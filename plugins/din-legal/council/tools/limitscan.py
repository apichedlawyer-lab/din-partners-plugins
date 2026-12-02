#!/usr/bin/env python3
"""limitscan.py — หาข้อความ "ติดลิมิต" (usage limit · rate limit · 429 · โควตา · เครดิตหมด) ในผลของบริการภายนอก

ผู้ใช้สั่ง 25 พ.ย. 2569: ติดลิมิตต้องแจ้งผู้ใช้ทุกครั้ง (ChatGPT · FourCorners · Claude) ไม่งั้นไม่รู้ว่างานยังเดินอยู่หรือไม่
ใช้โดย bin/ask · bin/make (สแกน log ของ Codex เมื่อล้มหรือ timeout) และ bin/tlex-hook (import ฟังก์ชัน scan)

ใช้: limitscan.py FILE|- [--tail N] [--head CHARS] [--thai]
  --tail N      สแกนเฉพาะ N บรรทัดท้าย (ค่าเริ่มต้น 40 · log ของ Codex มี prompt ทั้งก้อนอยู่ต้นไฟล์ ข้อความ error อยู่ท้าย)
  --head CHARS  สแกนเฉพาะ CHARS ตัวอักษรแรกแทน (ใช้กับคำตอบที่สำเร็จ เพื่อไม่จับคำในเนื้อหากฎหมาย)
  --thai        รวมรูปแบบภาษาไทย (เครดิตไม่เพียงพอ · เกินโควตา · ลิมิต) · ไม่ใส่ให้ log ของ ChatGPT เพราะ prompt ภาษาไทยอาจมีคำเหล่านี้
พิมพ์บรรทัดที่ตรง (สูงสุด 3 บรรทัด ตัดที่ 200 ตัวอักษร) · exit 0 พบ · 1 ไม่พบ · 2 อ่านไฟล์ไม่ได้
ข้อจำกัด: จับตามถ้อยคำ ผลที่พบคือ "พบข้อความลิมิต" พร้อมบรรทัดหลักฐาน ไม่ใช่การยืนยันจากผู้ให้บริการ · ถ้อยคำใหม่ที่ไม่ตรงรูปแบบจะหลุด
"""
import re
import sys

EN = re.compile(
    r"usage[ _-]?limit"                      # Codex/ChatGPT: You've hit your usage limit · usage_limit_reached · Claude: usage limit reached
    r"|rate[ _-]?limit"                      # rate limit · rate_limit_exceeded · Rate limit reached
    r"|too many requests"
    r"|\b429\b"
    r"|insufficient[ _-]?(quota|credits?|balance)"
    r"|exceeded (your )?(current |monthly |daily )?quota"
    r"|quota (exceeded|exhausted|reached)"
    r"|out of credits?"
    r"|credit balance (is )?too low",
    re.IGNORECASE,
)
TH = re.compile(r"เครดิต(ไม่เพียงพอ|ไม่พอ|หมด)|เกินโควตา|โควตา(หมด|เต็ม)|ลิมิต|จำกัดการใช้งาน|ใช้งานเกินกำหนด")


def scan(text, thai=False, limit=3):
    """คืนรายการบรรทัดที่พบข้อความลิมิต (ว่าง = ไม่พบ)"""
    hits = []
    for line in (text or "").splitlines():
        s = line.strip()
        if s and (EN.search(s) or (thai and TH.search(s))):
            hits.append(s[:200])
            if len(hits) >= limit:
                break
    return hits


def main(argv):
    path, tail, head, thai = None, 40, None, False
    it = iter(argv)
    for a in it:
        if a == "--tail":
            tail = int(next(it))
        elif a == "--head":
            head = int(next(it))
        elif a == "--thai":
            thai = True
        elif path is None:
            path = a
        else:
            print("limitscan: ใช้ FILE|- [--tail N] [--head CHARS] [--thai]", file=sys.stderr)
            return 2
    if path is None:
        print("limitscan: ต้องระบุไฟล์หรือ -", file=sys.stderr)
        return 2
    try:
        if path == "-":
            text = sys.stdin.read()
        else:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
    except OSError as e:
        print(f"limitscan: อ่านไม่ได้: {e}", file=sys.stderr)
        return 2
    if head is not None:
        text = text[:head]
    elif tail > 0:
        text = "\n".join(text.splitlines()[-tail:])
    hits = scan(text, thai)
    for h in hits:
        print(h)
    return 0 if hits else 1


if __name__ == "__main__":
    if sys.platform == "win32":  # Windows ค่าเริ่มต้นไม่ใช่ UTF-8 พิมพ์ไทยแล้วล้ม · เครื่องอื่นไม่เปลี่ยน
        for _s in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(_s, "reconfigure"):
                _s.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, StopIteration):
        print("limitscan: --tail/--head ต้องตามด้วยตัวเลข", file=sys.stderr)
        sys.exit(2)
