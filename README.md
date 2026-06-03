# Claude Limit UI

Floating window แสดง usage limits ของ Claude plan แบบ real-time — ลอยติดหน้าจอ always-on-top ไม่บัง workflow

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
[api]
poll_interval = 30   # ดึงข้อมูลทุก N วินาที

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
