#!/bin/bash
# ทดสอบ scripts/ask ด้วย Codex จำลอง (ไม่ส่งข้อมูลออกนอกเครื่อง) · รัน: bash tests/test_ask.sh · exit 0 = ผ่านทุกข้อ
# ยืนยัน 2 เรื่อง: (1) ด่านไม่ผ่าน = Codex ไม่ถูกเรียก (2) ด่านผ่าน = Codex ได้ payload ชุดเดียวกับที่สแกน และ flag ควบคุมครบ
set -u
REPO="$(cd "$(dirname "$0")/.." && pwd)"; P="$REPO/plugins/din-legal"; A="$P/scripts/ask"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
FAKE="$T/fake-codex"; CALLS="$T/calls"
cat > "$FAKE" <<'SH'
#!/bin/bash
# Codex จำลอง: บันทึก argument และ stdin · เขียนคำตอบลงไฟล์ -o
n=$(( $(cat "$CALLS_DIR/count" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$CALLS_DIR/count"
printf '%s\n' "$@" > "$CALLS_DIR/args.$n"; cat > "$CALLS_DIR/stdin.$n"
out=""; prev=""; for a in "$@"; do [ "$prev" = "-o" ] && out="$a"; prev="$a"; done
[ -n "$out" ] && echo "OK จากตัวจำลอง" > "$out"; exit 0
SH
chmod +x "$FAKE"; mkdir -p "$CALLS"
export CALLS_DIR="$CALLS" CODEX_BIN="$FAKE" COUNCIL_LOG_DIR="$T/logs" HOME="$T/home"; mkdir -p "$HOME"
fail=0; n=0
calls() { cat "$CALLS/count" 2>/dev/null || echo 0; }
blocked() {  # blocked <ชื่อกรณี> <คำสั่ง...> : ต้อง exit 2 และ Codex ไม่ถูกเรียก
  local name="$1"; shift; local before after rc
  before="$(calls)"; "$@" >/dev/null 2>&1; rc=$?; after="$(calls)"; n=$((n+1))
  if [ "$rc" -ne 2 ] || [ "$before" != "$after" ]; then fail=$((fail+1)); echo "FAIL $name (exit $rc · เรียก Codex $((after-before)) ครั้ง)"; fi
}
cd "$T"
printf 'ผู้กู้ เลขประจำตัว 1-2345-67890-12-3\n' > id.md
printf 'x' > a.png
cp -R "$P" "$T/nopol"; rm "$T/nopol/council/team-policy.conf"
cp -R "$P" "$T/full"; echo 'ASK_POLICY=full' > "$T/full/council/team-policy.conf"
blocked "ไม่มีไฟล์นโยบาย" "$T/nopol/scripts/ask" gpt --no-law x "ทดสอบ"
blocked "นโยบายไม่รู้จัก" "$T/full/scripts/ask" gpt --no-law x "ทดสอบ"
blocked "env ASK_POLICY=off" env ASK_POLICY=off "$A" gpt --no-law x "นายสมชาย ใจดี"
blocked "ชื่อในคำขอ" "$A" gpt --no-law x "นายสมชาย ใจดี ผิดสัญญาหรือไม่"
blocked "ชื่อผ่าน stdin" sh -c "printf 'น.ส.สมหญิง ใจงาม' | '$A' gpt --no-law x -"
blocked "เลขบัตรใน -f" "$A" gpt --no-law x -f id.md "ตรวจ"
blocked "เลขบัตรใน -L" "$A" gpt --no-law x -L id.md "ตรวจ"
cp id.md "นายสมชาย.md"; printf 'ไม่มีข้อมูลบุคคล\n' > "นายสมชาย.md"
blocked "ชื่อบุคคลในชื่อไฟล์" "$A" gpt --no-law x -f "นายสมชาย.md" "ตรวจ"
blocked "แนบภาพ" "$A" gpt --no-law x -i a.png "อ่าน"
blocked "ชื่อนิติบุคคล" "$A" gpt --no-law x "บริษัท ตัวอย่างการค้า จำกัด ผิดนัด"
blocked "อ้างมาตราไม่มี -L" "$A" gpt "นาย A ผิดสัญญาตามมาตรา 215 หรือไม่"
mkdir -p "$HOME/.config/din-legal"; printf 'ASK_POLICY=full\nGPT_WEB_SEARCH=live\n' > "$HOME/.config/din-legal/council.conf"
blocked "ค่าส่วนตัวตั้งนโยบาย" "$A" gpt --no-law x "นายสมชาย ใจดี"
printf 'python3() { cat >/dev/null; }\n' > "$HOME/.config/din-legal/council.conf"
blocked "ค่าส่วนตัวพยายามนิยามฟังก์ชัน" "$A" gpt --no-law x "นายสมชาย ใจดี"
rm "$HOME/.config/din-legal/council.conf"
blocked "ฟังก์ชัน python3 ทาง environment" bash -c 'python3() { cat >/dev/null; }; export -f python3; "$0" gpt --no-law x "นายสมชาย ใจดี"' "$A"
blocked "ฟังก์ชัน python3 ทาง environment + รันผ่าน bash" bash -c 'python3() { cat >/dev/null; }; export -f python3; bash "$0" gpt --no-law x "นายสมชาย ใจดี"' "$A"
# fakeroot = สำเนา plugin ที่ใช้งานได้ครบ แต่ตัวสแกนปล่อยทุกอย่าง · กรณีควบคุมต้องเรียก Codex จำลองได้ จึงพิสูจน์ว่ากรณีโจมตีถูกกันด้วยด่าน ไม่ใช่เพราะ fakeroot เสีย
cp -R "$P" "$T/fakeroot"; printf 'import sys\nsys.stdin.read()\n' > "$T/fakeroot/council/tools/pii_scan.py"
before="$(calls)"; "$T/fakeroot/scripts/ask" gpt --no-law x "นายสมชาย ใจดี" >/dev/null 2>&1; n=$((n+1))
[ "$(calls)" = "$((before+1))" ] || { fail=$((fail+1)); echo "FAIL กรณีควบคุม: fakeroot ต้องเรียก Codex จำลองได้"; }
blocked "ฟังก์ชัน pwd ชี้ ROOT ไป fakeroot (รันตรง)" env FR="$T/fakeroot" bash -c 'pwd() { builtin echo "$FR"; }; export -f pwd; "$0" gpt --no-law x "นายสมชาย ใจดี"' "$A"
blocked "ฟังก์ชัน unset declare pwd + รันผ่าน bash" env FR="$T/fakeroot" bash -c 'unset() { :; }; declare() { :; }; pwd() { builtin echo "$FR"; }; export -f unset declare pwd; bash "$0" gpt --no-law x "นายสมชาย ใจดี"' "$A"
blocked "รันผ่าน bash แม้ข้อความสะอาด" bash "$A" gpt --no-law x "คำถามทั่วไป"
cp -R "$P" "$T/pre"; printf '\nติดต่อ นายสมชาย ใจดี\n' >> "$T/pre/council/preamble.md"
blocked "ข้อมูลบุคคลใน preamble" "$T/pre/scripts/ask" gpt --no-law x "คำถามทั่วไป"
cp -R "$P" "$T/role"; printf '\nอ้างอิง นายสมชาย ใจดี\n' >> "$T/role/council/roles/auditor.md"
blocked "ข้อมูลบุคคลในบทบาท" "$T/role/scripts/ask" gpt --no-law x --role auditor "คำถามทั่วไป"
cp -R "$P" "$T/scanfail"; printf 'import sys\nsys.exit(1)\n' > "$T/scanfail/council/tools/pii_scan.py"
blocked "ตัวสแกนล้ม" "$T/scanfail/scripts/ask" gpt --no-law x "คำถามทั่วไป"
cp -R "$P" "$T/scanmissing"; rm "$T/scanfail/council/tools/pii_scan.py" "$T/scanmissing/council/tools/pii_scan.py" 2>/dev/null; true
blocked "ไม่มีตัวสแกน" "$T/scanmissing/scripts/ask" gpt --no-law x "คำถามทั่วไป"
mkdir -p "$T/badbin"; printf '#!/bin/sh\ncat >/dev/null\n' > "$T/badbin/python3"; chmod +x "$T/badbin/python3"
blocked "python3 ปลอมใน PATH" env PATH="$T/badbin:$PATH" "$A" gpt --no-law x "นายสมชาย ใจดี"
before="$(calls)"; env FR="$T/fakeroot" bash -c 'exit() { :; }; echo() { :; }; pwd() { builtin printf "%s\n" "$FR"; }; export -f exit echo pwd; bash "$0" gpt --no-law x "นายสมชาย ใจดี"' "$A" >/dev/null 2>&1; rc=$?; n=$((n+1))
{ [ "$rc" -ne 0 ] && [ "$(calls)" = "$before" ]; } || { fail=$((fail+1)); echo "FAIL exit/echo ถูกทับ + รันผ่าน bash (exit $rc)"; }
# ---- ทางผ่าน ----
printf 'ข้อเท็จจริง: นาย A ขายที่ดินให้ บริษัท X-1 เมื่อ 1 ม.ค. 2569\n' > facts.md
printf 'มาตรา 456 การซื้อขายอสังหาริมทรัพย์ ถ้ามิได้ทำเป็นหนังสือ...\n' > law.md
before="$(calls)"
GPT_WEB_SEARCH=live ASK_KEEP_TMP=1 "$A" gpt -f facts.md -L law.md "สัญญาตามมาตรา 456 สมบูรณ์หรือไม่" > out.txt 2>err.txt; rc=$?; k="$(calls)"; n=$((n+1))
if [ "$rc" -ne 0 ] || [ "$k" != "$((before+1))" ]; then fail=$((fail+1)); echo "FAIL ทางผ่าน (exit $rc · เรียก $((k-before)) ครั้ง)"; cat err.txt; else
  s="$CALLS/stdin.$k"; a="$CALLS/args.$k"
  for need in '[บริบท]' '[คำขอ]' 'สัญญาตามมาตรา 456' '<file name="facts.md">' 'นาย A ขายที่ดิน' '<file name="law.md" kind="law-source">'; do
    n=$((n+1)); grep -qF -- "$need" "$s" || { fail=$((fail+1)); echo "FAIL payload ขาด: $need"; }
  done
  n=$((n+1)); grep -qF "$T" "$s" && { fail=$((fail+1)); echo "FAIL payload มีพาธเต็ม"; }
  for need in exec --ignore-user-config read-only 'web_search="disabled"' 'features.shell_tool=false' 'features.plugins=false' '-'; do
    n=$((n+1)); grep -qxF -- "$need" "$a" || { fail=$((fail+1)); echo "FAIL argument ขาด: $need"; }
  done
  n=$((n+1)); grep -qF "OK จากตัวจำลอง" out.txt || { fail=$((fail+1)); echo "FAIL ไม่พิมพ์คำตอบ"; }
  # payload ที่ตัวสแกนอ่าน (ไฟล์ prompt.txt ใน TMPD ที่เก็บไว้) ต้องตรงกับ stdin ของ Codex ทุกไบต์
  kept="$(sed -n 's/.*เก็บไฟล์ชั่วคราวไว้ที่ \(.*\) (ไม่ลบ).*/\1/p' err.txt | head -1)"
  n=$((n+1)); if [ -n "$kept" ] && cmp -s "$kept/prompt.txt" "$s"; then :; else fail=$((fail+1)); echo "FAIL payload ที่สแกนกับที่ส่งไม่ตรงกันทุกไบต์ (kept=$kept)"; fi
  [ -n "$kept" ] && rm -rf "$kept"
fi
"$A" gpt --web --no-law x "คำถามกฎหมายทั่วไป" >/dev/null 2>&1; k="$(calls)"; n=$((n+1))
grep -qxF 'web_search="live"' "$CALLS/args.$k" || { fail=$((fail+1)); echo "FAIL --web ไม่เปิดเว็บ"; }
echo "scripts/ask: $((n-fail))/$n ผ่าน"
[ "$fail" -eq 0 ]
