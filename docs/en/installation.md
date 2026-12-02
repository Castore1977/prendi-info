# Installation Guide

## 1. Stand Station (Zero-Install — Any Device)

`Postazione_Stand_HTML/Prendi_Info_Stand.html` requires **no installation, no Python, and no Internet connection**:
- Download `Prendi_Info_Stand.html` from the [Latest Release](https://github.com/Castore1977/prendi-info/releases/latest) or copy it from the repository.
- Double-click it on Windows, Linux, macOS, Chromebook, Android tablet, or iPad (Chrome, Edge, Safari, or Firefox).

---

## 2. Central Database Server — Linux (Primary Platform)

### Prerequisites
- **Python 3.10+** (with `venv` and `pip`)

### Setup & Launch
```bash
git clone https://github.com/Castore1977/prendi-info.git
cd prendi-info
./install.sh
./avvia_centrale_v2.sh
```
The server starts in the background on `http://127.0.0.1:8003` (override port with `PORT=8010 ./avvia_centrale_v2.sh`) and opens your browser automatically.

To stop the server:
```bash
./Centrale_Database/ferma_centrale.sh
```

### Uninstall (Linux)
```bash
./uninstall.sh
```
Removes `.venv` and `__pycache__` without deleting your local JSON archives.

---

## 3. Central Database Server — Windows

- **With Python installed:** Double-click `AVVIA_CENTRALE_V2.bat` (or `Centrale_Database\avvia_centrale.bat`). To stop, double-click `Centrale_Database\ferma_centrale.bat`.
- **Without Python (Zero-Dependency Mode):** Open `Centrale_Database\static\index.html` directly in Chrome or Edge — the built-in client-side engine supports local file persistence and the same 4-tier deduplication logic.

---

## 4. macOS

```bash
git clone https://github.com/Castore1977/prendi-info.git
cd prendi-info
./install.sh
./avvia_centrale_v2.sh
```
