from __future__ import annotations
import sqlite3
import json
import os
import re
import csv
import io
import tempfile
from datetime import datetime
from uuid import uuid4
from typing import Optional, List, Dict, Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

JSON_DB_FILENAME = 'archivio_centrale.json'
ROOT_JSON_DB_FILE = os.path.join(BASE_DIR, JSON_DB_FILENAME)
DATA_JSON_DB_FILE = os.path.join(DATA_DIR, JSON_DB_FILENAME)
DB_FILE = os.path.join(DATA_DIR, 'archivio_centrale.db')

EXCLUDED_JSON_NAMES = {
    'config.json',
    'package.json',
    'package-lock.json',
    'tsconfig.json'
}


def _atomic_write_json(target_path: str, data: dict):
    parent = os.path.dirname(os.path.abspath(target_path))
    os.makedirs(parent, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', suffix='.tmp', delete=False, dir=parent, encoding='utf-8') as tmp_file:
        json.dump(data, tmp_file, indent=2, ensure_ascii=False)
        tmp_file.flush()
        os.fsync(tmp_file.fileno())
        tmp_filename = tmp_file.name
    os.replace(tmp_filename, target_path)


def _is_compatible_archive_json(data: Any) -> bool:
    if isinstance(data, dict):
        records = data.get('records')
        if not isinstance(records, list):
            return False
        if len(records) == 0:
            return ('eventi' in data) or ('evento' in data) or ('versione' in data) or ('file_attivo' in data)
        for item in records:
            if not isinstance(item, dict):
                return False
            if 'nome' not in item and 'cognome' not in item:
                return False
        return True
    elif isinstance(data, list) and len(data) > 0:
        return all(isinstance(x, dict) and ('nome' in x or 'cognome' in x) for x in data)
    return False


def _find_existing_compatible_json() -> Optional[str]:
    """
    Controlla se nella stessa cartella dell'applicazione Centrale (o in data/)
    esiste già un file JSON compatibile per riprendere da quello.
    """
    canonical_paths = [ROOT_JSON_DB_FILE, DATA_JSON_DB_FILE]
    valid_canonicals = []
    for p in canonical_paths:
        if os.path.exists(p) and os.path.isfile(p):
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    d = json.load(f)
                if _is_compatible_archive_json(d):
                    recs = d.get('records', []) if isinstance(d, dict) else d
                    valid_canonicals.append((len(recs) > 0, os.path.getmtime(p), p))
            except Exception:
                continue

    non_empty_canon = [c for c in valid_canonicals if c[0]]
    if non_empty_canon:
        non_empty_canon.sort(key=lambda x: x[1], reverse=True)
        return non_empty_canon[0][2]

    # Cerca altri file .json compatibili nella cartella dell'applicazione
    other_candidates = []
    for sdir in [BASE_DIR, DATA_DIR]:
        if not os.path.exists(sdir):
            continue
        for fname in os.listdir(sdir):
            if not fname.lower().endswith('.json'):
                continue
            if fname.lower() in EXCLUDED_JSON_NAMES or fname == JSON_DB_FILENAME:
                continue
            fpath = os.path.join(sdir, fname)
            if not os.path.isfile(fpath):
                continue
            try:
                with open(fpath, 'r', encoding='utf-8') as f:
                    d = json.load(f)
                if _is_compatible_archive_json(d):
                    recs = d.get('records', []) if isinstance(d, dict) else d
                    other_candidates.append((len(recs) > 0, os.path.getmtime(fpath), fpath))
            except Exception:
                continue

    non_empty_other = [c for c in other_candidates if c[0]]
    if non_empty_other:
        non_empty_other.sort(key=lambda x: x[1], reverse=True)
        return non_empty_other[0][2]

    if valid_canonicals:
        valid_canonicals.sort(key=lambda x: x[1], reverse=True)
        return valid_canonicals[0][2]

    return None


def _init_sqlite_tables():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS eventi (
            id TEXT PRIMARY KEY,
            nome TEXT,
            data_inizio TEXT,
            data_fine TEXT,
            luogo TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS medici (
            id TEXT PRIMARY KEY,
            evento_id TEXT,
            titolo TEXT DEFAULT 'Dott.',
            nome TEXT,
            cognome TEXT,
            ospedale TEXT,
            specializzazione TEXT,
            citta TEXT,
            cellulare TEXT,
            email TEXT,
            prodotti_interesse TEXT,
            orari_contatto TEXT,
            note TEXT,
            postazione TEXT,
            privacy_accettata INTEGER,
            data_ora_inserimento TEXT,
            firma_base64 TEXT,
            evento_nome TEXT,
            evento_luogo TEXT,
            data_importazione TEXT
        )
    ''')
    try:
        cursor.execute("ALTER TABLE medici ADD COLUMN titolo TEXT DEFAULT 'Dott.'")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()


def _load_records_from_sqlite() -> list[dict]:
    if not os.path.exists(DB_FILE):
        return []
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, evento_id, titolo, nome, cognome, ospedale, specializzazione,
                   citta, cellulare, email, prodotti_interesse, orari_contatto,
                   note, postazione, privacy_accettata, data_ora_inserimento,
                   firma_base64, evento_nome, evento_luogo, data_importazione
            FROM medici
            ORDER BY data_ora_inserimento DESC
        ''')
        rows = cursor.fetchall()
        conn.close()
        medici = []
        for row in rows:
            medici.append({
                'id': row[0],
                'evento_id': row[1] or '',
                'titolo': row[2] or 'Dott.',
                'nome': row[3] or '',
                'cognome': row[4] or '',
                'ospedale': row[5] or '',
                'specializzazione': row[6] or '',
                'citta': row[7] or '',
                'cellulare': row[8] or '',
                'email': row[9] or '',
                'prodotti_interesse': json.loads(row[10]) if row[10] else [],
                'orari_contatto': json.loads(row[11]) if row[11] else [],
                'note': row[12] or '',
                'postazione': row[13] or '',
                'privacy_accettata': bool(row[14]),
                'data_ora_inserimento': row[15] or '',
                'firma_base64': row[16],
                'evento_nome': row[17] or '',
                'evento_luogo': row[18] or '',
                'data_importazione': row[19] or ''
            })
        return medici
    except Exception:
        return []


def _sync_json_to_sqlite(archive_data: dict):
    """Mantiene il file SQLite sincronizzato con il database JSON principale."""
    _init_sqlite_tables()
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM medici')
    cursor.execute('DELETE FROM eventi')

    for ev_key, ev in (archive_data.get('eventi') or {}).items():
        if isinstance(ev, dict):
            cursor.execute('''
                INSERT OR REPLACE INTO eventi (id, nome, data_inizio, data_fine, luogo)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                ev.get('id') or ev_key,
                ev.get('nome') or ev_key,
                ev.get('data_inizio') or '',
                ev.get('data_fine') or '',
                ev.get('luogo') or ''
            ))

    for r in archive_data.get('records', []):
        cursor.execute('''
            INSERT OR REPLACE INTO medici (
                id, evento_id, titolo, nome, cognome, ospedale, specializzazione,
                citta, cellulare, email, prodotti_interesse, orari_contatto,
                note, postazione, privacy_accettata, data_ora_inserimento,
                firma_base64, evento_nome, evento_luogo, data_importazione
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            r.get('id') or str(uuid4()),
            r.get('evento_id') or '',
            r.get('titolo') or 'Dott.',
            r.get('nome') or '',
            r.get('cognome') or '',
            r.get('ospedale') or '',
            r.get('specializzazione') or '',
            r.get('citta') or '',
            r.get('cellulare') or '',
            r.get('email') or '',
            json.dumps(r.get('prodotti_interesse') or [], ensure_ascii=False),
            json.dumps(r.get('orari_contatto') or [], ensure_ascii=False),
            r.get('note') or '',
            r.get('postazione') or '',
            1 if r.get('privacy_accettata', True) else 0,
            r.get('data_ora_inserimento') or '',
            r.get('firma_base64'),
            r.get('evento_nome') or '',
            r.get('evento_luogo') or '',
            r.get('data_importazione') or ''
        ))
    conn.commit()
    conn.close()


def save_json_archive(archive_data: dict) -> str:
    """
    Salva immediatamente e atomicamente il database centrale sul file JSON locale
    nella cartella dell'applicazione (archivio_centrale.json e data/archivio_centrale.json).
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    archive_data['versione'] = '2.0'
    archive_data['file_attivo'] = JSON_DB_FILENAME
    if 'data_creazione' not in archive_data or not archive_data['data_creazione']:
        archive_data['data_creazione'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    archive_data['ultimo_salvataggio'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if 'eventi' not in archive_data or not isinstance(archive_data['eventi'], dict):
        archive_data['eventi'] = {}
    if 'records' not in archive_data or not isinstance(archive_data['records'], list):
        archive_data['records'] = []

    _atomic_write_json(ROOT_JSON_DB_FILE, archive_data)
    _atomic_write_json(DATA_JSON_DB_FILE, archive_data)
    _sync_json_to_sqlite(archive_data)
    return ROOT_JSON_DB_FILE


def get_json_archive() -> dict:
    """
    Carica il database JSON locale.
    Se esiste un file JSON compatibile nella cartella dell'applicazione, ricomincia ad usare quello;
    altrimenti ne crea uno nuovo (eventualmente recuperando i record già presenti in SQLite).
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    existing_json = _find_existing_compatible_json()
    if existing_json:
        try:
            with open(existing_json, 'r', encoding='utf-8') as f:
                raw = json.load(f)
            if isinstance(raw, list):
                raw = {'eventi': {}, 'records': raw}
            eventi = raw.get('eventi') if isinstance(raw.get('eventi'), dict) else {}
            if not eventi and isinstance(raw.get('evento'), dict):
                ev = raw['evento']
                ev_name = ev.get('nome') or 'Evento'
                eventi[ev_name] = ev
            records = raw.get('records', [])
            data_creazione = raw.get('data_creazione') or raw.get('data_ora_creazione') or raw.get('ultimo_salvataggio') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            archive = {
                'versione': '2.0',
                'file_attivo': JSON_DB_FILENAME,
                'file_sorgente': os.path.basename(existing_json),
                'data_creazione': data_creazione,
                'ultimo_salvataggio': raw.get('ultimo_salvataggio') or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'eventi': eventi,
                'records': records
            }
            if not os.path.exists(ROOT_JSON_DB_FILE) or not os.path.exists(DATA_JSON_DB_FILE) or os.path.abspath(existing_json) not in (ROOT_JSON_DB_FILE, DATA_JSON_DB_FILE):
                save_json_archive(archive)
            else:
                _sync_json_to_sqlite(archive)
            return archive
        except Exception as e:
            print(f"Avviso: lettura {existing_json} fallita ({e}), creazione nuovo archivio JSON.")

    # Nessun file JSON trovato: controlla se c'erano dati in SQLite, altrimenti crea nuovo archivio vuoto con data creazione esplicita
    sqlite_records = _load_records_from_sqlite()
    eventi_map = {}
    for r in sqlite_records:
        ev_n = r.get('evento_nome')
        if ev_n and ev_n not in eventi_map:
            eventi_map[ev_n] = {
                'id': r.get('evento_id') or str(uuid4()),
                'nome': ev_n,
                'data_inizio': '',
                'data_fine': '',
                'luogo': r.get('evento_luogo') or ''
            }

    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    new_archive = {
        'versione': '2.0',
        'file_attivo': JSON_DB_FILENAME,
        'file_sorgente': JSON_DB_FILENAME,
        'data_creazione': now_str,
        'ultimo_salvataggio': now_str,
        'eventi': eventi_map,
        'records': sqlite_records
    }
    save_json_archive(new_archive)
    return new_archive


def init_db():
    """Inizializza il database JSON locale (e la tabella SQLite sincronizzata)."""
    _init_sqlite_tables()
    get_json_archive()


def _normalize_cellulare(cell: Any) -> str:
    """Estrae solo le cifre; se inizia con 0039 e ha > 10 cifre rimuove 0039; se inizia con 39 e ha > 10 cifre rimuove 39."""
    digits = ''.join(c for c in str(cell or '') if c.isdigit())
    if digits.startswith('0039') and len(digits) > 10:
        digits = digits[4:]
    elif digits.startswith('39') and len(digits) > 10:
        digits = digits[2:]
    return digits


def _normalize_nome_cognome(nome: Any, cognome: Any) -> str:
    """Normalizza nome e cognome: strip().lower() con spazi multipli collassati."""
    n = ' '.join(str(nome or '').strip().lower().split())
    c = ' '.join(str(cognome or '').strip().lower().split())
    if not n and not c:
        return ''
    return f"{n} {c}".strip()


def _normalize_email(email: Any) -> str:
    """Normalizza email: strip().lower()."""
    return str(email or '').strip().lower()


def _normalize_evento(evento: Any) -> str:
    """Normalizza nome evento: strip().lower()."""
    return ' '.join(str(evento or '').strip().lower().split())


def import_json_batch(json_data: Any) -> dict:
    """
    Importa un batch di dati JSON nel database locale JSON con deduplicazione intelligente
    e anti-doppioni avanzato (4 regole ordinate + confronto arricchimento).
    """
    archive = get_json_archive()
    records_list = archive.get('records', [])
    eventi_map = archive.get('eventi', {})

    if isinstance(json_data, list):
        evento = {}
        incoming_records = json_data
    elif isinstance(json_data, dict):
        evento = json_data.get('evento', {}) if isinstance(json_data.get('evento'), dict) else {}
        incoming_records = json_data.get('records', [])
        if not isinstance(incoming_records, list):
            incoming_records = []
    else:
        return {
            'nuovi': 0,
            'aggiornati': 0,
            'duplicati_saltati': 0,
            'duplicati': 0,
            'totale_file': 0,
            'totale_archivio': len(records_list),
            'dettaglio_duplicati': []
        }

    evento_id = evento.get('id') or str(uuid4())
    evento_nome = evento.get('nome') or 'Evento'
    evento_data_inizio = evento.get('data_inizio') or ''
    evento_data_fine = evento.get('data_fine') or ''
    evento_luogo = evento.get('luogo') or ''

    if evento_nome:
        eventi_map[evento_nome] = {
            'id': evento_id,
            'nome': evento_nome,
            'data_inizio': evento_data_inizio,
            'data_fine': evento_data_fine,
            'luogo': evento_luogo
        }

    n_nuovi = 0
    n_aggiornati = 0
    n_saltati = 0
    dettaglio_duplicati: list[dict] = []
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    for record in incoming_records:
        if not isinstance(record, dict):
            continue

        record_id = str(record.get('id') or '').strip()
        rec_evento_nome = str(record.get('evento_nome') or evento_nome or '').strip()
        rec_evento_luogo = str(record.get('evento_luogo') or evento_luogo or '').strip()

        in_email = _normalize_email(record.get('email'))
        in_phone = _normalize_cellulare(record.get('cellulare'))
        in_nc = _normalize_nome_cognome(record.get('nome'), record.get('cognome'))
        in_ev = _normalize_evento(rec_evento_nome)

        match_index = None
        motivo = ""

        # Regola 1: Stesso id (UUID) — match globale su id (se presente e non vuoto)
        if record_id:
            for idx, ex in enumerate(records_list):
                if str(ex.get('id') or '').strip() == record_id:
                    match_index = idx
                    motivo = "Stesso ID"
                    break

        # Regola 2: Stessa email normalizzata nello stesso evento_nome
        if match_index is None and in_email:
            for idx, ex in enumerate(records_list):
                ex_ev = _normalize_evento(ex.get('evento_nome') or evento_nome)
                ex_email = _normalize_email(ex.get('email'))
                if ex_ev == in_ev and ex_email and ex_email == in_email:
                    match_index = idx
                    raw_email = str(record.get('email') or '').strip()
                    motivo = f"Stessa email ({raw_email})"
                    break

        # Regola 3: Stesso cellulare normalizzato nello stesso evento_nome
        if match_index is None and in_phone:
            for idx, ex in enumerate(records_list):
                ex_ev = _normalize_evento(ex.get('evento_nome') or evento_nome)
                ex_phone = _normalize_cellulare(ex.get('cellulare'))
                if ex_ev == in_ev and ex_phone and ex_phone == in_phone:
                    match_index = idx
                    raw_cell = str(record.get('cellulare') or '').strip()
                    motivo = f"Stesso cellulare ({raw_cell})"
                    break

        # Regola 4: Stesso nome + cognome normalizzati nello stesso evento_nome
        if match_index is None and in_nc:
            for idx, ex in enumerate(records_list):
                ex_ev = _normalize_evento(ex.get('evento_nome') or evento_nome)
                ex_nc = _normalize_nome_cognome(ex.get('nome'), ex.get('cognome'))
                if ex_ev == in_ev and ex_nc and ex_nc == in_nc:
                    match_index = idx
                    motivo = "Stesso nome e cognome nello stesso evento"
                    break

        if match_index is not None:
            existing_rec = records_list[match_index]
            target_id = existing_rec.get('id') or record_id or str(uuid4())

            # Campi testuali da controllare
            fields_to_check = [
                'ospedale', 'specializzazione', 'citta', 'cellulare',
                'email', 'note', 'titolo', 'nome', 'cognome', 'postazione'
            ]

            # Valutazione arricchimento / nuove informazioni:
            has_new_signature = bool(record.get('firma_base64')) and not bool(existing_rec.get('firma_base64'))

            has_filled_empty_fields = any(
                not str(existing_rec.get(k) or '').strip() and bool(str(record.get(k) or '').strip())
                for k in fields_to_check
            )

            ex_prod = [str(p) for p in (existing_rec.get('prodotti_interesse') or []) if p]
            in_prod = [str(p) for p in (record.get('prodotti_interesse') or []) if p]
            has_new_prod = any(p not in ex_prod for p in in_prod)

            ex_orari = [str(o) for o in (existing_rec.get('orari_contatto') or []) if o]
            in_orari = [str(o) for o in (record.get('orari_contatto') or []) if o]
            has_new_orari = any(o not in ex_orari for o in in_orari)

            has_changed_fields = any(
                bool(str(record.get(k) or '').strip()) and str(record.get(k) or '').strip() != str(existing_rec.get(k) or '').strip()
                for k in fields_to_check
            )

            in_dt_str = str(record.get('data_ora_inserimento') or '')
            ex_dt_str = str(existing_rec.get('data_ora_inserimento') or '')
            is_newer = (in_dt_str > ex_dt_str) if (in_dt_str and ex_dt_str) else bool(in_dt_str and not ex_dt_str)

            should_update = (
                has_new_signature or
                has_filled_empty_fields or
                has_new_prod or
                has_new_orari or
                (is_newer and has_changed_fields)
            )

            titolo_val = record.get('titolo') or existing_rec.get('titolo') or 'Dott.'
            nome_val = record.get('nome') or existing_rec.get('nome') or ''
            cognome_val = record.get('cognome') or existing_rec.get('cognome') or ''
            nome_medico = f"{titolo_val} {nome_val} {cognome_val}".strip() or "Medico"

            if should_update:
                merged_rec = dict(existing_rec)
                merged_rec['id'] = target_id

                for k in fields_to_check:
                    val = record.get(k)
                    if val is not None and str(val).strip():
                        merged_rec[k] = val

                merged_rec['prodotti_interesse'] = list(dict.fromkeys(ex_prod + in_prod))
                merged_rec['orari_contatto'] = list(dict.fromkeys(ex_orari + in_orari))

                if record.get('firma_base64'):
                    merged_rec['firma_base64'] = record.get('firma_base64')

                if is_newer or not existing_rec.get('data_ora_inserimento'):
                    merged_rec['data_ora_inserimento'] = record.get('data_ora_inserimento') or now_str

                merged_rec['evento_nome'] = rec_evento_nome or existing_rec.get('evento_nome') or evento_nome
                merged_rec['evento_luogo'] = rec_evento_luogo or existing_rec.get('evento_luogo') or evento_luogo
                merged_rec['data_importazione'] = now_str

                records_list[match_index] = merged_rec
                n_aggiornati += 1
                azione = "aggiornato"
            else:
                n_saltati += 1
                azione = "saltato"

            dettaglio_duplicati.append({
                "nome_medico": nome_medico,
                "motivo": motivo,
                "azione": azione,
                "evento": rec_evento_nome or existing_rec.get('evento_nome') or evento_nome
            })

        else:
            final_id = record_id or str(uuid4())
            titolo_val = record.get('titolo') or 'Dott.'
            nome_val = record.get('nome') or ''
            cognome_val = record.get('cognome') or ''
            in_prod = [str(p) for p in (record.get('prodotti_interesse') or []) if p]
            in_orari = [str(o) for o in (record.get('orari_contatto') or []) if o]

            normalized_rec = {
                'id': final_id,
                'evento_id': evento_id,
                'titolo': titolo_val,
                'nome': nome_val,
                'cognome': cognome_val,
                'ospedale': record.get('ospedale') or '',
                'specializzazione': record.get('specializzazione') or '',
                'citta': record.get('citta') or '',
                'cellulare': record.get('cellulare') or '',
                'email': record.get('email') or '',
                'prodotti_interesse': in_prod,
                'orari_contatto': in_orari,
                'note': record.get('note') or '',
                'postazione': record.get('postazione') or '',
                'privacy_accettata': bool(record.get('privacy_accettata', True)),
                'data_ora_inserimento': record.get('data_ora_inserimento') or now_str,
                'firma_base64': record.get('firma_base64') or None,
                'evento_nome': rec_evento_nome or evento_nome,
                'evento_luogo': rec_evento_luogo or evento_luogo,
                'data_importazione': now_str
            }
            records_list.append(normalized_rec)
            n_nuovi += 1

    archive['eventi'] = eventi_map
    archive['records'] = records_list
    save_json_archive(archive)

    return {
        'nuovi': n_nuovi,
        'aggiornati': n_aggiornati,
        'duplicati_saltati': n_saltati,
        'duplicati': n_aggiornati + n_saltati,
        'totale_file': len(incoming_records),
        'totale_archivio': len(records_list),
        'dettaglio_duplicati': dettaglio_duplicati
    }


def delete_medico_by_id(record_id: str) -> bool:
    """Elimina un medico dal database JSON locale e sincronizza."""
    archive = get_json_archive()
    records = archive.get('records', [])
    init_len = len(records)
    records = [r for r in records if r.get('id') != record_id]
    if len(records) == init_len:
        return False
    archive['records'] = records
    save_json_archive(archive)
    return True


def delete_medici_batch(record_ids: list[str]) -> int:
    """Elimina più medici dal database JSON locale in un'unica operazione atomica."""
    if not record_ids:
        return 0
    id_set = set(record_ids)
    archive = get_json_archive()
    records = archive.get('records', [])
    init_len = len(records)
    records = [r for r in records if r.get('id') not in id_set]
    deleted_count = init_len - len(records)
    if deleted_count > 0:
        archive['records'] = records
        save_json_archive(archive)
    return deleted_count


def update_medico(record_id: str, updated_data: dict) -> Optional[dict]:
    """Aggiorna i dati di un medico esistente e salva immediatamente il database JSON."""
    archive = get_json_archive()
    records = archive.get('records', [])
    found = False
    updated_record = None

    for idx, r in enumerate(records):
        if r.get('id') == record_id:
            merged = dict(r)
            for k, v in updated_data.items():
                if k != 'id':
                    merged[k] = v
            records[idx] = merged
            updated_record = merged
            found = True
            break

    if not found:
        return None

    archive['records'] = records
    save_json_archive(archive)
    return updated_record


def get_medico_by_id(record_id: str) -> Optional[dict]:
    """Cerca un singolo medico direttamente per UUID/ID nel database JSON."""
    archive = get_json_archive()
    for r in archive.get('records', []):
        if r.get('id') == record_id:
            return r
    return None


def get_all_medici(search: str = None, evento: str = None, specializzazione: str = None, citta: str = None) -> list[dict]:
    """Recupera tutti i medici dal database JSON con filtri dinamici."""
    archive = get_json_archive()
    records = list(archive.get('records', []))

    if search:
        q = search.strip().lower()
        records = [
            r for r in records
            if q in (r.get('nome') or '').lower()
            or q in (r.get('cognome') or '').lower()
            or q in (r.get('email') or '').lower()
            or q in (r.get('cellulare') or '').lower()
            or q in (r.get('ospedale') or '').lower()
            or q in (r.get('specializzazione') or '').lower()
            or q in (r.get('citta') or '').lower()
        ]

    if evento:
        ev_q = evento.strip().lower()
        records = [r for r in records if ev_q in (r.get('evento_nome') or '').lower()]

    if specializzazione:
        sp_q = specializzazione.strip().lower()
        records = [r for r in records if sp_q in (r.get('specializzazione') or '').lower()]

    if citta:
        ci_q = citta.strip().lower()
        records = [r for r in records if ci_q in (r.get('citta') or '').lower()]

    records.sort(key=lambda r: r.get('data_ora_inserimento') or '', reverse=True)
    return records


def get_stats() -> dict:
    """Recupera statistiche sul database JSON locale."""
    archive = get_json_archive()
    records = archive.get('records', [])

    medici_per_evento = {}
    spec_counts = {}
    citta_counts = {}

    for r in records:
        ev = (r.get('evento_nome') or '').strip()
        if ev:
            medici_per_evento[ev] = medici_per_evento.get(ev, 0) + 1

        sp = (r.get('specializzazione') or '').strip()
        if sp:
            spec_counts[sp] = spec_counts.get(sp, 0) + 1

        ci = (r.get('citta') or '').strip()
        if ci:
            citta_counts[ci] = citta_counts.get(ci, 0) + 1

    medici_per_evento = dict(sorted(medici_per_evento.items(), key=lambda x: x[1], reverse=True))
    top_specializzazioni = dict(sorted(spec_counts.items(), key=lambda x: x[1], reverse=True)[:5])
    top_citta = dict(sorted(citta_counts.items(), key=lambda x: x[1], reverse=True)[:5])

    size_bytes = os.path.getsize(ROOT_JSON_DB_FILE) if os.path.exists(ROOT_JSON_DB_FILE) else 0

    return {
        'totale_eventi': len(medici_per_evento),
        'totale_medici': len(records),
        'medici_per_evento': medici_per_evento,
        'top_specializzazioni': top_specializzazioni,
        'top_citta': top_citta,
        'db_file': JSON_DB_FILENAME,
        'db_path': ROOT_JSON_DB_FILE,
        'data_creazione': archive.get('data_creazione', ''),
        'ultimo_salvataggio': archive.get('ultimo_salvataggio', ''),
        'dimensione_bytes': size_bytes
    }


def get_central_db_status() -> dict:
    archive = get_json_archive()
    size_bytes = os.path.getsize(ROOT_JSON_DB_FILE) if os.path.exists(ROOT_JSON_DB_FILE) else 0
    return {
        'status': 'ok',
        'modalita': 'file_json_locale_immediato',
        'file_nome': JSON_DB_FILENAME,
        'file_percorso': ROOT_JSON_DB_FILE,
        'file_sorgente': archive.get('file_sorgente', JSON_DB_FILENAME),
        'data_creazione': archive.get('data_creazione', ''),
        'totale_medici': len(archive.get('records', [])),
        'totale_eventi': len({r.get('evento_nome') for r in archive.get('records', []) if r.get('evento_nome')}),
        'ultimo_salvataggio': archive.get('ultimo_salvataggio', ''),
        'dimensione_bytes': size_bytes
    }


def generate_csv_data(medici: list[dict]) -> str:
    """Genera una stringa CSV formattata per Excel italiano."""
    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')

    writer.writerow([
        'ID', 'Titolo', 'Nome', 'Cognome', 'Ospedale', 'Specializzazione',
        'Città', 'Cellulare', 'Email', 'Prodotti d\'interesse', 'Orari di contatto',
        'Note', 'Postazione', 'Privacy Accettata', 'Data e Ora Inserimento',
        'Nome Evento', 'Luogo Evento'
    ])

    for medico in medici:
        writer.writerow([
            medico.get('id', ''),
            medico.get('titolo', 'Dott.'),
            medico.get('nome', ''),
            medico.get('cognome', ''),
            medico.get('ospedale', ''),
            medico.get('specializzazione', ''),
            medico.get('citta', ''),
            medico.get('cellulare', ''),
            medico.get('email', ''),
            ', '.join([str(p) for p in (medico.get('prodotti_interesse') or [])]),
            ', '.join([str(o) for o in (medico.get('orari_contatto') or [])]),
            medico.get('note', ''),
            medico.get('postazione', ''),
            'Sì' if medico.get('privacy_accettata') else 'No',
            medico.get('data_ora_inserimento', ''),
            medico.get('evento_nome', ''),
            medico.get('evento_luogo', '')
        ])

    return output.getvalue()
