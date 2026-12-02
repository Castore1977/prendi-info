# Guida all'Installazione

## 1. Postazione Stand (Zero-Install — Qualsiasi Dispositivo)

`Postazione_Stand_HTML/Prendi_Info_Stand.html` non richiede **alcuna installazione, né Python, né connessione Internet**:
- Scarica `Prendi_Info_Stand.html` dall'[Ultima Release](https://github.com/Castore1977/prendi-info/releases/latest) oppure copialo dal repository.
- Aprilo con un doppio clic su Windows, Linux, macOS, Chromebook, tablet Android o iPad (Chrome, Edge, Safari o Firefox).

---

## 2. Server Centrale Database — Linux (Piattaforma Principale)

### Prerequisiti
- **Python 3.10+** (con `venv` e `pip`)

### Installazione e Avvio
```bash
git clone https://github.com/Castore1977/prendi-info.git
cd prendi-info
./install.sh
./avvia_centrale_v2.sh
```
Il server si avvia in background su `http://127.0.0.1:8003` (porta configurabile con `PORT=8010 ./avvia_centrale_v2.sh`) e apre automaticamente il browser.

Per fermare il server:
```bash
./Centrale_Database/ferma_centrale.sh
```

### Disinstallazione (Linux)
```bash
./uninstall.sh
```
Rimuove `.venv` e `__pycache__` senza eliminare gli archivi JSON locali.

---

## 3. Server Centrale Database — Windows

- **Con Python installato:** Fai doppio clic su `AVVIA_CENTRALE_V2.bat` (oppure `Centrale_Database\avvia_centrale.bat`). Per arrestare, fai doppio clic su `Centrale_Database\ferma_centrale.bat`.
- **Senza Python (Modalità Standalone):** Apri direttamente `Centrale_Database\static\index.html` in Chrome o Edge — il motore client-side integrato supporta il salvataggio su file locale e la stessa logica anti-doppioni a 4 livelli.

---

## 4. macOS

```bash
git clone https://github.com/Castore1977/prendi-info.git
cd prendi-info
./install.sh
./avvia_centrale_v2.sh
```
