#!/usr/bin/env python3
"""lawgate.py — ด่านตัวบทของ bin/ask (16 พ.ย. 2569 · ผู้ใช้สั่งหลังพบงานกฎหมาย 4 งานใน 13–14 พ.ย. ส่ง ChatGPT โดยไม่มีข้อความตัวบท)

ที่มา: กฎ 12 พ.ย. 2569 ในสกิล cross-review ข้อ 4 ให้แนบข้อเท็จจริงและตัวบทให้ ChatGPT ทุกงานที่อ้างกฎหมาย แต่ไม่มีโค้ดบังคับ
ใช้: printf '%s\\0%s' "<คำขอและเนื้อหา -f>" "<เนื้อหา -L>" | python3 -I lawgate.py -
  ส่วนก่อน NUL = prompt + เนื้อหา -f ทุกไฟล์ (ไม่รวม preamble และบทบาท) · ส่วนหลัง NUL = เนื้อหา -L ทุกไฟล์ (ว่างได้)
  (รับทาง stdin ไม่มีไฟล์ชั่วคราว · bash ส่ง NUL ในข้อความไม่ได้ จึงใช้เป็นตัวคั่นได้ปลอดภัย)
ผล: บรรทัดแรก PASS หรือ BLOCK ตามด้วยรายละเอียด · exit 0 = ผ่าน · 3 = บล็อก · อื่น ๆ = ตรวจไม่ได้ (ผู้เรียกถือว่าไม่ผ่าน)
บล็อกเมื่อ: (1) อ้างมาตราแต่ไฟล์ -L ไม่มีมาตราที่อ้างแม้แต่มาตราเดียว (นับเฉพาะเลขที่ตามหลัง "มาตรา" หรือ "ม." ในไฟล์ -L)
           (2) อ้างฎีกาแต่ไฟล์ -L ไม่มีเลขฎีกาที่อ้างแม้แต่ฉบับเดียว
เตือน (ไม่บล็อก): เลขมาตราหรือฎีกาที่อ้างแต่ไม่มีในไฟล์ -L
ขอบเขต: ด่านนี้เป็นพื้นขั้นต่ำ ตรวจว่ามีข้อความต้นทางของสิ่งที่อ้างอยู่บ้าง ไม่รับรองว่าตัวบทครบ ถูกฉบับ หรือใช้บังคับ ณ วันของเหตุการณ์
          เลขมาตราเดียวกันของคนละกฎหมายนับเป็นเลขเดียว (ตรวจระดับเลข ไม่ตรวจชื่อกฎหมาย)
แก้ 16 พ.ย. 2569 ตามผลตรวจ ChatGPT: เว้นวรรครอบ "ที่" และ "/" · มาตราทวิ ตรี ฯลฯ · รายการหลายเลขหลังคำนำเดียว · อ่านเลขเต็มไม่ตัดเลขยาว · รับทาง stdin
แก้รอบจุดแก้: ทวิตามด้วยคำไทย · เลขฎีกาเปล่าในต้นทางรับเฉพาะช่อง JSON เลขคดี · เลขหลายส่วน (108/1/2) เป็นรหัสเดียว · ฎ. ที่ · ตามม.108 · ขยายช่วงเลข
"""
import re
import sys

THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
THAI_ANY = "฀-๿"
THAI_LETTER = "ก-๎"   # พยัญชนะ สระ วรรณยุกต์ (ไม่รวมเลขไทย)
COMBINING = "ัิ-ฺ็-๎"   # สระบน-ล่างและวรรณยุกต์ที่เกาะพยัญชนะ = ยังไม่จบพยางค์
# คำต่อท้ายเลขมาตรา: ฉ ต้องไม่มีอักษรไทยตาม (กัน "108 ฉบับ") · คำอื่นจบพยางค์แล้วต่อคำไทยได้ (เช่น "108 ทวิแห่ง")
SUFFIX = (r"(?:ฉ(?![" + THAI_LETTER + r"])"
          r"|(?:ทวิ|ตรี|จัตวา|เบญจ|สัตต|อัฏฐ|นว|ทศ)(?![" + COMBINING + r"]))")
RANGE = r"(?:ถึง|–|—|-)"
SEP = r"\s*(?:,|และ|หรือ|" + RANGE + r")\s*"

# อ่านเลขเต็ม รวมทุกส่วนที่คั่นด้วย / (108/1/2 เป็นรหัสเดียว ไม่ตัดเหลือ 108/1 จึงไม่ตรงกับต้นทางและนับเป็นเลขที่ขาด)
S_ITEM = r"\d+(?:/\d+)*(?:" + SUFFIX + r")?"
# "ม." ติดอักษรไทยข้างหน้านับเฉพาะหลังคำเชื่อม (ตามม.108) · ไม่นับหน่วย มม. กม. ชม. ซม. ที่มีเลขตาม (ย้อนตรวจ log 15 พ.ย. 2569 พบ) · ม.ค. ไม่นับเพราะไม่มีเลขตาม
S_KEY = (r"(?:มาตรา|(?:(?<=ตาม)|(?<=และ)|(?<=หรือ)|(?<=ใน)|(?<=ถึง)|(?<=แห่ง)|(?<=กับ)|(?<![" + THAI_ANY + r"]))ม\.)")
SECTION_RE = re.compile(S_KEY + r"\s*(" + S_ITEM + r"(?:" + SEP + S_ITEM + r")*)")

J_ITEM = r"\d+(?:/\d+)+"
J_KEY = r"(?:ฎีกา|(?<!ก)ฎ\.)\s*(?:ที่)?"   # ฎีกาที่ · ฎีกา ที่ · ฎ. ที่ · ฎ. (ไม่นับ "กฎ.")
JUDGMENT_RE = re.compile(J_KEY + r"\s*(" + J_ITEM + r"(?:" + SEP + J_ITEM + r")*)")
# เลขฎีกาในต้นทางที่ไม่มีคำนำ: รับเฉพาะช่อง JSON ที่ชื่อบอกว่าเป็นเลขคดี (ไม่รับเลขเปล่าทั่วไป เช่น "หนังสือที่ 123/2550")
J_FIELD_RE = re.compile(r'"[^"\n]*(?:case|deka|decision|ฎีกา|คดี)[^"\n]*"\s*:\s*"?\s*(' + J_ITEM + r")", re.I)
SHOW = 15


def norm(text):
    t = text.translate(THAI_DIGITS)
    t = re.sub(r"(?<=\d)\s*/\s*(?=\d)", "/", t)                  # 108 / 1 → 108/1
    t = re.sub(r"(\d)\s*(" + SUFFIX + r")", r"\1\2", t)          # 108 ทวิ → 108ทวิ
    return t


def items(group, item_re):
    """แยกรายการเลขหลังคำนำ · ช่วงเลขจำนวนเต็มล้วน (108–110) ขยายครบทุกเลข เมื่อช่วงไม่เกิน 50"""
    out, prev, pend_range = set(), None, False
    for m in re.finditer(item_re + "|" + RANGE, group):
        tok = m.group(0)
        if re.fullmatch(RANGE, tok):
            pend_range = True
            continue
        if pend_range and prev and prev.isdigit() and tok.isdigit() and 0 < int(tok) - int(prev) <= 50:
            out.update(str(k) for k in range(int(prev) + 1, int(tok)))
        out.add(tok)
        prev, pend_range = tok, False
    return out


def sections(text):
    out = set()
    for m in SECTION_RE.finditer(text):
        out |= items(m.group(1), S_ITEM)
    return out


def judgments(text, fields=False):
    out = set()
    for m in JUDGMENT_RE.finditer(text):
        out |= items(m.group(1), J_ITEM)
    if fields:
        out.update(J_FIELD_RE.findall(text))
    return out


def order(items):
    return sorted(items, key=lambda s: ([int(x) for x in re.findall(r"\d+", s)], s))


def brief(items):
    items = order(items)
    more = f" (และอีก {len(items) - SHOW})" if len(items) > SHOW else ""
    return ", ".join(items[:SHOW]) + more


def check(doc, law):
    doc, law = norm(doc), norm(law)
    cited_s, cited_j = sections(doc), judgments(doc)
    has_law = bool(law.strip())
    miss_s = cited_s - sections(law)
    miss_j = cited_j - judgments(law, fields=True)
    block = []
    if cited_s and miss_s == cited_s:
        why = "ไม่มีไฟล์ตัวบท (-L)" if not has_law else "ไฟล์ -L ไม่มีมาตราที่อ้างเลย"
        block.append(f"อ้างมาตรา {len(cited_s)} เลข ({brief(cited_s)}) แต่{why}")
    if cited_j and miss_j == cited_j:
        why = "ไม่มีไฟล์ตัวบทหรือคำพิพากษา (-L)" if not has_law else "ไฟล์ -L ไม่มีเลขฎีกาที่อ้างเลย"
        block.append(f"อ้างฎีกา {len(cited_j)} ฉบับ ({brief(cited_j)}) แต่{why}")
    lines = ["BLOCK" if block else "PASS", *block,
             f"สรุป: มาตรา {len(cited_s)} เลข · ฎีกา {len(cited_j)} ฉบับ · ไฟล์ -L {'มี' if has_law else 'ไม่มี'}"]
    if not block and miss_s:
        lines.append(f"เตือน: มาตราที่อ้างแต่ไม่มีในไฟล์ -L {len(miss_s)} เลข: {brief(miss_s)}")
    if not block and miss_j:
        lines.append(f"เตือน: ฎีกาที่อ้างแต่ไม่มีในไฟล์ -L {len(miss_j)} ฉบับ: {brief(miss_j)}")
    return (3 if block else 0), lines


def main(argv):
    if argv[1:] != ["-"]:
        print("ใช้: printf '%s\\0%s' <คำขอและเอกสาร> <ตัวบท> | lawgate.py -", file=sys.stderr)
        return 2
    data = sys.stdin.buffer.read()
    if b"\0" not in data:
        print("lawgate: ไม่พบตัวคั่น NUL ระหว่างคำขอกับไฟล์ -L", file=sys.stderr)
        return 2
    doc, _, law = data.partition(b"\0")
    rc, lines = check(doc.decode("utf-8"), law.decode("utf-8"))
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    if sys.platform == "win32":  # 24 พ.ย. 2569: bin/ask เรียกด้วย python3 -I ซึ่งไม่อ่าน PYTHONIOENCODING · Windows ค่าเริ่มต้น cp1252 พิมพ์ไทยแล้วล้ม (UnicodeEncodeError) · เครื่องอื่นไม่เปลี่ยน
        for _s in (sys.stdout, sys.stderr):
            if hasattr(_s, "reconfigure"):
                _s.reconfigure(encoding="utf-8")
    try:
        sys.exit(main(sys.argv))
    except (OSError, UnicodeDecodeError) as exc:
        print(f"lawgate: อ่านข้อมูลไม่ได้: {exc}", file=sys.stderr)
        sys.exit(1)
