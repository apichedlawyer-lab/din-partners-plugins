# ปลั๊กอิน Claude Code ของทีม DIN & PARTNERS

repo นี้เป็น plugin marketplace ชื่อ `din-partners` · มี plugin เดียวคือ `din-legal` (ระยะ 1 รุ่น 0.1.0)

**repo นี้เป็น public (2 ธ.ค. 2569):** ทุกไฟล์และทุก commit อ่านได้ทั่วไป · ห้าม commit ข้อมูลลูกความ รหัสแฟ้ม ชื่อบุคคล พาธส่วนตัว หรือ secret ทุกกรณี · สแกนก่อน commit ทุกครั้ง

## รุ่นนี้มีอะไร

| ส่วน | ใช้ทำอะไร |
|---|---|
| สกิล `team-rules` | กติกากลางของทีม: ระดับงาน ชั้นข้อมูล ช่องทางส่ง ChatGPT วงตรวจ ลำดับค้นกฎหมาย รุ่นโมเดล |
| สกิล `council` (`/council`) | ถามความเห็นที่สองจาก ChatGPT แบบเร็ว (ask · review · debate) |
| สกิล `cross-review` | วงตรวจข้ามค่ายเต็มรูป ก่อนส่งงานให้ทนาย |
| สกิล `legal-watch` | ตรวจว่ากฎหมายที่ใช้ยังเป็นฉบับใช้บังคับ และดูแล watchlist |
| `scripts/ask` | ส่งคำขอให้ ChatGPT ผ่าน Codex CLI พร้อมด่านนโยบายทีมและด่านตัวบท |
| `scripts/applygate` | เครื่องมือของด่านตรวจการปรับบทก่อนถึงทนาย |
| agent `fable51` `fable52` | ผู้เขียนและผู้ตรวจสาระกฎหมาย |
| hook `codex_guard` | บล็อกการเรียก `codex` ตรง ๆ ที่ข้ามด่าน |

ยังไม่มีในรุ่นนี้: `/legal` `/pleading` `/office` (ระยะ 2) · `/case` `/contract` `release-file` `ocr-dual` (ระยะ 3)

## นโยบายการส่งข้อมูล: strict

`scripts/ask` ไม่ส่งงานเมื่อพบชื่อบุคคลที่มีคำนำหน้า เลขบัตรประชาชน เบอร์โทร อีเมล เลขบัญชี เลขคดี หรือชื่อนิติบุคคลที่ลงท้าย "จำกัด" และไม่รับภาพ · ตัวสแกนจับไม่ได้ทุกแบบ ผู้ส่งต้องจัดชั้นข้อมูลเองทุกครั้งตามสกิล `team-rules` ข้อ 2

## ติดตั้ง (ทำครั้งเดียวต่อเครื่อง · macOS)

ต้องมีก่อน (ไม่ต้องมีบัญชี GitHub):
1. Claude Code (แอป Claude แท็บ Code หรือ CLI `claude`)
2. git (macOS: มากับ Command Line Tools · ถ้ายังไม่มีให้รัน `xcode-select --install`)
3. แอป ChatGPT และ login Codex ด้วยบัญชีของตนเอง:

```bash
/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex login
```

4. ตั้งให้ Claude Code ดึง plugin ผ่าน HTTPS (เครื่องที่ไม่มี SSH key ต้องตั้ง ไม่เช่นนั้นการติดตั้งและอัปเดตจากในแอปจะล้ม) โดยเพิ่มใน `~/.claude/settings.json`:

```json
{ "env": { "CLAUDE_CODE_PLUGIN_PREFER_HTTPS": "1" } }
```

ติดตั้ง (repo อยู่ในบัญชี `apichedlawyer-lab` · ถ้าย้ายไป Organization ของสำนักงานจะแจ้งคำสั่งใหม่):

```bash
claude plugin marketplace add apichedlawyer-lab/din-partners-plugins
```

```bash
claude plugin install din-legal@din-partners
```

ตรวจว่าโหลดแล้ว:

```bash
claude plugin details din-legal
```

## ค่าส่วนตัว (ไม่บังคับ)

ตั้งใน `~/.config/din-legal/council.conf` เช่น พาธ Codex ที่ต่างจากค่าเริ่มต้น (`CODEX_BIN=...`) หรือรุ่นโมเดล (`GPT_MODEL=...`) · ไฟล์นี้เปลี่ยนนโยบายการส่งข้อมูลไม่ได้ · log ของการส่ง ChatGPT อยู่ที่ `~/council-logs/`

## อัปเดต

```bash
claude plugin marketplace update din-partners
```

หรือเปิดอัปเดตอัตโนมัติ: ใน Claude Code พิมพ์ `/plugin` → Marketplaces → din-partners → เปิด auto-update

## ข้อจำกัดที่ทราบ

- ด่านใน `scripts/ask` และ hook ออกแบบมากันความผิดพลาดของ Claude และของผู้ใช้ ไม่ได้กันผู้ใช้เครื่องที่ตั้งใจหลบเลี่ยง (ผู้ใช้เปิด Terminal เรียก `codex` เองได้อยู่แล้ว) · การปฏิบัติตามกติกาทีมเป็นหน้าที่ของสมาชิก
- `scripts/ask` ต้องรันตรง (ไม่ผ่านคำสั่ง `bash scripts/ask`) เพราะใช้ privileged mode ของ bash กันฟังก์ชันจาก environment
- hook ไม่รองรับไวยากรณ์ `$'...'` และ heredoc ที่ไม่มีบรรทัดปิดในคำสั่งที่มีคำว่า codex จึงบล็อกไว้ก่อน · คำสั่งที่มี wrapper (เช่น `command echo codex`) ถูกบล็อกเกินโดยตั้งใจ
- ชุดทดสอบ: `bash tests/test_ask.sh` (ใช้ Codex จำลอง ไม่ส่งข้อมูลออก) · `bash tests/test_codex_guard.sh`
- ทดสอบแล้วบน macOS เท่านั้น · Windows ยังไม่ได้ทดสอบ (hook เรียก `python3`)
- บัญชี ChatGPT ของสมาชิกต้องใช้รุ่น `gpt-6.1-sol` ได้ ถ้าไม่ได้ให้ตั้ง `GPT_MODEL` ในค่าส่วนตัว
- บัญชี Claude ของสมาชิกต้องมีสิทธิ์ใช้รุ่น Fable 5.1 และ 5.2 สำหรับ agent `fable51` `fable52`
- T-LEX และ SLegalTools ไม่อยู่ใน plugin · สมาชิกที่ไม่มีให้ค้นจากแหล่งทางการโดยตรง
