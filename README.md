# Prendi_info V2

> **Languages:** **English** | [Italiano](README.it.md)

A **100% offline, privacy-first** contact collection and central deduplication suite designed for medical congresses, trade shows, and exhibition booths.

Built with two completely decoupled components:
1. **Stand Station (`Postazione_Stand_HTML/Prendi_Info_Stand.html`)** — a single, zero-install, self-cloning HTML5 web app that runs offline on any PC, tablet, iPad, or Chromebook with touch/stylus signature capture and GDPR consent.
2. **Central Database (`Centrale_Database/`)** — a local FastAPI/Python server (port `8003`, with zero-dependency browser standalone fallback) featuring a **4-tier hierarchical deduplication & smart enrichment engine**, interactive duplicate reports, and CSV/JSON/PDF exports with embedded signatures.

---

## Quick Downloads (Latest Release)

- **Stand Station App (Single HTML File — 1-Click):** [Prendi_Info_Stand.html](https://github.com/Castore1977/prendi-info/releases/latest/download/Prendi_Info_Stand.html)
- **English Manual (PDF):** [Manual_EN.pdf](https://github.com/Castore1977/prendi-info/releases/latest/download/Manual_EN.pdf)
- **Manuale Italiano (PDF):** [Manuale_IT.pdf](https://github.com/Castore1977/prendi-info/releases/latest/download/Manuale_IT.pdf)
- **Full Source Archive:** [All Releases](https://github.com/Castore1977/prendi-info/releases/latest)

---

## Features

- **Zero-Install Stand Station (Single HTML File):** Works completely offline with no external CDN/scripts, HTML5 Canvas touch/stylus signature pad, GDPR privacy checkbox, File System Access API auto-sync, A4 print view, and **Self-Cloning HTML** backup.
- **4-Tier Anti-Duplicate & Enrichment Engine:** Automatically detects matches by UUID, normalized email, Italian phone number (stripping `+39`/`0039`), or full name within the same event — skipping identical duplicates and smartly merging new fields/signatures.
- **Visual Import Report:** Shows summary badges (New, Enriched, Skipped, Total) and a detailed per-contact match table.
- **Ready-to-Use Exports:** Excel-friendly UTF-8 BOM CSV, consolidated JSON archive, and individual/batch PDF sheets with embedded handwritten signatures.

---

## Quick Start (Linux)

```bash
git clone https://github.com/Castore1977/prendi-info.git
cd prendi-info
./install.sh

# Launch the Central Database server (http://127.0.0.1:8003)
./avvia_centrale_v2.sh

# Stop the Central Database server
./Centrale_Database/ferma_centrale.sh
```

For booth/stand devices, simply copy and open [`Postazione_Stand_HTML/Prendi_Info_Stand.html`](Postazione_Stand_HTML/Prendi_Info_Stand.html) in any modern browser.

---

## Documentation

- [Installation Guide (Linux, Windows, macOS & Tablets)](docs/en/installation.md)
- [User Guide & Deduplication Rules](docs/en/user-guide.md)

---

## Running Tests

```bash
.venv/bin/pytest -v
```

---

## License

Licensed under the [GNU General Public License v3.0 or later](LICENSE).
