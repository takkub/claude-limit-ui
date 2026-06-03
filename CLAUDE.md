# Claude Limit UI — CLAUDE.md

## Overview & Goals

โปรแกรม Python สำหรับ Windows ที่แสดงสถานะ usage limits ของ Claude plan แบบ floating window ติดหน้าจอ ดึงข้อมูลจาก internal API แสดงผล real-time และอยู่บน top-of-all-windows เสมอ

**Goals:**
- แสดง usage limits (tokens used / remaining / reset time) แบบ compact
- ลอยอยู่บน desktop ไม่บัง workflow
- อัปเดตอัตโนมัติตาม polling interval
- เปิด/ปิด/ย้ายได้ง่าย (drag, minimize to tray)

---

## Tech Stack

| Layer | Choice | Notes |
|---|---|---|
| Language | Python 3.11+ | |
| GUI | `tkinter` หรือ `PyQt6` | ถ้าต้องการ modern look ให้ใช้ PyQt6 |
| HTTP client | `httpx` (async) | รองรับ timeout + retry |
| Tray icon | `pystray` | minimize to system tray |
| Packaging | `PyInstaller` | single `.exe` สำหรับ distribute |
| Config | `tomllib` / `tomli` | `config.toml` ใน user data dir |

Python version: **3.11+** (ใช้ `tomllib` built-in, `match` statement)

---

## Project Structure

```
claude-limit-ui/
├── main.py                  # entry point
├── app/
│   ├── window.py            # floating window widget
│   ├── tray.py              # system tray logic
│   ├── api_client.py        # HTTP calls to usage API
│   ├── poller.py            # background polling loop
│   └── config.py            # load/save config.toml
├── assets/
│   └── icon.ico             # tray + window icon
├── config.toml.example      # template config
├── requirements.txt
└── build.ps1                # PyInstaller build script
```

---

## API Contract

API endpoint ที่ใช้ดึงข้อมูลต้องตอบ JSON ในรูป:

```json
{
  "plan": "Max",
  "used": 42000,
  "limit": 100000,
  "unit": "tokens",
  "reset_at": "2026-06-04T00:00:00Z",
  "status": "ok"
}
```

- `api_client.py` ห่อ endpoint URL + API key ไว้ที่เดียว
- ทุก call ต้องมี timeout `(connect=5, read=10)` วินาที
- error → แสดง fallback state ใน window ไม่ crash

---

## Coding Conventions

- **Type hints ทุก function signature** — `def fetch() -> UsageData | None`
- **Dataclass สำหรับ domain object** — `@dataclass class UsageData`
- **ห้าม hardcode** URL / key ใน code — อ่านจาก `config.toml` เสมอ
- **Async polling** ใช้ `threading.Timer` หรือ `asyncio` loop แยก thread — ห้าม block GUI thread
- ไม่มี global state นอกจาก singleton `AppConfig`
- ชื่อตัวแปร: `snake_case`; ชื่อ class: `PascalCase`
- ไม่เขียน comment บอกว่าโค้ดทำอะไร — ตั้งชื่อให้ชัด

---

## Config (`config.toml`)

```toml
[api]
url = "http://localhost:8080/usage"
key = ""          # ใส่ API key ถ้าต้องการ
poll_interval = 30  # วินาที

[window]
x = 100
y = 100
opacity = 0.92
always_on_top = true
theme = "dark"     # "dark" | "light"
```

config file เก็บที่ `%APPDATA%\claude-limit-ui\config.toml` — ถ้าไม่มีให้ copy จาก `config.toml.example`

---

## Window Behavior

- **Always on top** — `wm_attributes("-topmost", True)` หรือ `setWindowFlags(Qt.WindowStaysOnTopHint)`
- **Frameless** + draggable via mouse press/drag event
- **Double-click** → toggle expand/collapse detail
- **Right-click** → context menu (Settings / Reload / Quit)
- **Minimize** → goes to system tray (ไม่ taskbar)
- Window position บันทึกลง config อัตโนมัติเมื่อ drag เสร็จ

---

## Build & Distribute

```powershell
# build single exe
.\build.ps1
# output: dist\claude-limit-ui.exe
```

`build.ps1`:
```powershell
pyinstaller --onefile --windowed --icon assets/icon.ico `
  --add-data "config.toml.example;." main.py
```

ไม่ต้อง install Python บนเครื่อง user — `.exe` standalone

---

## Constraints / ห้าม

- **ห้าม store API key ใน code หรือ git** — ใช้ `config.toml` ที่อยู่นอก repo
- **ห้าม block GUI thread** ด้วย I/O หรือ sleep
- **ห้ามใช้ requests (sync)** ถ้าเลือก async pattern — ใช้ `httpx` ตลอด
- **ห้าม crash เงียบๆ** — error ทุกอย่าง log ไปที่ `%APPDATA%\claude-limit-ui\app.log`
- **ห้าม auto-start on Windows boot** โดยไม่มี opt-in setting
- ไม่ทำ installer ซับซ้อน — single `.exe` + `config.toml` พอ

---

## Key Architectural Decisions

| Decision | Rationale |
|---|---|
| Polling แทน WebSocket | API ฝั่ง server อาจไม่รองรับ WS; polling ง่ายกว่า control |
| `pystray` tray | มาตรฐาน Python Windows tray, เบา ไม่ต้อง Qt overhead |
| Config ที่ `%APPDATA%` | หลีกเลี่ยง UAC issue, ไม่ปนกับ repo |
| Single `.exe` | ไม่มี dependency hell บน Windows ของ user |
| Frameless window | ดู clean บน desktop ไม่เกะกะ title bar |

---

## Development Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

`requirements.txt` ขั้นต่ำ:
```
httpx>=0.27
pystray>=0.19
Pillow>=10          # pystray dependency
PyQt6>=6.7          # หรือ tkinter (built-in)
pyinstaller>=6.0
```