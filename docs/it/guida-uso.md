# Guida all'Uso

## Postazione Stand (`Prendi_Info_Stand.html`)

- **Modulo Contatto Completo:** Titolo, Nome, Cognome, Ospedale/Ente, Specializzazione, Città, Cellulare, Email, checkbox Prodotti personalizzabili, fasce orarie preferite e consenso Privacy GDPR obbligatorio.
- **Firma Digitale Touch / Stilo:** Acquisizione immediata su HTML5 Canvas con salvataggio in Base64 PNG.
- **Storage Offline-First e Copia Autoclonante HTML:**
  - Ogni contatto viene salvato all'istante nel `localStorage` del browser.
  - Cliccando su **"Salva Copia Autoclonante HTML"**, l'app rigenera l'intero file `Prendi_Info_Stand.html` incorporando tutti i contatti raccolti — pronto da inviare o copiare su chiavetta USB.
  - Su browser Chromium (Chrome/Edge) è possibile collegare un file `.json` locale tramite File System Access API per il salvataggio automatico diretto su disco.
- **Stampa A4 ed Esportazione JSON V2:** Stampa schede anagrafiche A4 con firma autografa oppure esporta file JSON V2 pronti per l'importazione nella Centrale Database.

---

## Centrale Database e Motore Anti-Doppioni a 4 Livelli

Durante l'importazione dei file JSON provenienti dagli stand, la Centrale Database applica 4 regole gerarchiche:

1. **Regola 1 — Stesso `id` (UUID):** match globale sull'identificativo univoco del contatto.
2. **Regola 2 — Stessa `email` (stesso evento):** confronto normalizzato (`strip().lower()`).
3. **Regola 3 — Stesso `cellulare` (stesso evento):** confronto sulle sole cifre con rimozione automatica dei prefissi italiani (`0039` / `39`).
4. **Regola 4 — Stesso `nome` + `cognome` (stesso evento):** normalizzazione degli spazi e confronto case-insensitive.

### Arricchimento Intelligente vs Salto
- **Saltato (Duplicato Bloccato):** se il record in arrivo è identico o più vecchio e non aggiunge informazioni nuove.
- **Aggiornato (Arricchito):** se il record in arrivo contiene campi mancanti (es. firma digitale, ospedale, note, prodotti, fasce orarie) o modifiche più recenti — l'ID originale viene mantenuto e i dati vengono fusi senza duplicare il contatto.

### Esportazioni Dati
- **CSV per Excel:** codifica UTF-8 BOM compatibile con Microsoft Excel, LibreOffice Calc e Google Fogli.
- **JSON Consolidato:** backup completo dell'archivio centrale.
- **Schede PDF:** generazione di schede singole o cumulative con firma autografa incorporata.
