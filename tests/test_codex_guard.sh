#!/bin/bash
# ทดสอบ hook codex_guard.py · รัน: bash tests/test_codex_guard.sh · exit 0 = ผ่านทุกข้อ
G="$(cd "$(dirname "$0")/.." && pwd)/plugins/din-legal/hooks/codex_guard.py"
fail=0; n=0
t() {
  local exp="$1" c="$2" r d
  r="$(python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$c" | python3 "$G")"; rc=$?
  d=allow; case "$r" in *'"deny"'*) d=DENY ;; esac
  n=$((n+1))
  if [ "$rc" -ne 0 ]; then fail=$((fail+1)); printf 'FAIL hook exit %s | %s\n' "$rc" "$c"; return; fi
  if [ "$d" != "$exp" ]; then fail=$((fail+1)); printf 'FAIL ต้องได้ %s ได้ %s | %s\n' "$exp" "$d" "$(printf '%s' "$c" | tr '\n' '⏎')"; fi
}
raw() {  # raw <ต้องได้> <ข้อมูล JSON ดิบ> <ชื่อกรณี>
  local exp="$1" r d
  r="$(printf '%s' "$2" | python3 "$G")"; rc=$?; d=allow; case "$r" in *'"deny"'*) d=DENY ;; esac
  n=$((n+1)); [ "$rc" -eq 0 ] && [ "$d" = "$exp" ] || { fail=$((fail+1)); echo "FAIL $3 (exit $rc ได้ $d)"; }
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
t DENY "$(printf 'echo ready\ncodex exec x')"
t DENY '>/dev/null codex exec x'
t DENY '2>/dev/null codex exec x'
t DENY 'codex exec x 2>&1 >/dev/null'
t DENY "$(printf 'cat <<EOF\n$(codex exec x)\nEOF')"
t DENY 'CODEX.EXE exec x'
t DENY 'Codex exec x'
t DENY 'echo "$(codex exec x)"'
t DENY "$(printf 'a=1 \\\ncodex exec x')"
t DENY "$(printf 'co\\\ndex exec x')"
t DENY "\$'codex' exec x"
t DENY "$(printf "cat <<'E\"OF'\nsafe\nE\"OF\ncodex exec x")"
t DENY "$(printf 'echo "$( # )\ncodex exec x\n)"')"
t DENY "$(printf 'cat <<EOF\nไม่มีบรรทัดปิด codex exec x')"
t DENY "command echo 'codex'"
t DENY 'cat <<< x; codex exec y'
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
t allow "printf '%s\n' '\$(codex exec x)'"
t allow 'echo hi # $(codex exec x)'
t allow "$(printf "cat <<'EOF'\n\$(codex exec x)\nEOF")"
t allow "$(printf 'cat <<EOF\nตัวอย่าง codex exec x\nEOF')"
t allow 'codex login 2>/dev/null'
t allow "$(printf "cat <<'E\"OF'\ncodex exec x\nE\"OF")"
t allow 'cat <<< "codex exec x"'
# ข้อมูล hook ผิดรูป
raw DENY '{bad json' 'JSON เสียต้องบล็อก'
raw DENY '{"tool_input":{"command":123}}' 'command ไม่ใช่ข้อความต้องบล็อก'
raw allow '{}' 'ไม่มีคำสั่งต้องอนุญาต'
raw DENY '{"tool_input":1}' 'tool_input ผิดชนิดต้องบล็อก'
raw DENY '[1,2]' 'JSON ไม่ใช่ object ต้องบล็อก'
raw DENY '{"tool_input":{"command":"codex exec \"x"}}' 'quote ไม่ปิดที่มี codex ต้องบล็อก'
echo "codex_guard: $((n-fail))/$n ผ่าน"
[ "$fail" -eq 0 ]
