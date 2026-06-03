pyinstaller --onefile --windowed `
  --name claude-limit-ui `
  --icon assets/icon.ico `
  --add-data "config.toml.example;." `
  --add-data "assets/icon.ico;assets" `
  --hidden-import pystray._win32 `
  --collect-all PIL `
  main.py
