from __future__ import annotations
import os
import sys
import json
import zipfile
import io
from datetime import datetime
from typing import List, Optional
from urllib.parse import urlparse, parse_qs

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    from db import (
        init_db, import_json_batch, get_all_medici, get_medico_by_id,
        get_stats, generate_csv_data, get_central_db_status,
        get_json_archive, delete_medico_by_id, delete_medici_batch,
        update_medico
    )
except ImportError:
    from Centrale_Database.db import (
        init_db, import_json_batch, get_all_medici, get_medico_by_id,
        get_stats, generate_csv_data, get_central_db_status,
        get_json_archive, delete_medico_by_id, delete_medici_batch,
        update_medico
    )

from shared.models import MedicoRecord, AppConfig, EventConfig, FasciaOraria, DEFAULT_PRIVACY_TEXT
from shared.config_manager import get_config, save_config, process_and_save_logo, ensure_logo_exists
from shared.pdf_generator import generate_scheda_medico_pdf, generate_multi_schede_pdf
from shared.multipart_helper import parse_multipart_form

STATIC_DIR = os.path.join(BASE_DIR, "static")
CONFIG_DIR = os.path.join(BASE_DIR, "config")
DATA_DIR = os.path.join(BASE_DIR, "data")
INDEX_HTML = os.path.join(STATIC_DIR, "index.html")

# Assicura directory e inizializza il database JSON locale (o riprende quello esistente nella cartella)
os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)
ensure_logo_exists(base_dir=BASE_DIR)
init_db()


def core_generate_config_zip() -> tuple[bytes, str]:
    cfg = get_config(base_dir=BASE_DIR)
    zip_buffer = io.BytesIO()
    cfg_path = os.path.join(BASE_DIR, "config.json")
    if not os.path.exists(cfg_path):
        save_config(cfg, base_dir=BASE_DIR)
    logo_path = os.path.join(CONFIG_DIR, "logo.png")
    if not os.path.exists(logo_path):
        ensure_logo_exists(base_dir=BASE_DIR)

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        if os.path.exists(cfg_path):
            zf.write(cfg_path, arcname="config.json")
        if os.path.exists(logo_path):
            zf.write(logo_path, arcname="config/logo.png")

    zip_buffer.seek(0)
    ev_slug = (cfg.evento.nome or "evento").replace(" ", "_").lower()[:20]
    filename = f"pacchetto_config_stand_{ev_slug}.zip"
    return zip_buffer.getvalue(), filename


# ---------------------------------------------------------------------------
# FastAPI App (se FastAPI è installato)
# ---------------------------------------------------------------------------
try:
    from fastapi import FastAPI, HTTPException, UploadFile, File, Query, Response, Body
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False
    app = None

if HAS_FASTAPI:
    app = FastAPI(title="Prendi_info - Database Centrale & Statistiche", version="2.0.0")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.mount("/config", StaticFiles(directory=CONFIG_DIR), name="config")

    @app.get("/")
    async def read_root():
        if not os.path.exists(INDEX_HTML):
            raise HTTPException(status_code=500, detail=f"File interfaccia index.html non trovato in {INDEX_HTML}")
        return FileResponse(INDEX_HTML, media_type="text/html")

    @app.get("/style.css")
    async def get_root_css():
        return FileResponse(os.path.join(STATIC_DIR, "style.css"), media_type="text/css")

    @app.get("/app.js")
    async def get_root_js():
        return FileResponse(os.path.join(STATIC_DIR, "app.js"), media_type="application/javascript")

    @app.get("/logo.png")
    async def get_root_logo():
        logo_file = os.path.join(CONFIG_DIR, "logo.png")
        if not os.path.exists(logo_file):
            logo_file = os.path.join(STATIC_DIR, "logo.png")
        if not os.path.exists(logo_file):
            ensure_logo_exists(base_dir=BASE_DIR)
            logo_file = os.path.join(CONFIG_DIR, "logo.png")
        return FileResponse(logo_file, media_type="image/png")

    @app.get("/api/db-status")
    async def get_db_status_endpoint():
        return get_central_db_status()

    @app.get("/api/config", response_model=AppConfig)
    async def get_config_endpoint():
        return get_config(base_dir=BASE_DIR)

    @app.post("/api/config", response_model=AppConfig)
    async def save_config_endpoint(config: AppConfig):
        save_config(config, base_dir=BASE_DIR)
        return config

    @app.get("/api/config/default-privacy")
    async def get_default_privacy_endpoint():
        return {"default_privacy": DEFAULT_PRIVACY_TEXT}

    @app.post("/api/config/logo")
    async def upload_logo_endpoint(file: UploadFile = File(...)):
        content = await file.read()
        logo_path = process_and_save_logo(content, base_dir=BASE_DIR)
        cfg = get_config(base_dir=BASE_DIR)
        cfg.logo_path = logo_path
        save_config(cfg, base_dir=BASE_DIR)
        return {"status": "ok", "logo_path": logo_path}

    @app.get("/api/config/package-zip")
    async def download_config_package():
        zip_bytes, filename = core_generate_config_zip()
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    @app.get("/api/stats")
    async def get_statistics():
        return get_stats()

    @app.post("/api/import-json")
    async def import_json_files(files: List[UploadFile] = File(...)):
        tot_nuovi = 0
        tot_aggiornati = 0
        tot_saltati = 0
        totale_records = 0
        tutti_dettagli = []
        totale_archivio = 0

        for file in files:
            content = await file.read()
            try:
                data = json.loads(content.decode('utf-8'))
                result = import_json_batch(data)
                tot_nuovi += result.get('nuovi', 0)
                tot_aggiornati += result.get('aggiornati', 0)
                tot_saltati += result.get('duplicati_saltati', 0)
                totale_records += result.get('totale_file', 0)
                totale_archivio = result.get('totale_archivio', totale_archivio)
                dettagli = result.get('dettaglio_duplicati', [])
                if isinstance(dettagli, list):
                    tutti_dettagli.extend(dettagli)
            except Exception as e:
                print(f"Errore parsing file {file.filename}: {e}")

        return {
            "totale_file": len(files),
            "nuovi": tot_nuovi,
            "aggiornati": tot_aggiornati,
            "duplicati_saltati": tot_saltati,
            "duplicati": tot_aggiornati + tot_saltati,
            "totale_records": totale_records,
            "totale_archivio": totale_archivio,
            "dettaglio_duplicati": tutti_dettagli
        }

    @app.post("/api/sync-json")
    async def sync_json_payload(payload: dict = Body(...)):
        result = import_json_batch(payload)
        return {
            "totale_file": 1,
            "nuovi": result.get("nuovi", 0),
            "aggiornati": result.get("aggiornati", 0),
            "duplicati_saltati": result.get("duplicati_saltati", 0),
            "duplicati": result.get("duplicati", 0),
            "totale_records": result.get("totale_file", 0),
            "totale_archivio": result.get("totale_archivio", 0),
            "dettaglio_duplicati": result.get("dettaglio_duplicati", [])
        }

    @app.get("/api/medici")
    async def get_medici(
        search: Optional[str] = Query(None),
        evento: Optional[str] = Query(None),
        specializzazione: Optional[str] = Query(None),
        citta: Optional[str] = Query(None)
    ):
        return get_all_medici(search=search, evento=evento, specializzazione=specializzazione, citta=citta)

    @app.get("/api/medici/{record_id}")
    async def get_single_medico(record_id: str):
        med = get_medico_by_id(record_id)
        if not med:
            raise HTTPException(status_code=404, detail="Medico non trovato")
        return med

    @app.put("/api/medici/{record_id}")
    async def update_single_medico(record_id: str, updated: dict = Body(...)):
        res = update_medico(record_id, updated)
        if not res:
            raise HTTPException(status_code=404, detail="Medico non trovato")
        return res

    @app.delete("/api/medici/{record_id}")
    async def delete_medico(record_id: str):
        if not delete_medico_by_id(record_id):
            raise HTTPException(status_code=404, detail="Medico non trovato")
        return {"status": "ok", "message": "Medico eliminato dal database JSON"}

    @app.post("/api/medici/batch-delete")
    async def delete_batch_medici(record_ids: List[str] = Body(...)):
        count = delete_medici_batch(record_ids)
        return {"status": "ok", "eliminati": count}

    @app.get("/api/export-json")
    async def export_full_json():
        archive = get_json_archive()
        json_bytes = json.dumps(archive, indent=2, ensure_ascii=False).encode('utf-8')
        filename = f"archivio_centrale_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
        return Response(
            content=json_bytes,
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    @app.get("/api/export-csv")
    async def export_csv(
        search: Optional[str] = Query(None),
        evento: Optional[str] = Query(None),
        specializzazione: Optional[str] = Query(None),
        citta: Optional[str] = Query(None)
    ):
        medici = get_all_medici(search=search, evento=evento, specializzazione=specializzazione, citta=citta)
        csv_str = generate_csv_data(medici)

        return Response(
            content=csv_str.encode('utf-8-sig'),
            media_type='text/csv; charset=utf-8',
            headers={'Content-Disposition': 'attachment; filename=archivio_medici_completo.csv'}
        )

    @app.post("/api/pdf-multiplo")
    async def generate_multi_pdf(
        record_ids: Optional[List[str]] = Body(default=None),
        search: Optional[str] = Query(None),
        evento: Optional[str] = Query(None),
        specializzazione: Optional[str] = Query(None),
        citta: Optional[str] = Query(None)
    ):
        medici_dicts = get_all_medici(search=search, evento=evento, specializzazione=specializzazione, citta=citta)

        if record_ids and len(record_ids) > 0:
            medici_dicts = [m for m in medici_dicts if m.get('id') in record_ids]

        if not medici_dicts:
            raise HTTPException(status_code=404, detail="Nessun medico trovato per la generazione del PDF")

        config = get_config(base_dir=BASE_DIR)
        medici_objs = []
        for m in medici_dicts:
            try:
                medici_objs.append(MedicoRecord(**m))
            except Exception as e:
                print(f"Skipping invalid record for PDF: {e}")

        pdf_bytes = generate_multi_schede_pdf(medici_objs, config)

        return Response(
            content=pdf_bytes,
            media_type='application/pdf',
            headers={'Content-Disposition': 'inline; filename=fascicolo_medici_selezionati.pdf'}
        )

    @app.get("/api/pdf/scheda/{record_id}")
    async def generate_single_pdf(record_id: str):
        medico_dict = get_medico_by_id(record_id)
        if not medico_dict:
            raise HTTPException(status_code=404, detail="Medico non trovato")

        config = get_config(base_dir=BASE_DIR)
        medico_obj = MedicoRecord(**medico_dict)
        pdf_bytes = generate_scheda_medico_pdf(medico_obj, config)

        filename = f"scheda_{medico_obj.cognome}_{medico_obj.nome}_{record_id[:8]}.pdf".replace(" ", "_")
        return Response(
            content=pdf_bytes,
            media_type='application/pdf',
            headers={'Content-Disposition': f'inline; filename={filename}'}
        )


# ---------------------------------------------------------------------------
# Server HTTP Nativo Zero-Dipendenze (Libreria Standard Python)
# Garantisce funzionamento 100% Stand-Alone per la Centrale Database su ogni PC
# ---------------------------------------------------------------------------
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler


class CentraleHTTPRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        sys.stdout.write(f"[Centrale-Server] {self.address_string()} - {format % args}\n")

    def _send_json(self, data: any, status: int = 200):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8')
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, content: bytes, content_type: str, status: int = 200, headers: Optional[dict] = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(content)

    def _serve_file(self, filepath: str, content_type: str):
        if not os.path.exists(filepath):
            self._send_json({"detail": "File non trovato"}, 404)
            return
        with open(filepath, "rb") as f:
            content = f.read()
        self._send_bytes(content, content_type)

    def _read_json_body(self) -> any:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return None
        raw = self.rfile.read(length)
        return json.loads(raw.decode('utf-8'))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        search = qs.get("search", [None])[0]
        evento = qs.get("evento", [None])[0]
        spec = qs.get("specializzazione", [None])[0]
        citta = qs.get("citta", [None])[0]

        if path == "/" or path == "/index.html":
            return self._serve_file(INDEX_HTML, "text/html; charset=utf-8")
        if path in ("/style.css", "/static/style.css"):
            return self._serve_file(os.path.join(STATIC_DIR, "style.css"), "text/css; charset=utf-8")
        if path in ("/app.js", "/static/app.js"):
            return self._serve_file(os.path.join(STATIC_DIR, "app.js"), "application/javascript; charset=utf-8")
        if path in ("/logo.png", "/config/logo.png", "/static/logo.png"):
            logo_f = os.path.join(CONFIG_DIR, "logo.png")
            if not os.path.exists(logo_f):
                ensure_logo_exists(base_dir=BASE_DIR)
            return self._serve_file(logo_f, "image/png")

        if path == "/api/db-status":
            return self._send_json(get_central_db_status())
        if path == "/api/config":
            return self._send_json(get_config(base_dir=BASE_DIR).model_dump())
        if path == "/api/config/default-privacy":
            return self._send_json({"default_privacy": DEFAULT_PRIVACY_TEXT})
        if path == "/api/config/package-zip":
            zip_bytes, filename = core_generate_config_zip()
            return self._send_bytes(zip_bytes, "application/zip", headers={"Content-Disposition": f"attachment; filename={filename}"})
        if path == "/api/stats":
            return self._send_json(get_stats())
        if path == "/api/medici":
            return self._send_json(get_all_medici(search=search, evento=evento, specializzazione=spec, citta=citta))
        if path == "/api/export-json":
            archive = get_json_archive()
            json_bytes = json.dumps(archive, indent=2, ensure_ascii=False).encode('utf-8')
            filename = f"archivio_centrale_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
            return self._send_bytes(json_bytes, "application/json", headers={"Content-Disposition": f"attachment; filename={filename}"})
        if path == "/api/export-csv":
            medici = get_all_medici(search=search, evento=evento, specializzazione=spec, citta=citta)
            csv_str = generate_csv_data(medici)
            return self._send_bytes(
                csv_str.encode('utf-8-sig'),
                "text/csv; charset=utf-8",
                headers={"Content-Disposition": "attachment; filename=archivio_medici_completo.csv"}
            )
        if path.startswith("/api/medici/") and not path.startswith("/api/medici/batch"):
            rec_id = path.split("/api/medici/")[1]
            medico_dict = get_medico_by_id(rec_id)
            if not medico_dict:
                return self._send_json({"detail": "Medico non trovato"}, 404)
            return self._send_json(medico_dict)
        if path.startswith("/api/pdf/scheda/"):
            rec_id = path.split("/api/pdf/scheda/")[1]
            medico_dict = get_medico_by_id(rec_id)
            if not medico_dict:
                return self._send_json({"detail": "Medico non trovato"}, 404)
            medico_obj = MedicoRecord(**medico_dict)
            pdf_bytes = generate_scheda_medico_pdf(medico_obj, get_config(base_dir=BASE_DIR))
            filename = f"scheda_{medico_obj.cognome}_{medico_obj.nome}_{rec_id[:8]}.pdf".replace(" ", "_")
            return self._send_bytes(pdf_bytes, "application/pdf", headers={"Content-Disposition": f"inline; filename={filename}"})

        return self._send_json({"detail": "Endpoint non trovato"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/config":
            body = self._read_json_body() or {}
            if isinstance(body.get("evento"), dict):
                body["evento"] = EventConfig(**body["evento"])
            if isinstance(body.get("fasce_orarie"), list):
                body["fasce_orarie"] = [FasciaOraria(**f) if isinstance(f, dict) else f for f in body["fasce_orarie"]]
            cfg = AppConfig(**body)
            save_config(cfg, base_dir=BASE_DIR)
            return self._send_json(cfg.model_dump())

        if path == "/api/config/logo":
            form = parse_multipart_form(self.headers, self.rfile)
            file_item = form["file"] if "file" in form else None
            content = file_item.file.read() if file_item is not None and file_item.file else b""
            logo_path = process_and_save_logo(content, base_dir=BASE_DIR)
            cfg = get_config(base_dir=BASE_DIR)
            cfg.logo_path = logo_path
            save_config(cfg, base_dir=BASE_DIR)
            return self._send_json({"status": "ok", "logo_path": logo_path})

        if path == "/api/import-json":
            form = parse_multipart_form(self.headers, self.rfile)
            items = form["files"] if "files" in form else []
            if not isinstance(items, list):
                items = [items]
            tot_nuovi = 0
            tot_aggiornati = 0
            tot_saltati = 0
            totale_records = 0
            file_count = 0
            tutti_dettagli = []
            totale_archivio = 0
            for item in items:
                if getattr(item, 'file', None):
                    file_count += 1
                    raw = item.file.read()
                    try:
                        data = json.loads(raw.decode('utf-8'))
                        res = import_json_batch(data)
                        tot_nuovi += res.get('nuovi', 0)
                        tot_aggiornati += res.get('aggiornati', 0)
                        tot_saltati += res.get('duplicati_saltati', 0)
                        totale_records += res.get('totale_file', 0)
                        totale_archivio = res.get('totale_archivio', totale_archivio)
                        dettagli = res.get('dettaglio_duplicati', [])
                        if isinstance(dettagli, list):
                            tutti_dettagli.extend(dettagli)
                    except Exception as e:
                        print(f"Errore parsing file: {e}")
            return self._send_json({
                "totale_file": file_count,
                "nuovi": tot_nuovi,
                "aggiornati": tot_aggiornati,
                "duplicati_saltati": tot_saltati,
                "duplicati": tot_aggiornati + tot_saltati,
                "totale_records": totale_records,
                "totale_archivio": totale_archivio,
                "dettaglio_duplicati": tutti_dettagli
            })

        if path == "/api/sync-json":
            body = self._read_json_body() or {}
            res = import_json_batch(body)
            return self._send_json({
                "totale_file": 1,
                "nuovi": res.get("nuovi", 0),
                "aggiornati": res.get("aggiornati", 0),
                "duplicati_saltati": res.get("duplicati_saltati", 0),
                "duplicati": res.get("duplicati", 0),
                "totale_records": res.get("totale_file", 0),
                "totale_archivio": res.get("totale_archivio", 0),
                "dettaglio_duplicati": res.get("dettaglio_duplicati", [])
            })

        if path == "/api/medici/batch-delete":
            body = self._read_json_body() or []
            if not isinstance(body, list):
                body = []
            count = delete_medici_batch(body)
            return self._send_json({"status": "ok", "eliminati": count})

        if path == "/api/pdf-multiplo":
            record_ids = self._read_json_body()
            search = qs.get("search", [None])[0]
            evento = qs.get("evento", [None])[0]
            spec = qs.get("specializzazione", [None])[0]
            citta = qs.get("citta", [None])[0]
            medici_dicts = get_all_medici(search=search, evento=evento, specializzazione=spec, citta=citta)
            if isinstance(record_ids, list) and len(record_ids) > 0:
                medici_dicts = [m for m in medici_dicts if m.get('id') in record_ids]
            if not medici_dicts:
                return self._send_json({"detail": "Nessun medico trovato"}, 404)
            medici_objs = [MedicoRecord(**m) for m in medici_dicts]
            pdf_bytes = generate_multi_schede_pdf(medici_objs, get_config(base_dir=BASE_DIR))
            return self._send_bytes(pdf_bytes, "application/pdf", headers={"Content-Disposition": "inline; filename=fascicolo_medici_selezionati.pdf"})

        return self._send_json({"detail": "Endpoint non trovato"}, 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/medici/"):
            rec_id = path.split("/api/medici/")[1]
            body = self._read_json_body() or {}
            res = update_medico(rec_id, body)
            if not res:
                return self._send_json({"detail": "Medico non trovato"}, 404)
            return self._send_json(res)
        return self._send_json({"detail": "Endpoint non trovato"}, 404)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/medici/"):
            rec_id = path.split("/api/medici/")[1]
            if not delete_medico_by_id(rec_id):
                return self._send_json({"detail": "Medico non trovato"}, 404)
            return self._send_json({"status": "ok", "message": "Medico eliminato dal database JSON"})
        return self._send_json({"detail": "Endpoint non trovato"}, 404)


def open_browser_tab(url: str, delay: float = 0.6):
    """Apre automaticamente il browser predefinito all'avvio del server."""
    if os.environ.get("NO_BROWSER", "0") == "1":
        return
    def _open():
        import time
        import webbrowser
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    import threading
    threading.Thread(target=_open, daemon=True).start()


def run_server(host: str = "0.0.0.0", port: int = 8003):
    st = get_central_db_status()
    print("==================================================================")
    print("  PRENDI_INFO - DATABASE CENTRALE (DATABASE LOCALE SU FILE JSON)")
    print(f"  File Database Attivo : {st['file_percorso']}")
    print(f"  Medici in Archivio   : {st['totale_medici']} ({st['totale_eventi']} eventi)")
    print(f"  Indirizzo locale     : http://127.0.0.1:{port}")
    print("==================================================================")

    open_browser_tab(f"http://127.0.0.1:{port}")

    try:
        import uvicorn
        if HAS_FASTAPI:
            uvicorn.run(app, host=host, port=port)
            return
    except ImportError:
        pass

    print("[INFO] Avvio Motore Stand-Alone Nativo Python (Zero-Dipendenze)...")
    server = ThreadingHTTPServer((host, port), CentraleHTTPRequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nChiusura server Centrale.")
        server.server_close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8003))
    run_server(host="0.0.0.0", port=port)
