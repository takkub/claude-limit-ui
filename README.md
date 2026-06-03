# Claude Limit UI

Floating window แสดง usage limits ของ Claude plan แบบ real-time — ลอยติดหน้าจอ always-on-top ไม่บัง workflow

---

## ⚠️ ก่อนใช้ — ต้องมี Claude Code

แอปนี้**ไม่ได้ใช้ API key** — อ่าน OAuth token จาก `~/.claude/.credentials.json` (ไฟล์ที่ Claude Code สร้างไว้เมื่อ login) แล้วดึง usage limit ของบัญชีคุณเองโดยตรง

- **ต้องติดตั้ง [Claude Code](https://docs.anthropic.com/en/docs/claude-code/getting-started) + login ก่อน** ไม่งั้นแอปจะขึ้น `— offline —` ไม่มีข้อมูล
- ไม่ต้องตั้ง API key เอง ไม่ต้องแก้ config — แค่ login Claude Code ไว้ก็พอ
- แอปส่ง request ไปที่ `api.anthropic.com` เท่านั้น (endpoint เดียวกับ Claude CLI) ไม่มีการส่ง token ออกไปที่อื่น

---

## 📥 ดาวน์โหลด (สำหรับคนทั่วไปที่ไม่ได้ build เอง)

1. โหลด `claude-limit-ui.exe` จากหน้า **[Releases](../../releases)** ของ repo
2. **Windows SmartScreen อาจเตือน** `Windows protected your PC / Unknown publisher` (เพราะ exe ไม่ได้ sign) → กด **More info → Run anyway** เพื่อรัน
   - ปลอดภัย — เป็น open-source ดูโค้ดได้ทั้งหมดใน repo นี้
3. วางไฟล์ที่ไหนก็ได้ ดับเบิลคลิกเปิดได้เลย
   - config และ log สร้างอัตโนมัติที่ `%APPDATA%\claude-limit-ui\`

---

## ติดตั้ง & รัน

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

### macOS (Terminal)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

---

## วิธีใช้งาน

| การกระทำ | ผล |
|---|---|
| **Drag** window | ย้ายตำแหน่ง (บันทึกอัตโนมัติ) |
| **Double-click** | กาง / ยุบ รายละเอียด |
| **Right-click** | เมนู Settings / Reload / Quit |
| **Minimize** | เข้า system tray (ไม่หายจาก taskbar จริงๆ) |
| **Spinbox** บน header | ปรับ poll interval (วินาที) — แก้แล้ว re-poll ทันที |
| แถบ **countdown** | บอกว่าอีกนานแค่ไหน limit จะรีเซต เช่น `in 2h 15m` |

---

## Config

ไฟล์ตั้งค่าอยู่ที่:

- **Windows:** `%APPDATA%\claude-limit-ui\config.toml`
- **macOS:** `~/Library/Application Support/claude-limit-ui/config.toml`

ครั้งแรกที่รัน โปรแกรมจะ copy จาก `config.toml.example` ให้อัตโนมัติ

Log ไฟล์อยู่โฟลเดอร์เดียวกัน: `app.log`

ตัวอย่างค่าที่ปรับได้:

```toml
[poll]
interval = 120   # ดึงข้อมูลทุก N วินาที (default 120)

[window]
opacity = 0.92
theme = "dark"       # "dark" หรือ "light"
```

---

## Build เป็น .exe / .app

### Windows

```powershell
.\build.ps1
# ได้ไฟล์: dist\claude-limit-ui.exe
```

### macOS

```bash
chmod +x build.sh
./build.sh
# ได้ไฟล์: dist/claude-limit-ui
```

ไม่ต้องติดตั้ง Python บนเครื่อง user — ไฟล์ที่ได้ standalone

---

## ⚠️ Disclaimer

- เครื่องมือนี้เป็น **unofficial tool** ไม่มีส่วนเกี่ยวข้องและไม่ได้รับการรับรองจาก Anthropic แต่อย่างใด
- สร้างขึ้นเพื่อ **ใช้งานส่วนตัว** เท่านั้น — ไว้ติดตาม usage limit ของบัญชีตัวเอง ไม่มีวัตถุประสงค์เชิงพาณิชย์ และไม่ได้แข่งขันกับผลิตภัณฑ์ใดทั้งสิ้น
- แอปดึงข้อมูลผ่าน OAuth token ของผู้ใช้เอง (จาก Claude Code ที่ login ไว้) เพื่อดูข้อมูลของบัญชีตนเอง — อาจขัดต่อ Anthropic Terms of Service
- **ใช้ด้วยความเสี่ยงของผู้ใช้เอง** (use at your own risk)
- "Claude" และ "Anthropic" เป็นเครื่องหมายการค้าของเจ้าของเครื่องหมายนั้นๆ

---

## 🤖 สร้างด้วย Claude

โปรเจกต์นี้ถูกออกแบบและพัฒนาโดยใช้ Claude (AI ของ Anthropic) ช่วย generate โค้ดและวางสถาปัตยกรรมทั้งหมด
