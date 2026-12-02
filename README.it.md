# Prendi_info V2

> **Lingue:** [English](README.md) | **Italiano**

Suite **100% offline e orientata alla privacy** per la raccolta contatti medici e il consolidamento anti-doppioni durante congressi, convegni e stand fieristici.

Composta da due moduli completamente indipendenti e disaccoppiati:
1. **Postazione Stand (`Postazione_Stand_HTML/Prendi_Info_Stand.html`)** — applicazione web HTML5 autoconsistente in un **singolo file** a zero installazioni, funzionante offline su qualsiasi PC, tablet, iPad o Chromebook con firma grafometrica touch/stilo e consenso GDPR.
2. **Centrale Database (`Centrale_Database/`)** — server locale FastAPI/Python (porta `8003`, con modalità client-side standalone senza Python) dotato di **motore anti-doppioni a 4 livelli con arricchimento intelligente**, report grafico interattivo ed esportazioni CSV/JSON/PDF con firme autografe.

---

## Download Rapidi (Ultima Release)

- **App Postazione Stand (File HTML Singolo — 1 Clic):** [Prendi_Info_Stand.html](https://github.com/Castore1977/prendi-info/releases/latest/download/Prendi_Info_Stand.html)
- **Manuale Italiano (PDF):** [Manuale_IT.pdf](https://github.com/Castore1977/prendi-info/releases/latest/download/Manuale_IT.pdf)
- **English Manual (PDF):** [Manual_EN.pdf](https://github.com/Castore1977/prendi-info/releases/latest/download/Manual_EN.pdf)
- **Archivio Sorgenti Completo:** [Tutte le Release](https://github.com/Castore1977/prendi-info/releases/latest)

---

## Funzionalità Principali

- **Postazione Stand Zero-Install (Singolo File HTML):** Funziona 100% offline senza CDN o librerie esterne, con pad firma HTML5 Canvas touch/stilo, checkbox GDPR, auto-sync su file locale (File System Access API), stampa scheda A4 e **Copia Autoclonante HTML**.
- **Motore Anti-Doppioni a 4 Livelli & Arricchimento:** Rileva corrispondenze per UUID, email normalizzata, cellulare (gestendo prefissi `+39`/`0039`) o nome + cognome nello stesso evento, saltando i doppioni identici e fondendo automaticamente nuovi campi o firme.
- **Report Grafico d'Importazione:** Badge riepilogativi (Nuovi, Aggiornati, Saltati, Totale) e tabella analitica con il motivo esatto di ogni match.
- **Esportazioni Pronte all'Uso:** CSV per Excel (UTF-8 BOM), JSON consolidato e schede PDF singole o cumulative con firma autografa incorporata.

---

## Avvio Rapido (Linux)

```bash
git clone https://github.com/Castore1977/prendi-info.git
cd prendi-info
./install.sh

# Avvia il server Centrale Database (http://127.0.0.1:8003)
./avvia_centrale_v2.sh

# Ferma il server Centrale Database
./Centrale_Database/ferma_centrale.sh
```

Per i PC o tablet dello stand, è sufficiente copiare e aprire [`Postazione_Stand_HTML/Prendi_Info_Stand.html`](Postazione_Stand_HTML/Prendi_Info_Stand.html) in qualsiasi browser moderno.

---

## Documentazione

- [Guida all'Installazione (Linux, Windows, macOS e Tablet)](docs/it/installazione.md)
- [Guida all'Uso e Motore Anti-Doppioni](docs/it/guida-uso.md)

---

## Esecuzione dei Test

```bash
.venv/bin/pytest -v
```

---

## Licenza

Rilasciato sotto licenza [GNU General Public License v3.0 o successiva](LICENSE).
