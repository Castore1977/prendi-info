# User Guide

## Stand Station (`Prendi_Info_Stand.html`)

- **Complete Contact Form:** Title, First Name, Last Name, Hospital/Institution, Specialization, City, Mobile Phone, Email, custom Product checkboxes, preferred contact time slots, and mandatory GDPR Privacy consent.
- **Touch / Stylus Signature Pad:** HTML5 Canvas signature capture stored as Base64 PNG.
- **Offline-First Storage & Self-Cloning HTML:**
  - Every saved contact is immediately persisted to browser `localStorage`.
  - Clicking **"Salva Copia Autoclonante HTML"** regenerates the entire `Prendi_Info_Stand.html` file with all collected contacts embedded inside it — ready to copy to USB or email and reopen anywhere.
  - On Chromium browsers (Chrome/Edge), you can also link a local `.json` file via the File System Access API for automatic live saving.
- **A4 Print & JSON V2 Export:** Print clean A4 contact sheets with signature or export JSON V2 files with event metadata for import into the Central Database.

---

## Central Database & 4-Tier Anti-Duplicate Engine

When importing one or more JSON files exported from booth stations, the Central Database runs a 4-level hierarchical deduplication check:

1. **Rule 1 — Same `id` (UUID):** Global match on the contact's unique identifier.
2. **Rule 2 — Same `email` (same event):** Case-insensitive trimmed comparison.
3. **Rule 3 — Same `cellulare` (same event):** Digit-only comparison with automatic stripping of Italian country prefixes (`0039` / `39`).
4. **Rule 4 — Same `nome` + `cognome` (same event):** Whitespace-collapsed, case-insensitive comparison.

### Smart Merge vs Skip
- **Skipped (Duplicate Blocked):** If the incoming contact is identical or older and adds no new information.
- **Updated (Enriched):** If the incoming record adds previously missing fields (e.g., signature, hospital, notes, products, time slots) or newer updates — the original ID is preserved and data is merged cleanly.

### Data Exports
- **Excel CSV:** UTF-8 BOM encoded for direct opening in Microsoft Excel, LibreOffice Calc, and Google Sheets.
- **Consolidated JSON:** Full backup of the central archive.
- **PDF Sheets:** Individual or batch PDF contact forms including embedded handwritten signatures.
