#!/bin/bash
# ทดสอบ hook codex_guard.py · รัน: bash tests/test_codex_guard.sh · exit 0 = ผ่านทุกข้อ
G="$(cd "$(dirname "$0")/.." && pwd)/plugins/din-legal/hooks/codex_guard.py"
fail=0; n=0
t() {
  local exp="$1" c="$2" r d
  r="$(python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$c" | python3 "$G")"
  d=allow; case "$r" in *'"deny"'*) d=DENY ;; esac
  n=$((n+1))
  if [ "$d" != "$exp" ]; then fail=$((fail+1)); printf 'FAIL ต้องได้ %s ได้ %s | %s\n' "$exp" "$d" "$(printf '%s' "$c" | tr '\n' '⏎')"; fi
}
raw() {  # raw <ต้องได้> <ข้อมูล JSON ดิบ> <ชื่อกรณี>
  local exp="$1" r d
  r="$(printf '%s' "$2" | python3 "$G")"; d=allow; case "$r" in *'"deny"'*) d=DENY ;; esac
  n=$((n+1)); [ "$d" = "$exp" ] || { fail=$((fail+1)); echo "FAIL $3"; }
}
# ต้องบล็อก
t DENY 'codex exec "hello"'
t DENY '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex exec -m gpt-6.1-sol -'
t DENY 'cd /tmp && codex e "x"'
t DENY 'FOO=1 codex exec x'
t DENY 'echo hi | codex exec -'
t DENY 'codex.exe exec x'
t DENY '"$CODEX_BIN" exec x'
t DENY '${CODEX_BIN} exec x'
t DENY 'command -- codex exec x'
t DENY 'co"dex" exec x'
t DENY "co'dex' exec x"
t DENY 'codex --version "$(codex exec x)"'
t DENY 'echo `codex exec x`'
t DENY 'timeout 30 codex exec x'
t DENY 'sudo -u me codex exec x'
t DENY 'env -u HOME codex exec x'
t DENY 'if true; then codex exec x; fi'
t DENY '{ codex exec x; }'
t DENY 'codex'
# ต้องอนุญาต
t allow 'codex login'
t allow '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex login'
t allow 'codex --version'
t allow '"$CODEX_BIN" login'
t allow 'grep -n codex README.md'
t allow "printf '%s\n' 'ตัวอย่าง; codex exec x'"
t allow '"${CLAUDE_PLUGIN_ROOT}/scripts/ask" gpt --no-web "อธิบายว่าทำไมห้าม codex exec"'
t allow "$(printf '%s\n' '"$ASK" gpt - <<'"'"'PROMPT'"'"'' 'ตรวจคำสั่ง; codex exec x' 'PROMPT')"
t allow 'ls ~/.codex'
t allow 'echo $CODEX_BIN'
t allow 'git commit -m "กัน codex exec ตรง"'
t allow 'ls -la'
# ข้อมูล hook ผิดรูป
raw DENY '{bad json' 'JSON เสียต้องบล็อก'
raw DENY '{"tool_input":{"command":123}}' 'command ไม่ใช่ข้อความต้องบล็อก'
raw allow '{}' 'ไม่มีคำสั่งต้องอนุญาต'
echo "codex_guard: $((n-fail))/$n ผ่าน"
[ "$fail" -eq 0 ]
