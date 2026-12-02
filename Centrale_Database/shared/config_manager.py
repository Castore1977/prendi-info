from __future__ import annotations
import os
import json
import tempfile
import io
import base64
from datetime import datetime
from typing import Optional, Dict, Any, List

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from shared.models import AppConfig, EventConfig, FasciaOraria, MedicoRecordList, MedicoRecord, DEFAULT_PRIVACY_TEXT

APP_BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CONFIG_FILE = 'config.json'
DATA_DIR = 'data'
MEDICI_DB_FILENAME = 'medici_db.json'
MEDICI_DB_FILE = os.path.join(DATA_DIR, MEDICI_DB_FILENAME)

EXCLUDED_JSON_NAMES = {
    'config.json',
    'package.json',
    'package-lock.json',
    'tsconfig.json',
    'archivio_centrale.json'
}

# PNG 1x1 trasparente minimo per fallback zero-dipendenze
MINIMAL_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def _resolve_base_dir(base_dir: Optional[str] = None) -> str:
    if base_dir:
        return os.path.abspath(base_dir)
    return APP_BASE_DIR


def _atomic_write_json(target_path: str, data: dict):
    parent = os.path.dirname(os.path.abspath(target_path))
    os.makedirs(parent, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', suffix='.tmp', delete=False, dir=parent, encoding='utf-8') as tmp_file:
        json.dump(data, tmp_file, indent=2, ensure_ascii=False)
        tmp_file.flush()
        os.fsync(tmp_file.fileno())
        tmp_filename = tmp_file.name
    os.replace(tmp_filename, target_path)


def is_compatible_medici_payload(data: Any) -> bool:
    """Verifica se un oggetto JSON caricato è un database/archivio medici compatibile."""
    if isinstance(data, dict):
        records = data.get("records")
        if not isinstance(records, list):
            return False
        if len(records) == 0:
            return ("evento" in data) or ("versione" in data) or ("versione_export" in data) or ("file_attivo" in data)
        for item in records:
            if not isinstance(item, dict):
                return False
            if "nome" not in item and "cognome" not in item:
                return False
        return True
    elif isinstance(data, list) and len(data) > 0:
        for item in data:
            if not isinstance(item, dict):
                return False
            if "nome" not in item or "cognome" not in item:
                return False
        return True
    return False


def normalize_medici_payload(data: Any, default_evento: Optional[dict] = None) -> dict:
    """Normalizza il contenuto di un file JSON compatibile nel formato standard di medici_db.json."""
    if default_evento is None:
        try:
            default_evento = get_config().evento.model_dump()
        except Exception:
            default_evento = EventConfig().model_dump()

    if isinstance(data, list):
        raw_records = data
        evento = default_evento
    elif isinstance(data, dict):
        raw_records = data.get("records", [])
        evento = data.get("evento") if isinstance(data.get("evento"), dict) else default_evento
    else:
        raw_records = []
        evento = default_evento

    normalized_records = []
    seen_ids = set()
    for r in raw_records:
        if not isinstance(r, dict):
            continue
        try:
            rec_obj = MedicoRecord(**r)
            rec_dict = rec_obj.model_dump()
            if rec_dict["id"] not in seen_ids:
                seen_ids.add(rec_dict["id"])
                normalized_records.append(rec_dict)
        except Exception:
            if r.get("nome") or r.get("cognome"):
                fallback = {
                    "id": r.get("id") or f"rec_{len(normalized_records)+1}",
                    "titolo": r.get("titolo") or "Dott.",
                    "nome": str(r.get("nome") or ""),
                    "cognome": str(r.get("cognome") or ""),
                    "ospedale": str(r.get("ospedale") or ""),
                    "specializzazione": str(r.get("specializzazione") or ""),
                    "citta": str(r.get("citta") or ""),
                    "cellulare": str(r.get("cellulare") or ""),
                    "email": str(r.get("email") or ""),
                    "prodotti_interesse": r.get("prodotti_interesse") if isinstance(r.get("prodotti_interesse"), list) else [],
                    "orari_contatto": r.get("orari_contatto") if isinstance(r.get("orari_contatto"), list) else [],
                    "note": str(r.get("note") or ""),
                    "postazione": str(r.get("postazione") or "Postazione 1"),
                    "privacy_accettata": bool(r.get("privacy_accettata", True)),
                    "data_ora_inserimento": str(r.get("data_ora_inserimento") or datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                    "firma_base64": r.get("firma_base64"),
                    "evento_nome": str(r.get("evento_nome") or evento.get("nome", "")),
                    "evento_luogo": str(r.get("evento_luogo") or evento.get("luogo", ""))
                }
                if fallback["id"] not in seen_ids:
                    seen_ids.add(fallback["id"])
                    normalized_records.append(fallback)

    data_creazione = data.get("data_creazione") if isinstance(data, dict) and data.get("data_creazione") else (
        data.get("ultimo_salvataggio") if isinstance(data, dict) and data.get("ultimo_salvataggio") else datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )

    return {
        "versione": "2.0",
        "file_attivo": MEDICI_DB_FILENAME,
        "file_sorgente": data.get("file_sorgente", MEDICI_DB_FILENAME) if isinstance(data, dict) else MEDICI_DB_FILENAME,
        "data_creazione": data_creazione,
        "ultimo_salvataggio": data.get("ultimo_salvataggio") if isinstance(data, dict) and data.get("ultimo_salvataggio") else datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "evento": evento,
        "records": normalized_records
    }


def _dict_to_appconfig(data: dict) -> AppConfig:
    if isinstance(data.get("evento"), dict):
        data = dict(data)
        data["evento"] = EventConfig(**data["evento"])
    if isinstance(data.get("fasce_orarie"), list):
        data = dict(data)
        data["fasce_orarie"] = [
            FasciaOraria(**f) if isinstance(f, dict) else f
            for f in data["fasce_orarie"]
        ]
    return AppConfig(**data)


def get_config(base_dir: Optional[str] = None) -> AppConfig:
    resolved_dir = _resolve_base_dir(base_dir)
    candidates = [
        os.path.join(resolved_dir, CONFIG_FILE),
        os.path.abspath(CONFIG_FILE)
    ]
    target_cfg = None
    for c in candidates:
        if os.path.exists(c):
            target_cfg = c
            break

    if not target_cfg:
        default_event = EventConfig(
            nome='Congresso Medico Nazionale',
            data_inizio='2026-11-15',
            data_fine='2026-11-18',
            luogo='Milano Convention Centre'
        )
        config = AppConfig(evento=default_event, informativa_privacy=DEFAULT_PRIVACY_TEXT)
        save_config(config, base_dir=resolved_dir)
        return config
    else:
        try:
            with open(target_cfg, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not data.get("informativa_privacy") or not data["informativa_privacy"].strip():
                data["informativa_privacy"] = DEFAULT_PRIVACY_TEXT
            return _dict_to_appconfig(data)
        except Exception as e:
            print(f"Errore lettura config ({target_cfg}): {e}, uso default")
            config = AppConfig()
            save_config(config, base_dir=resolved_dir)
            return config


def save_config(config: AppConfig, base_dir: Optional[str] = None):
    resolved_dir = _resolve_base_dir(base_dir)
    if not config.informativa_privacy or not config.informativa_privacy.strip():
        config.informativa_privacy = DEFAULT_PRIVACY_TEXT
    payload = config.model_dump() if hasattr(config, 'model_dump') else dict(config)
    app_cfg_path = os.path.join(resolved_dir, CONFIG_FILE)
    _atomic_write_json(app_cfg_path, payload)
    cwd_cfg_path = os.path.abspath(CONFIG_FILE)
    if cwd_cfg_path != app_cfg_path:
        try:
            _atomic_write_json(cwd_cfg_path, payload)
        except Exception:
            pass


def get_default_privacy_text() -> str:
    return DEFAULT_PRIVACY_TEXT


def ensure_logo_exists(target_path: str = 'config/logo.png', base_dir: Optional[str] = None):
    resolved_dir = _resolve_base_dir(base_dir)
    paths_to_check = [os.path.join(resolved_dir, target_path), os.path.abspath(target_path)]
    for p in set(paths_to_check):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if not os.path.exists(p):
            if HAS_PIL:
                img = Image.new('RGBA', (320, 80), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle([2, 2, 318, 78], radius=8, outline=(2, 132, 199, 255), width=2, fill=(240, 249, 255, 200))
                try:
                    font = ImageFont.truetype("arial.ttf", 22)
                except Exception:
                    font = ImageFont.load_default()
                text = "LOGO AZIENDA"
                bbox = draw.textbbox((0, 0), text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                x = (320 - text_width) // 2
                y = (80 - text_height) // 2
                draw.text((x, y), text, fill=(2, 132, 199, 255), font=font)
                img.save(p, 'PNG')
            else:
                with open(p, 'wb') as f:
                    f.write(MINIMAL_PNG_BYTES)


def process_and_save_logo(file_bytes: bytes, target_path: str = 'config/logo.png', base_dir: Optional[str] = None) -> str:
    resolved_dir = _resolve_base_dir(base_dir)
    if not file_bytes or len(file_bytes) == 0:
        ensure_logo_exists(target_path, base_dir=resolved_dir)
        return target_path

    targets = list({
        os.path.join(resolved_dir, target_path),
        os.path.join(resolved_dir, 'static', 'logo.png'),
        os.path.abspath(target_path)
    })
    try:
        if HAS_PIL:
            img = Image.open(io.BytesIO(file_bytes)).convert('RGBA')
            max_width = 400
            max_height = 150
            if img.width > max_width or img.height > max_height:
                img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
            for t_path in targets:
                parent_dir = os.path.dirname(t_path)
                if not os.path.exists(parent_dir) and t_path.endswith(os.path.join('static', 'logo.png')):
                    continue
                os.makedirs(parent_dir, exist_ok=True)
                temp_target = t_path + ".tmp"
                img.save(temp_target, 'PNG')
                if os.path.exists(t_path):
                    try:
                        os.remove(t_path)
                    except Exception:
                        pass
                os.replace(temp_target, t_path)
        else:
            for t_path in targets:
                parent_dir = os.path.dirname(t_path)
                if not os.path.exists(parent_dir) and t_path.endswith(os.path.join('static', 'logo.png')):
                    continue
                os.makedirs(parent_dir, exist_ok=True)
                with open(t_path, 'wb') as f:
                    f.write(file_bytes)
    except Exception as e:
        print(f"Avviso elaborazione logo: {e}")
        ensure_logo_exists(target_path, base_dir=resolved_dir)
    return target_path


def ensure_data_dir(base_dir: Optional[str] = None):
    resolved_dir = _resolve_base_dir(base_dir)
    os.makedirs(os.path.join(resolved_dir, DATA_DIR), exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)


def find_compatible_medici_file(base_dir: Optional[str] = None) -> Optional[str]:
    """
    Cerca nella stessa cartella dell'applicazione (e nella sottocartella data/)
    un file JSON compatibile esistente per riprendere il lavoro da quello.
    """
    resolved_dir = _resolve_base_dir(base_dir)
    primary_root_file = os.path.join(resolved_dir, MEDICI_DB_FILENAME)
    primary_data_file = os.path.join(resolved_dir, DATA_DIR, MEDICI_DB_FILENAME)
    paths_to_check = [primary_root_file, primary_data_file]
    if base_dir is None:
        paths_to_check.append(os.path.abspath(MEDICI_DB_FILE))

    canonical_candidates = []
    for path in paths_to_check:
        if os.path.exists(path) and os.path.isfile(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if is_compatible_medici_payload(data):
                    records_len = len(data.get("records", [])) if isinstance(data, dict) else len(data)
                    mtime = os.path.getmtime(path)
                    canonical_candidates.append((records_len > 0, mtime, path))
            except Exception:
                continue

    other_candidates = []
    search_dirs = [resolved_dir, os.path.join(resolved_dir, DATA_DIR)]
    for sdir in search_dirs:
        if not os.path.exists(sdir):
            continue
        for entry in os.listdir(sdir):
            if not entry.lower().endswith('.json'):
                continue
            if entry.lower() in EXCLUDED_JSON_NAMES or entry == MEDICI_DB_FILENAME:
                continue
            full_p = os.path.join(sdir, entry)
            if not os.path.isfile(full_p):
                continue
            try:
                with open(full_p, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if is_compatible_medici_payload(data):
                    records_len = len(data.get("records", [])) if isinstance(data, dict) else len(data)
                    other_candidates.append((records_len > 0, os.path.getmtime(full_p), full_p))
            except Exception:
                continue

    non_empty_canonical = [c for c in canonical_candidates if c[0]]
    if non_empty_canonical:
        non_empty_canonical.sort(key=lambda x: x[1], reverse=True)
        return non_empty_canonical[0][2]

    non_empty_other = [c for c in other_candidates if c[0]]
    if non_empty_other:
        non_empty_other.sort(key=lambda x: x[1], reverse=True)
        return non_empty_other[0][2]

    if canonical_candidates:
        canonical_candidates.sort(key=lambda x: x[1], reverse=True)
        return canonical_candidates[0][2]

    if other_candidates:
        other_candidates.sort(key=lambda x: x[1], reverse=True)
        return other_candidates[0][2]

    return None


def get_medici_db(base_dir: Optional[str] = None) -> dict:
    """
    Recupera il database JSON locale dei medici.
    Se esiste un file compatibile nella stessa cartella dell'applicazione, ricomincia ad usare quello;
    altrimenti ne crea immediatamente uno nuovo.
    """
    resolved_dir = _resolve_base_dir(base_dir)
    ensure_data_dir(resolved_dir)
    config = get_config(resolved_dir)

    compatible_file = find_compatible_medici_file(base_dir)
    if compatible_file:
        try:
            with open(compatible_file, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
            normalized = normalize_medici_payload(raw_data, default_evento=config.evento.model_dump())
            normalized["file_sorgente"] = os.path.basename(compatible_file)
            primary_root = os.path.join(resolved_dir, MEDICI_DB_FILENAME)
            primary_data = os.path.join(resolved_dir, DATA_DIR, MEDICI_DB_FILENAME)
            if not os.path.exists(primary_root) or not os.path.exists(primary_data) or os.path.abspath(compatible_file) not in (primary_root, primary_data):
                save_medici_db(normalized, base_dir=resolved_dir)
            return normalized
        except Exception as e:
            print(f"Avviso: file {compatible_file} non leggibile ({e}), creazione nuovo DB.")

    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    initial_data = {
        "versione": "2.0",
        "file_attivo": MEDICI_DB_FILENAME,
        "file_sorgente": MEDICI_DB_FILENAME,
        "data_creazione": now_str,
        "ultimo_salvataggio": now_str,
        "evento": config.evento.model_dump(),
        "records": []
    }
    save_medici_db(initial_data, base_dir=resolved_dir)
    return initial_data


def save_medici_db(data: dict, base_dir: Optional[str] = None) -> str:
    """
    Salva immediatamente e atomicamente il database dei medici su file JSON
    nella stessa cartella dell'applicazione (<app_dir>/medici_db.json e <app_dir>/data/medici_db.json).
    """
    resolved_dir = _resolve_base_dir(base_dir)
    ensure_data_dir(resolved_dir)
    config = get_config(resolved_dir)

    normalized = normalize_medici_payload(data, default_evento=config.evento.model_dump())
    if "data_creazione" in data and data["data_creazione"]:
        normalized["data_creazione"] = data["data_creazione"]
    normalized["ultimo_salvataggio"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    normalized["file_attivo"] = MEDICI_DB_FILENAME

    app_root_json = os.path.join(resolved_dir, MEDICI_DB_FILENAME)
    _atomic_write_json(app_root_json, normalized)

    app_data_json = os.path.join(resolved_dir, DATA_DIR, MEDICI_DB_FILENAME)
    _atomic_write_json(app_data_json, normalized)

    cwd_data_json = os.path.abspath(MEDICI_DB_FILE)
    if base_dir is None and cwd_data_json not in (app_root_json, app_data_json):
        try:
            _atomic_write_json(cwd_data_json, normalized)
        except Exception:
            pass

    return app_root_json


def get_db_status(base_dir: Optional[str] = None) -> dict:
    """Restituisce le informazioni in tempo reale sul file JSON locale attivo."""
    resolved_dir = _resolve_base_dir(base_dir)
    db = get_medici_db(resolved_dir)
    app_root_json = os.path.join(resolved_dir, MEDICI_DB_FILENAME)
    size_bytes = os.path.getsize(app_root_json) if os.path.exists(app_root_json) else 0
    return {
        "status": "ok",
        "modalita": "file_json_locale_immediato",
        "file_nome": MEDICI_DB_FILENAME,
        "file_percorso": app_root_json,
        "file_sorgente": db.get("file_sorgente", MEDICI_DB_FILENAME),
        "data_creazione": db.get("data_creazione", ""),
        "totale_medici": len(db.get("records", [])),
        "ultimo_salvataggio": db.get("ultimo_salvataggio", ""),
        "dimensione_bytes": size_bytes
    }
