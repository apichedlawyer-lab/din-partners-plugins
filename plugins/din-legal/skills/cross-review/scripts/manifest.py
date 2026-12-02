#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""manifest.py — บัญชีไฟล์ที่ส่งตรวจ: ชื่อ · จำนวนบรรทัด · จำนวนตัวอักษร · บรรทัดยาวสุด · SHA-256 เพื่อให้ผลตรวจผูกกับฉบับที่ส่ง"""
import hashlib, os, sys
print("| ไฟล์ | บรรทัด | ตัวอักษร | บรรทัดยาวสุด | SHA-256 |")
print("|---|---|---|---|---|")
code = 0
for p in sys.argv[1:]:
    try:
        raw = open(p, "rb").read()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"| {os.path.basename(p)} | อ่านไม่ได้: {e} | | | |")
        code = 1
        continue
    lines = text.split("\n")
    print(f"| {os.path.basename(p)} | {len(lines)} | {len(text)} | {max(map(len, lines))} | {hashlib.sha256(raw).hexdigest()} |")
print("ถ้าเนื้อหาที่ได้รับสั้นกว่าบัญชีนี้ ให้แจ้งว่าไฟล์ถูกตัด อย่าสรุปว่าไฟล์จริงขาด")
sys.exit(code)
