"""
Prendi_info - Multipart Form Data Parser
Permette di effettuare il parsing di richieste multipart/form-data (upload loghi, file JSON)
utilizzando esclusivamente la libreria standard di Python (email.parser.BytesParser),
garantendo la piena compatibilità con Python 3.8, 3.9, 3.10, 3.11, 3.12, 3.13 e 3.14+
senza dipendere dal modulo 'cgi' (deprecato e rimosso a partire da Python 3.13).
"""
from __future__ import annotations
import io
from email.parser import BytesParser
from email.policy import default
from typing import Dict, List, Any, Optional


class UploadedItem:
    def __init__(self, filename: Optional[str], content: bytes):
        self.filename = filename
        self.content = content
        self.file = io.BytesIO(content) if content is not None else None
        try:
            self.value = content.decode("utf-8") if content is not None else ""
        except Exception:
            self.value = ""


def parse_multipart_form(headers: Any, rfile: Any) -> Dict[str, Any]:
    """
    Legge lo stream rfile e costruisce un dizionario compatibile con cgi.FieldStorage.
    Se un campo contiene più file (es. files[]), restituisce una lista di UploadedItem.
    """
    content_type = headers.get("Content-Type", "")
    content_length = int(headers.get("Content-Length", 0))
    if content_length > 0:
        body = rfile.read(content_length)
    else:
        body = rfile.read()

    header_block = f"Content-Type: {content_type}\r\n\r\n".encode("latin-1")
    msg = BytesParser(policy=default).parsebytes(header_block + body)

    form: Dict[str, Any] = {}
    if msg.is_multipart():
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if not name:
                continue
            filename = part.get_filename()
            payload = part.get_payload(decode=True)
            if payload is None:
                content = part.get_content()
                payload = content.encode("utf-8") if isinstance(content, str) else content
            if payload is None:
                payload = b""

            item = UploadedItem(filename=filename, content=payload)
            if name not in form:
                form[name] = item
            else:
                if not isinstance(form[name], list):
                    form[name] = [form[name]]
                form[name].append(item)
    return form
