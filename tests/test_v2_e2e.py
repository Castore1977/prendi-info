from __future__ import annotations
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from uuid import uuid4

import pytest

# Percorsi principali V2
PROJECT_ROOT = Path(__file__).resolve().parents[1]
V2_DIR = PROJECT_ROOT
STAND_HTML_PATH = V2_DIR / "Postazione_Stand_HTML" / "Prendi_Info_Stand.html"
CENTRALE_DIR = V2_DIR / "Centrale_Database"
STATIC_DIR = CENTRALE_DIR / "static"

if str(CENTRALE_DIR) not in sys.path:
    sys.path.insert(0, str(CENTRALE_DIR))

import db as v2_db
import main as v2_main


# ===========================================================================
# 1. VERIFICA STRUTTURALE E FUNZIONALE DI Prendi_Info_Stand.html
# ===========================================================================

class TestStandHtmlV2:
    def test_file_exists_non_empty_valid_utf8(self):
        assert STAND_HTML_PATH.exists(), f"File non trovato: {STAND_HTML_PATH}"
        assert STAND_HTML_PATH.is_file()
        content_bytes = STAND_HTML_PATH.read_bytes()
        assert len(content_bytes) > 10_000, "Il file HTML dello stand è troppo piccolo o vuoto"
        content_text = content_bytes.decode("utf-8")
        assert "<!DOCTYPE html>" in content_text
        assert "<html" in content_text and "</html>" in content_text

    def test_zero_external_dependencies(self):
        html = STAND_HTML_PATH.read_text(encoding="utf-8")
        # Nessun <script src="http..."> o <link rel="stylesheet" href="http...">
        external_scripts = re.findall(r'<script[^>]+src=["\']https?://[^"\']+["\']', html, flags=re.IGNORECASE)
        external_links = re.findall(r'<link[^>]+href=["\']https?://[^"\']+["\']', html, flags=re.IGNORECASE)
        external_imports = re.findall(r'@import\s+url\(["\']?https?://', html, flags=re.IGNORECASE)
        assert external_scripts == [], f"Trovati script esterni: {external_scripts}"
        assert external_links == [], f"Trovati stylesheet esterni: {external_links}"
        assert external_imports == [], f"Trovati @import CSS esterni: {external_imports}"

    def test_embedded_config_valid_json_and_keys(self):
        html = STAND_HTML_PATH.read_text(encoding="utf-8")
        m = re.search(
            r'<script\s+id=["\']embedded-config["\']\s+type=["\']application/json["\']\s*>(.*?)</script>',
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        assert m is not None, "Blocco <script id='embedded-config' type='application/json'> mancante"
        cfg_raw = m.group(1).strip()
        cfg = json.loads(cfg_raw)
        assert isinstance(cfg, dict)
        for required_key in ("evento", "postazione_default", "prodotti_interesse", "informativa_privacy"):
            assert required_key in cfg, f"Chiave '{required_key}' mancante in embedded-config"
        assert isinstance(cfg["evento"], dict)
        assert "nome" in cfg["evento"]
        assert isinstance(cfg["prodotti_interesse"], list) and len(cfg["prodotti_interesse"]) > 0

    def test_key_v1_fields_and_v2_features_present(self):
        html = STAND_HTML_PATH.read_text(encoding="utf-8")

        # Campi dati V1 obbligatori
        required_fields = [
            "titolo",
            "nome",
            "cognome",
            "ospedale",
            "specializzazione",
            "citta",
            "cellulare",
            "email",
            "prodotti_interesse",
            "orari_contatto",
            "note",
            "postazione",
            "privacy_accettata",
            "firma_base64",
        ]
        for field in required_fields:
            assert field in html, f"Campo '{field}' non trovato in Prendi_Info_Stand.html"

        # Griglia 7 giorni x 4 fasce (m1, m2, p1, p2) + toggle giornata
        for day in ("Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"):
            assert day in html, f"Giorno '{day}' mancante nella griglia orari"
        for slot in ("m1", "m2", "p1", "p2"):
            assert f"'{slot}'" in html or f'"{slot}"' in html, f"Fascia '{slot}' mancante"
        assert "day-header" in html

        # Canvas firma con Pointer Events
        for ev in ("pointerdown", "pointermove", "pointerup"):
            assert ev in html, f"Pointer event '{ev}' mancante per il canvas della firma"

        # Persistenza su file fisico, bozza temporanea e avviso chiusura senza salvataggio
        assert "db.transaction" not in html, "db.transaction non deve essere usato (causa crash su iPhone/iOS)"
        assert "indexedDB" not in html, "I contatti non devono essere salvati in IndexedDB ma su file fisico"
        for api_token in (
            "STORAGE_DRAFT_KEY",
            "unsaved-banner",
            "beforeunload",
            "Campi obbligatori mancanti:",
            "showOpenFilePicker",
            "showSaveFilePicker",
            "navigator.share",
            "versione_export",
        ):
            assert api_token in html, f"Token persistenza/export '{api_token}' mancante"

        # Self-cloning HTML
        assert "embedded-config" in html
        assert "exportPreconfiguredHtml" in html

        # Stampa A4 (modulo bianco e scheda compilata)
        for print_token in ("@media print", "@page", "A4", "printBlankFormA4", "printRecordA4"):
            assert print_token in html, f"Token stampa '{print_token}' mancante"

    def test_javascript_syntax_with_node_check(self, tmp_path):
        node_bin = shutil.which("node")
        if not node_bin:
            pytest.skip("node non disponibile nel sistema")

        html = STAND_HTML_PATH.read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?:\s+[^>]*)?>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE)
        # L'ultimo blocco <script> è il codice applicativo JS
        js_blocks = [s for s in scripts if "function" in s or "document.addEventListener" in s]
        assert len(js_blocks) >= 1, "Nessun blocco JavaScript applicativo trovato nell'HTML"

        for idx, js_code in enumerate(js_blocks):
            js_file = tmp_path / f"extracted_{idx}.js"
            js_file.write_text(js_code, encoding="utf-8")
            proc = subprocess.run(
                [node_bin, "--check", str(js_file)],
                capture_output=True,
                text=True,
                timeout=10,
            )
            assert proc.returncode == 0, f"Errore sintassi JS in Prendi_Info_Stand.html: {proc.stderr}"


# ===========================================================================
# 2. TEST V2/Centrale_Database/db.py (CON FIXTURE tmp_path ISOLATA)
# ===========================================================================

@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """Isola completamente db.py e main.py su directory temporanea (zero impatti sui file reali)."""
    base_dir = tmp_path / "centrale"
    data_dir = base_dir / "data"
    base_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    root_json = base_dir / "archivio_centrale.json"
    data_json = data_dir / "archivio_centrale.json"
    sqlite_db = data_dir / "archivio_centrale.db"

    monkeypatch.setattr(v2_db, "BASE_DIR", str(base_dir))
    monkeypatch.setattr(v2_db, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(v2_db, "ROOT_JSON_DB_FILE", str(root_json))
    monkeypatch.setattr(v2_db, "DATA_JSON_DB_FILE", str(data_json))
    monkeypatch.setattr(v2_db, "DB_FILE", str(sqlite_db))

    v2_db.init_db()
    return {
        "base_dir": base_dir,
        "data_dir": data_dir,
        "root_json": root_json,
        "data_json": data_json,
        "sqlite_db": sqlite_db,
    }


class TestCentraleDbDeduplicationV2:
    def test_import_v2_standalone_format_and_preserve_all_fields(self, isolated_db):
        rec_id = str(uuid4())
        payload = {
            "evento": {
                "nome": "Congresso Cardiologia 2026",
                "data_inizio": "2026-05-10",
                "data_fine": "2026-05-12",
                "luogo": "Milano",
            },
            "versione_export": "2.0",
            "data_export": "2026-05-10 11:00:00",
            "records": [
                {
                    "id": rec_id,
                    "titolo": "Dott.ssa",
                    "nome": "Giulia",
                    "cognome": "Bianchi",
                    "ospedale": "Ospedale Niguarda",
                    "specializzazione": "Cardiologia",
                    "citta": "Milano",
                    "cellulare": "+39 333 9876543",
                    "email": "giulia.bianchi@ospedale.it",
                    "prodotti_interesse": ["CardioPlus 50mg", "NeuroVasc Retard"],
                    "orari_contatto": ["Lunedì_m1", "Mercoledì_p2"],
                    "note": "Richiede documentazione clinica",
                    "postazione": "Stand A",
                    "privacy_accettata": True,
                    "data_ora_inserimento": "2026-05-10 10:30:00",
                    "firma_base64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
                    "evento_nome": "Congresso Cardiologia 2026",
                    "evento_luogo": "Milano",
                }
            ],
        }

        res = v2_db.import_json_batch(payload)
        assert res["nuovi"] == 1
        assert res["aggiornati"] == 0
        assert res["duplicati_saltati"] == 0
        assert res["totale_archivio"] == 1
        assert res["dettaglio_duplicati"] == []

        saved = v2_db.get_medico_by_id(rec_id)
        assert saved is not None
        assert saved["titolo"] == "Dott.ssa"
        assert saved["nome"] == "Giulia"
        assert saved["cognome"] == "Bianchi"
        assert saved["prodotti_interesse"] == ["CardioPlus 50mg", "NeuroVasc Retard"]
        assert saved["orari_contatto"] == ["Lunedì_m1", "Mercoledì_p2"]
        assert saved["firma_base64"].startswith("data:image/png;base64,")

    def test_dedup_by_uuid(self, isolated_db):
        shared_id = str(uuid4())
        p1 = {
            "evento": {"nome": "Evento 1", "luogo": "Roma"},
            "records": [
                {
                    "id": shared_id,
                    "nome": "Mario",
                    "cognome": "Rossi",
                    "email": "mario@ospedale.it",
                    "cellulare": "3331112223",
                    "data_ora_inserimento": "2026-05-10 10:00:00",
                }
            ],
        }
        v2_db.import_json_batch(p1)

        res2 = v2_db.import_json_batch(p1)
        assert res2["nuovi"] == 0
        assert res2["aggiornati"] == 0
        assert res2["duplicati_saltati"] == 1
        assert len(res2["dettaglio_duplicati"]) == 1
        assert res2["dettaglio_duplicati"][0]["azione"] == "saltato"
        assert "Stesso ID" in res2["dettaglio_duplicati"][0]["motivo"]

    def test_dedup_by_normalized_email_same_event(self, isolated_db):
        p1 = {
            "evento": {"nome": "Congresso Milano", "luogo": "Milano"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Mario",
                    "cognome": "Rossi",
                    "email": "Mario.Rossi@Ospedale.IT ",
                    "cellulare": "3331111111",
                }
            ],
        }
        p2 = {
            "evento": {"nome": "Congresso Milano", "luogo": "Milano"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Mario",
                    "cognome": "Rossi",
                    "email": "  mario.rossi@ospedale.it",
                    "cellulare": "3331111111",
                }
            ],
        }
        v2_db.import_json_batch(p1)
        res2 = v2_db.import_json_batch(p2)
        assert res2["nuovi"] == 0
        assert res2["duplicati_saltati"] == 1
        assert res2["totale_archivio"] == 1
        assert "email" in res2["dettaglio_duplicati"][0]["motivo"].lower()

    def test_dedup_by_normalized_phone_same_event(self, isolated_db):
        p1 = {
            "evento": {"nome": "Congresso Roma", "luogo": "Roma"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Luca",
                    "cognome": "Verdi",
                    "email": "",
                    "cellulare": "+39 333 123 4567",
                }
            ],
        }
        p2 = {
            "evento": {"nome": "Congresso Roma", "luogo": "Roma"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Luca",
                    "cognome": "Verdi",
                    "email": "",
                    "cellulare": "3331234567",
                }
            ],
        }
        p3 = {
            "evento": {"nome": "Congresso Roma", "luogo": "Roma"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Luca",
                    "cognome": "Verdi",
                    "email": "",
                    "cellulare": "0039 333-1234567",
                }
            ],
        }
        v2_db.import_json_batch(p1)
        res2 = v2_db.import_json_batch(p2)
        res3 = v2_db.import_json_batch(p3)
        assert res2["nuovi"] == 0 and res2["duplicati"] == 1
        assert res3["nuovi"] == 0 and res3["duplicati"] == 1
        assert v2_db.get_stats()["totale_medici"] == 1
        assert "cellulare" in res2["dettaglio_duplicati"][0]["motivo"].lower()

    def test_dedup_by_normalized_nome_cognome_same_event(self, isolated_db):
        p1 = {
            "evento": {"nome": "Simposio Torino", "luogo": "Torino"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "  Mario  ",
                    "cognome": "Rossi",
                    "email": "",
                    "cellulare": "",
                }
            ],
        }
        p2 = {
            "evento": {"nome": "Simposio Torino", "luogo": "Torino"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "mario",
                    "cognome": "  rossi ",
                    "email": "",
                    "cellulare": "",
                }
            ],
        }
        v2_db.import_json_batch(p1)
        res2 = v2_db.import_json_batch(p2)
        assert res2["nuovi"] == 0
        assert res2["duplicati"] == 1
        assert res2["totale_archivio"] == 1
        assert "nome e cognome" in res2["dettaglio_duplicati"][0]["motivo"].lower()

    def test_same_doctor_different_events_is_not_duplicate(self, isolated_db):
        p_ev1 = {
            "evento": {"nome": "Congresso Primavera 2026", "luogo": "Milano"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Mario",
                    "cognome": "Rossi",
                    "email": "mario.rossi@ospedale.it",
                    "cellulare": "+39 333 1234567",
                }
            ],
        }
        p_ev2 = {
            "evento": {"nome": "Congresso Autunno 2026", "luogo": "Bologna"},
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Mario",
                    "cognome": "Rossi",
                    "email": "mario.rossi@ospedale.it",
                    "cellulare": "3331234567",
                }
            ],
        }
        res1 = v2_db.import_json_batch(p_ev1)
        res2 = v2_db.import_json_batch(p_ev2)
        assert res1["nuovi"] == 1
        assert res2["nuovi"] == 1
        assert res2["duplicati"] == 0
        assert res2["totale_archivio"] == 2

    def test_reimport_identical_file_skips_all(self, isolated_db):
        batch = {
            "evento": {"nome": "Congresso Nazionale", "luogo": "Firenze"},
            "versione_export": "2.0",
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Anna",
                    "cognome": "Neri",
                    "email": "anna.neri@ospedale.it",
                    "cellulare": "3401112233",
                    "data_ora_inserimento": "2026-06-01 09:00:00",
                },
                {
                    "id": str(uuid4()),
                    "nome": "Paolo",
                    "cognome": "Gialli",
                    "email": "paolo.gialli@ospedale.it",
                    "cellulare": "3404445566",
                    "data_ora_inserimento": "2026-06-01 09:15:00",
                },
            ],
        }
        first = v2_db.import_json_batch(batch)
        assert first["nuovi"] == 2

        second = v2_db.import_json_batch(batch)
        assert second["nuovi"] == 0
        assert second["aggiornati"] == 0
        assert second["duplicati_saltati"] == 2
        assert second["totale_archivio"] == 2

    def test_enrichment_updates_existing_record_without_duplicating(self, isolated_db):
        rec_id = str(uuid4())
        initial_payload = {
            "evento": {"nome": "Congresso Oncologia", "luogo": "Napoli"},
            "records": [
                {
                    "id": rec_id,
                    "nome": "Roberto",
                    "cognome": "Esposito",
                    "email": "r.esposito@ospedale.it",
                    "cellulare": "3389998877",
                    "prodotti_interesse": ["Farmaco A"],
                    "orari_contatto": ["Lunedì_m1"],
                    "note": "",
                    "firma_base64": None,
                    "data_ora_inserimento": "2026-06-10 10:00:00",
                }
            ],
        }
        v2_db.import_json_batch(initial_payload)

        enriched_payload = {
            "evento": {"nome": "Congresso Oncologia", "luogo": "Napoli"},
            "records": [
                {
                    "id": str(uuid4()),  # Anche con ID diverso, match per email nello stesso evento
                    "nome": "Roberto",
                    "cognome": "Esposito",
                    "email": "R.ESPOSITO@ospedale.it",
                    "cellulare": "3389998877",
                    "prodotti_interesse": ["Farmaco A", "Farmaco B"],
                    "orari_contatto": ["Lunedì_m1", "Giovedì_p1"],
                    "note": "Aggiunta nota clinica importante",
                    "firma_base64": "data:image/png;base64,FIRMA_ACQUISITA_TEST",
                    "data_ora_inserimento": "2026-06-10 11:30:00",
                }
            ],
        }
        res = v2_db.import_json_batch(enriched_payload)
        assert res["nuovi"] == 0
        assert res["aggiornati"] == 1
        assert res["duplicati_saltati"] == 0
        assert res["totale_archivio"] == 1
        assert len(res["dettaglio_duplicati"]) == 1
        assert res["dettaglio_duplicati"][0]["azione"] == "aggiornato"

        updated = v2_db.get_medico_by_id(rec_id)
        assert updated is not None
        assert updated["note"] == "Aggiunta nota clinica importante"
        assert updated["firma_base64"] == "data:image/png;base64,FIRMA_ACQUISITA_TEST"
        assert set(updated["prodotti_interesse"]) == {"Farmaco A", "Farmaco B"}
        assert set(updated["orari_contatto"]) == {"Lunedì_m1", "Giovedì_p1"}


# ===========================================================================
# 3. TEST ENDPOINT V2/Centrale_Database/main.py
# ===========================================================================

class _LiveServerClient:
    """Client HTTP leggero su ThreadingHTTPServer reale (o TestClient FastAPI se presente)."""
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def get(self, path: str):
        req = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = resp.read()
            return resp.status, body.decode("utf-8", errors="replace"), resp.headers

    def post_json(self, path: str, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def post_multipart_file(self, path: str, field_name: str, filename: str, file_bytes: bytes):
        boundary = f"----WebKitFormBoundary{uuid4().hex}"
        lines = [
            f"--{boundary}\r\n".encode("utf-8"),
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8"),
            b"Content-Type: application/json\r\n\r\n",
            file_bytes,
            f"\r\n--{boundary}--\r\n".encode("utf-8"),
        ]
        body = b"".join(lines)
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))


@pytest.fixture
def live_server(isolated_db):
    server = v2_main.ThreadingHTTPServer(("127.0.0.1", 0), v2_main.CentraleHTTPRequestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield _LiveServerClient(f"http://127.0.0.1:{port}")
    server.shutdown()
    server.server_close()


class TestCentraleEndpointsV2:
    def test_get_root_returns_html_with_dedup_report_elements(self, live_server):
        status, html, _ = live_server.get("/")
        assert status == 200
        assert "import-count-nuovi" in html
        assert "import-count-aggiornati" in html
        assert "import-count-saltati" in html
        assert "import-duplicates-table-body" in html

    def test_post_import_json_and_reupload_and_enrichment(self, live_server):
        rec_id = str(uuid4())
        v2_file_payload = {
            "evento": {"nome": "Congresso Dermatologia", "luogo": "Verona"},
            "versione_export": "2.0",
            "data_export": "2026-07-01 12:00:00",
            "records": [
                {
                    "id": rec_id,
                    "titolo": "Dott.",
                    "nome": "Marco",
                    "cognome": "Santini",
                    "ospedale": "Policlinico Verona",
                    "specializzazione": "Dermatologia",
                    "citta": "Verona",
                    "cellulare": "+39 347 1122334",
                    "email": "marco.santini@policlinico.it",
                    "prodotti_interesse": ["Dermacare Ultra"],
                    "orari_contatto": ["Martedì_m2"],
                    "note": "",
                    "firma_base64": None,
                    "data_ora_inserimento": "2026-07-01 10:00:00",
                }
            ],
        }

        # 1. Primo upload -> 1 nuovo
        status1, res1 = live_server.post_multipart_file(
            "/api/import-json",
            "files",
            "stand_1.json",
            json.dumps(v2_file_payload).encode("utf-8"),
        )
        assert status1 == 200
        assert res1["nuovi"] == 1
        assert res1["aggiornati"] == 0
        assert res1["duplicati_saltati"] == 0
        assert res1["totale_archivio"] == 1

        # 2. Secondo upload identico -> 1 duplicato saltato
        status2, res2 = live_server.post_multipart_file(
            "/api/import-json",
            "files",
            "stand_1_copy.json",
            json.dumps(v2_file_payload).encode("utf-8"),
        )
        assert status2 == 200
        assert res2["nuovi"] == 0
        assert res2["aggiornati"] == 0
        assert res2["duplicati_saltati"] == 1
        assert len(res2["dettaglio_duplicati"]) == 1
        assert res2["dettaglio_duplicati"][0]["azione"] == "saltato"

        # 3. Terzo upload arricchito con firma e note -> 1 aggiornato
        v2_file_payload["records"][0]["note"] = "Interessato a campioni gratuiti"
        v2_file_payload["records"][0]["firma_base64"] = "data:image/png;base64,FIRMA_MARCO"
        status3, res3 = live_server.post_multipart_file(
            "/api/import-json",
            "files",
            "stand_1_enriched.json",
            json.dumps(v2_file_payload).encode("utf-8"),
        )
        assert status3 == 200
        assert res3["nuovi"] == 0
        assert res3["aggiornati"] == 1
        assert res3["duplicati_saltati"] == 0
        assert res3["totale_archivio"] == 1
        assert res3["dettaglio_duplicati"][0]["azione"] == "aggiornato"

    def test_post_sync_json_and_get_medici_and_stats(self, live_server):
        payload = {
            "evento": {"nome": "Congresso Neurologia", "luogo": "Bologna"},
            "versione_export": "2.0",
            "records": [
                {
                    "id": str(uuid4()),
                    "nome": "Elena",
                    "cognome": "Ferretti",
                    "specializzazione": "Neurologia",
                    "citta": "Bologna",
                    "email": "elena.ferretti@neuro.it",
                    "cellulare": "3356677889",
                }
            ],
        }
        st_sync, res_sync = live_server.post_json("/api/sync-json", payload)
        assert st_sync == 200
        assert res_sync["nuovi"] == 1
        assert "duplicati_saltati" in res_sync
        assert "dettaglio_duplicati" in res_sync

        st_med, body_med, _ = live_server.get("/api/medici")
        assert st_med == 200
        medici = json.loads(body_med)
        assert len(medici) == 1
        assert medici[0]["cognome"] == "Ferretti"

        st_stats, body_stats, _ = live_server.get("/api/stats")
        assert st_stats == 200
        stats = json.loads(body_stats)
        assert stats["totale_medici"] == 1
        assert stats["totale_eventi"] == 1


# ===========================================================================
# 4. VERIFICA UI static/app.js & static/index.html E SCRIPT AVVIO V2
# ===========================================================================

class TestStaticUIAndLaunchScriptsV2:
    def test_static_index_and_app_js_handle_dedup_fields(self):
        index_html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        app_js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")

        for dom_id in (
            "import-count-nuovi",
            "import-count-aggiornati",
            "import-count-saltati",
            "import-duplicates-box",
            "import-duplicates-table-body",
        ):
            assert dom_id in index_html, f"ID DOM '{dom_id}' mancante in index.html"
            assert dom_id in app_js, f"Riferimento '{dom_id}' mancante in app.js"

        for token in ("duplicati_saltati", "aggiornati", "dettaglio_duplicati"):
            assert token in app_js, f"Campo '{token}' non gestito in app.js"

    def test_launch_scripts_and_readme_exist_and_permissions(self):
        sh_script = V2_DIR / "avvia_centrale_v2.sh"
        bat_script = V2_DIR / "AVVIA_CENTRALE_V2.bat"
        readme_en = V2_DIR / "README.md"
        readme_it = V2_DIR / "README.it.md"

        assert sh_script.exists() and sh_script.stat().st_size > 0
        assert os.access(sh_script, os.X_OK), "avvia_centrale_v2.sh deve essere eseguibile (+x)"

        assert bat_script.exists() and bat_script.stat().st_size > 0
        assert readme_en.exists() and readme_en.stat().st_size > 500
        assert readme_it.exists() and readme_it.stat().st_size > 500
