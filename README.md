# File Transfer Tool

A single-file local network file transfer tool. Run it on one machine, open the URL on another device's browser, and transfer files at full LAN speed. No cloud, no accounts — everything stays on your network.

## Features

- **Drag & drop uploads** with per-file progress bars and speed display
- **Download & delete** files from the browser
- **Multi-file support** — upload multiple files at once
- **Handles large files** — up to 10 GB
- **Mobile-friendly** — responsive dark-themed UI works on phones
- **Filename collision handling** — duplicates get `(1)`, `(2)`, etc.
- **Cross-platform** — works on Windows and Mac
- **Zero config** — auto-detects your local IP and prints the URL

## Quick Start

```bash
pip install flask
python transfer.py
```

Then open the printed URL on your other device:

```
  ┌────────────────────────────────────────────┐
  │      File Transfer Server Running          │
  ├────────────────────────────────────────────┤
  │                                            │
  │  Open this URL on your other device:       │
  │    http://192.168.1.42:8080                │
  │                                            │
  └────────────────────────────────────────────┘
```

## Requirements

- Python 3.7+
- Flask (`pip install flask`)

That's it — no other dependencies.

## How It Works

1. Run `python transfer.py` on the machine you want to receive files on
2. Open the displayed URL on any other device connected to the same network
3. Drag & drop files or click to browse
4. Files are saved to `./received_files/` on the host machine

## License

MIT
