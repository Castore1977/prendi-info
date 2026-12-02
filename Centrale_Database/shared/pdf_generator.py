from __future__ import annotations
from typing import List, Optional
import sys
import base64
import os
import io
import tempfile
from datetime import datetime

try:
    from fpdf import FPDF
    HAS_FPDF = True
except ImportError:
    _vendor_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'vendor'))
    if os.path.exists(_vendor_dir) and _vendor_dir not in sys.path:
        sys.path.insert(0, _vendor_dir)
    try:
        from fpdf import FPDF
        HAS_FPDF = True
    except ImportError:
        HAS_FPDF = False
        FPDF = object

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from shared.models import AppConfig, MedicoRecord

APP_BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


_ACCENT_REPLACEMENTS = {
    'à': "a'", 'è': "e'", 'é': "e'", 'ì': "i'", 'ò': "o'", 'ù': "u'",
    'À': "A'", 'È': "E'", 'É': "E'", 'Ì': "I'", 'Ò': "O'", 'Ù': "U'",
    '’': "'", '‘': "'", '“': '"', '”': '"', '–': '-', '—': '-'
}


def _replace_accents(text: str) -> str:
    if not text:
        return ""
    for k, v in _ACCENT_REPLACEMENTS.items():
        text = text.replace(k, v)
    return text


def _build_minimal_pdf(lines: List[str]) -> bytes:
    """Generatore PDF nativo zero-dipendenze (standard PDF 1.4) se fpdf2 non è installato."""
    clean_lines = []
    for line in lines:
        s = _replace_accents(line or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        s = s.encode("ascii", errors="replace").decode("ascii")
        clean_lines.append(s)

    content_ops = ["BT", "/F1 10 Tf", "40 800 Td", "14 TL"]
    for idx, l in enumerate(clean_lines[:50]):
        if idx == 0:
            content_ops.append(f"({l}) Tj")
        else:
            content_ops.append(f"T* ({l}) Tj")
    content_ops.append("ET")
    stream_bytes = "\n".join(content_ops).encode("ascii")

    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream\nendobj\n"
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for o in objs:
        offsets.append(out.tell())
        out.write(o)
    xref_pos = out.tell()
    out.write(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode("ascii"))
    out.write(f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return out.getvalue()


if HAS_FPDF:
    class MedicalPDF(FPDF):
        def __init__(self):
            super().__init__(orientation='P', unit='mm', format='A4')
            self.set_auto_page_break(auto=True, margin=10)
            self.set_margins(12, 8, 12)

        def sanitize(self, text: str) -> str:
            return _replace_accents(text).encode('latin-1', errors='replace').decode('latin-1')

        def draw_header(self, config: AppConfig, title: str = "SCHEDA CONTATTO MEDICO"):
            ev = config.evento

            candidates = [
                config.logo_path if config.logo_path else 'config/logo.png',
                os.path.join(APP_BASE_DIR, config.logo_path if config.logo_path else 'config/logo.png'),
                os.path.join(APP_BASE_DIR, 'config', 'logo.png'),
                'config/logo.png'
            ]
            logo_path = next((p for p in candidates if p and os.path.exists(p)), None)

            if logo_path:
                try:
                    if HAS_PIL:
                        with Image.open(logo_path) as im:
                            orig_w, orig_h = im.size
                    else:
                        orig_w, orig_h = 320, 80
                    aspect = orig_w / max(orig_h, 1)
                    max_w = 48.0
                    max_h = 13.0
                    if aspect >= (max_w / max_h):
                        draw_w = max_w
                        draw_h = max_w / aspect
                    else:
                        draw_h = max_h
                        draw_w = max_h * aspect

                    draw_x = 198.0 - draw_w
                    draw_y = 8.0 + (max_h - draw_h) / 2.0
                    self.image(logo_path, x=draw_x, y=draw_y, w=draw_w, h=draw_h)
                except Exception as e:
                    print(f"Errore caricamento logo in PDF: {e}")

            self.set_xy(12, 8)
            self.set_font('helvetica', 'B', 12)
            self.set_text_color(15, 23, 42)
            self.cell(135, 6, self.sanitize(ev.nome), new_x="LMARGIN", new_y="NEXT")

            self.set_font('helvetica', '', 9)
            self.set_text_color(100, 116, 139)
            self.cell(135, 5, self.sanitize(f"Luogo: {ev.luogo} | Date: {ev.data_inizio} - {ev.data_fine}"), new_x="LMARGIN", new_y="NEXT")

            self.set_y(24)
            self.set_draw_color(226, 232, 240)
            self.set_line_width(0.5)
            self.line(12, 24, 198, 24)

            self.set_y(26)
            self.set_font('helvetica', 'B', 11)
            self.set_text_color(2, 132, 199)
            self.cell(0, 5, title, new_x="LMARGIN", new_y="NEXT")
            self.ln(2)


def generate_scheda_medico_pdf(medico: MedicoRecord, config: AppConfig) -> bytes:
    if not HAS_FPDF:
        return _build_minimal_pdf([
            f"SCHEDA CONTATTO MEDICO - {config.evento.nome}",
            f"Medico: {medico.titolo} {medico.nome} {medico.cognome}",
            f"Ospedale: {medico.ospedale} - Specializzazione: {medico.specializzazione}",
            f"Citta: {medico.citta} - Cellulare: {medico.cellulare} - Email: {medico.email}",
            f"Prodotti: {', '.join(medico.prodotti_interesse)}",
            f"Orari: {', '.join(medico.orari_contatto)}",
            f"Data consenso GDPR: {medico.data_ora_inserimento}"
        ])

    pdf = MedicalPDF()
    pdf.add_page()
    pdf.draw_header(config, title="SCHEDA CONTATTO MEDICO (CONGRESSO / EVENTO)")

    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(203, 213, 225)
    pdf.rect(12, pdf.get_y(), 186, 42, style='FD')

    curr_y = pdf.get_y() + 2
    pdf.set_xy(15, curr_y)
    pdf.set_font('helvetica', 'B', 9)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(90, 5, "DATI DEL MEDICO", new_x="RIGHT", new_y="TOP")
    pdf.cell(90, 5, "RECAPITI E DETTAGLI", new_x="LMARGIN", new_y="NEXT")

    curr_y += 6
    pdf.set_xy(15, curr_y)
    pdf.set_font('helvetica', '', 9)
    tit = medico.titolo or 'Dott.'
    pdf.cell(90, 5, pdf.sanitize(f"Nome e Cognome: {tit} {medico.nome} {medico.cognome}"), new_x="RIGHT", new_y="TOP")
    pdf.cell(90, 5, pdf.sanitize(f"Cellulare: {medico.cellulare or 'Non indicato'}"), new_x="LMARGIN", new_y="NEXT")

    curr_y += 5
    pdf.set_xy(15, curr_y)
    pdf.cell(90, 5, pdf.sanitize(f"Ospedale/Struttura: {medico.ospedale or 'Non indicato'}"), new_x="RIGHT", new_y="TOP")
    pdf.cell(90, 5, pdf.sanitize(f"Email: {medico.email or 'Non indicata'}"), new_x="LMARGIN", new_y="NEXT")

    curr_y += 5
    pdf.set_xy(15, curr_y)
    pdf.cell(90, 5, pdf.sanitize(f"Specializzazione: {medico.specializzazione or 'Non indicata'}"), new_x="RIGHT", new_y="TOP")
    prod_str = ", ".join(medico.prodotti_interesse) if medico.prodotti_interesse else "Non specificati"
    pdf.cell(90, 5, pdf.sanitize(f"Prodotti di interesse: {prod_str}"), new_x="LMARGIN", new_y="NEXT")

    curr_y += 5
    pdf.set_xy(15, curr_y)
    pdf.cell(90, 5, pdf.sanitize(f"Citta': {medico.citta or 'Non indicata'}"), new_x="RIGHT", new_y="TOP")
    postazione_str = medico.postazione or "Non indicata"
    pdf.cell(90, 5, pdf.sanitize(f"Postazione/ISF: {postazione_str}"), new_x="LMARGIN", new_y="NEXT")

    curr_y += 5
    pdf.set_xy(15, curr_y)
    pdf.cell(90, 5, pdf.sanitize(f"Data inserimento: {medico.data_ora_inserimento}"), new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(78)

    pdf.set_font('helvetica', 'B', 10)
    pdf.set_text_color(2, 132, 199)
    pdf.cell(0, 5, "FASCE ORARIE PREFERITE PER IL RICONTATTO / VISITA ISF", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    col_w_slot_label = 38
    col_w_day = 21

    pdf.set_fill_color(224, 242, 254)
    pdf.set_draw_color(186, 230, 253)
    pdf.set_font('helvetica', 'B', 8)
    pdf.set_text_color(3, 105, 161)
    pdf.cell(col_w_slot_label, 6, "Fascia Oraria", border=1, fill=True, align='C')
    for g in config.giorni_settimana:
        pdf.cell(col_w_day, 6, pdf.sanitize(g), border=1, fill=True, align='C')
    pdf.ln()

    for fascia in config.fasce_orarie:
        f_id = fascia.id if hasattr(fascia, 'id') else fascia.get('id', '')
        f_label = fascia.label if hasattr(fascia, 'label') else fascia.get('label', '')
        pdf.set_font('helvetica', 'B', 7)
        pdf.set_text_color(15, 23, 42)
        pdf.set_fill_color(248, 250, 252)
        pdf.cell(col_w_slot_label, 5.5, pdf.sanitize(f_label), border=1, fill=True, align='L')

        pdf.set_font('helvetica', '', 7)
        for g in config.giorni_settimana:
            slot_key = f"{g}_{f_id}"
            is_selected = (slot_key in medico.orari_contatto)
            if is_selected:
                pdf.set_fill_color(220, 252, 231)
                pdf.set_text_color(22, 101, 52)
                pdf.cell(col_w_day, 5.5, "[X] SI", border=1, fill=True, align='C')
            else:
                pdf.set_fill_color(255, 255, 255)
                pdf.set_text_color(148, 163, 184)
                pdf.cell(col_w_day, 5.5, "-", border=1, fill=True, align='C')
        pdf.ln()

    pdf.ln(2)
    if medico.note:
        pdf.set_font('helvetica', 'B', 8)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 4, "Note e richieste specifiche del Medico:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font('helvetica', '', 8)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(186, 4, pdf.sanitize(medico.note), border=1)
        pdf.ln(2)

    pdf.set_font('helvetica', 'B', 8)
    pdf.set_text_color(2, 132, 199)
    pdf.cell(0, 4, "CONSENSO PRIVACY (GDPR REG. UE 2016/679 - NORMATIVA ITALIANA)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 7)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(186, 3.5, pdf.sanitize(config.informativa_privacy), border=1)

    pdf.ln(2)
    start_sign_y = pdf.get_y()
    pdf.set_draw_color(203, 213, 225)
    pdf.set_fill_color(255, 255, 255)
    pdf.rect(12, start_sign_y, 186, 26, style='FD')

    pdf.set_xy(15, start_sign_y + 2)
    pdf.set_font('helvetica', 'B', 8)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(90, 4, f"Data e Ora Consenso: {medico.data_ora_inserimento}", new_x="RIGHT", new_y="TOP")
    pdf.cell(90, 4, "Firma del Medico (Grafometrica/Ottica/Touch):", new_x="LMARGIN", new_y="NEXT")

    if medico.firma_base64:
        try:
            b64 = medico.firma_base64
            if ',' in b64:
                b64 = b64.split(',')[1]
            img_bytes = base64.b64decode(b64)
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
                tf.write(img_bytes)
                temp_sign_path = tf.name

            pdf.image(temp_sign_path, x=105, y=start_sign_y + 5, w=48, h=19)
            try:
                os.remove(temp_sign_path)
            except Exception:
                pass
        except Exception:
            pdf.set_xy(105, start_sign_y + 10)
            pdf.set_font('helvetica', 'I', 8)
            pdf.cell(80, 5, "[Firma digitale acquisita con successo]")
    else:
        pdf.set_xy(105, start_sign_y + 12)
        pdf.set_font('helvetica', 'I', 8)
        pdf.cell(80, 5, "[Firma non apposta]")

    return bytes(pdf.output())


def generate_modulo_bianco_pdf(config: AppConfig) -> bytes:
    if not HAS_FPDF:
        return _build_minimal_pdf([
            f"MODULO RACCOLTA CONTATTO MEDICO - {config.evento.nome}",
            f"Luogo: {config.evento.luogo} | Date: {config.evento.data_inizio} - {config.evento.data_fine}",
            "Nome: ______________________ Cognome: ______________________",
            "Ospedale: __________________ Specializzazione: ______________",
            "Cellulare: _________________ Email: _________________________",
            "Firma per consenso GDPR: ___________________________________"
        ])

    pdf = MedicalPDF()
    pdf.add_page()
    pdf.draw_header(config, title="MODULO RACCOLTA CONTATTO MEDICO (COMPILAZIONE MANUALE A PENNA)")

    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(203, 213, 225)
    pdf.rect(12, pdf.get_y(), 186, 52, style='FD')

    curr_y = pdf.get_y() + 3
    pdf.set_xy(15, curr_y)
    pdf.set_font('helvetica', 'B', 9)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(90, 5, "DATI ANAGRAFICI DEL MEDICO (in stampatello)", new_x="RIGHT", new_y="TOP")
    pdf.cell(90, 5, "RECAPITI E PREFERENZE", new_x="LMARGIN", new_y="NEXT")

    fields = [
        ("Titolo: [  ] Dott.   [  ] Dott.ssa", "Cellulare: ______________________________"),
        ("Nome: _________________________________", "Email: __________________________________"),
        ("Cognome: ______________________________", "Specializzazione: _______________________"),
        ("Ospedale/ASL: ________________________", "Citta' / Prov: __________________________"),
        ("Prodotti / Linee di interesse: __________________________________________________", "")
    ]

    pdf.set_font('helvetica', '', 9)
    for c1, c2 in fields:
        curr_y += 7
        pdf.set_xy(15, curr_y)
        if c2:
            pdf.cell(90, 5, pdf.sanitize(c1), new_x="RIGHT", new_y="TOP")
            pdf.cell(90, 5, pdf.sanitize(c2), new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.cell(180, 5, pdf.sanitize(c1), new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(88)

    pdf.set_font('helvetica', 'B', 10)
    pdf.set_text_color(2, 132, 199)
    pdf.cell(0, 5, "FASCE ORARIE PER VISITA INFORMATORE (Spuntare le caselle di interesse)", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    col_w_slot_label = 38
    col_w_day = 21

    pdf.set_fill_color(224, 242, 254)
    pdf.set_draw_color(186, 230, 253)
    pdf.set_font('helvetica', 'B', 8)
    pdf.set_text_color(3, 105, 161)
    pdf.cell(col_w_slot_label, 6, "Fascia Oraria", border=1, fill=True, align='C')
    for g in config.giorni_settimana:
        pdf.cell(col_w_day, 6, pdf.sanitize(g), border=1, fill=True, align='C')
    pdf.ln()

    for fascia in config.fasce_orarie:
        f_label = fascia.label if hasattr(fascia, 'label') else fascia.get('label', '')
        pdf.set_font('helvetica', 'B', 7)
        pdf.set_text_color(15, 23, 42)
        pdf.set_fill_color(248, 250, 252)
        pdf.cell(col_w_slot_label, 5.5, pdf.sanitize(f_label), border=1, fill=True, align='L')

        pdf.set_font('helvetica', '', 7.5)
        pdf.set_text_color(100, 116, 139)
        pdf.set_fill_color(255, 255, 255)
        for g in config.giorni_settimana:
            pdf.cell(col_w_day, 5.5, "[   ]", border=1, fill=True, align='C')
        pdf.ln()

    pdf.ln(2)
    pdf.set_font('helvetica', 'B', 8)
    pdf.cell(0, 4, "Note e richieste specifiche:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 8)
    pdf.cell(186, 7, "____________________________________________________________________________________________", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(186, 7, "____________________________________________________________________________________________", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.set_font('helvetica', 'B', 8)
    pdf.set_text_color(2, 132, 199)
    pdf.cell(0, 4, "INFORMATIVA PRIVACY (GDPR Reg. UE 2016/679)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 7)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(186, 3.5, pdf.sanitize(config.informativa_privacy), border=1)

    pdf.ln(3)
    start_sign_y = pdf.get_y()
    pdf.set_draw_color(203, 213, 225)
    pdf.rect(12, start_sign_y, 186, 26)

    pdf.set_xy(15, start_sign_y + 3)
    pdf.set_font('helvetica', '', 9)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(90, 6, "[  ] Presto il consenso al trattamento dei dati", new_x="RIGHT", new_y="TOP")
    pdf.cell(90, 6, "Firma del Medico a penna:", new_x="LMARGIN", new_y="NEXT")

    pdf.set_xy(15, start_sign_y + 14)
    pdf.cell(90, 6, "Data: _____ / _____ / 202___", new_x="RIGHT", new_y="TOP")
    pdf.cell(90, 6, "Firma: ____________________________________", new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


def generate_multi_schede_pdf(medici: List[MedicoRecord], config: AppConfig) -> bytes:
    if not HAS_FPDF:
        lines = [f"FASCICOLO MEDICI SELEZIONATI - {config.evento.nome}"]
        for m in medici:
            lines.append(f"- {m.titolo} {m.cognome} {m.nome} | {m.ospedale} ({m.citta}) | {m.cellulare} | {m.email}")
        return _build_minimal_pdf(lines)

    pdf = MedicalPDF()
    for medico in medici:
        pdf.add_page()
        pdf.draw_header(config, title=f"SCHEDA CONTATTO: Dr. {pdf.sanitize(medico.cognome)} {pdf.sanitize(medico.nome)}")

        pdf.set_fill_color(248, 250, 252)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(12, pdf.get_y(), 186, 42, style='FD')

        curr_y = pdf.get_y() + 2
        pdf.set_xy(15, curr_y)
        pdf.set_font('helvetica', 'B', 9)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(90, 5, "DATI DEL MEDICO", new_x="RIGHT", new_y="TOP")
        pdf.cell(90, 5, "RECAPITI E DETTAGLI", new_x="LMARGIN", new_y="NEXT")

        curr_y += 6
        pdf.set_xy(15, curr_y)
        pdf.set_font('helvetica', '', 9)
        tit = medico.titolo or 'Dott.'
        pdf.cell(90, 5, pdf.sanitize(f"Nome e Cognome: {tit} {medico.nome} {medico.cognome}"), new_x="RIGHT", new_y="TOP")
        pdf.cell(90, 5, pdf.sanitize(f"Cellulare: {medico.cellulare or 'Non indicato'}"), new_x="LMARGIN", new_y="NEXT")

        curr_y += 5
        pdf.set_xy(15, curr_y)
        pdf.cell(90, 5, pdf.sanitize(f"Ospedale/Struttura: {medico.ospedale or 'Non indicato'}"), new_x="RIGHT", new_y="TOP")
        pdf.cell(90, 5, pdf.sanitize(f"Email: {medico.email or 'Non indicata'}"), new_x="LMARGIN", new_y="NEXT")

        curr_y += 5
        pdf.set_xy(15, curr_y)
        pdf.cell(90, 5, pdf.sanitize(f"Specializzazione: {medico.specializzazione or 'Non indicata'}"), new_x="RIGHT", new_y="TOP")
        prod_str = ", ".join(medico.prodotti_interesse) if medico.prodotti_interesse else "Non specificati"
        pdf.cell(90, 5, pdf.sanitize(f"Prodotti di interesse: {prod_str}"), new_x="LMARGIN", new_y="NEXT")

        curr_y += 5
        pdf.set_xy(15, curr_y)
        pdf.cell(90, 5, pdf.sanitize(f"Citta': {medico.citta or 'Non indicata'}"), new_x="RIGHT", new_y="TOP")
        postazione_str = medico.postazione or "Non indicata"
        pdf.cell(90, 5, pdf.sanitize(f"Postazione/ISF: {postazione_str}"), new_x="LMARGIN", new_y="NEXT")

        curr_y += 5
        pdf.set_xy(15, curr_y)
        pdf.cell(90, 5, pdf.sanitize(f"Data inserimento: {medico.data_ora_inserimento}"), new_x="LMARGIN", new_y="NEXT")

        pdf.set_y(78)

        pdf.set_font('helvetica', 'B', 10)
        pdf.set_text_color(2, 132, 199)
        pdf.cell(0, 5, "FASCE ORARIE PREFERITE PER IL RICONTATTO / VISITA ISF", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

        col_w_slot_label = 38
        col_w_day = 21

        pdf.set_fill_color(224, 242, 254)
        pdf.set_draw_color(186, 230, 253)
        pdf.set_font('helvetica', 'B', 8)
        pdf.set_text_color(3, 105, 161)
        pdf.cell(col_w_slot_label, 6, "Fascia Oraria", border=1, fill=True, align='C')
        for g in config.giorni_settimana:
            pdf.cell(col_w_day, 6, pdf.sanitize(g), border=1, fill=True, align='C')
        pdf.ln()

        for fascia in config.fasce_orarie:
            f_id = fascia.id if hasattr(fascia, 'id') else fascia.get('id', '')
            f_label = fascia.label if hasattr(fascia, 'label') else fascia.get('label', '')
            pdf.set_font('helvetica', 'B', 7)
            pdf.set_text_color(15, 23, 42)
            pdf.set_fill_color(248, 250, 252)
            pdf.cell(col_w_slot_label, 5.5, pdf.sanitize(f_label), border=1, fill=True, align='L')

            pdf.set_font('helvetica', '', 7)
            for g in config.giorni_settimana:
                slot_key = f"{g}_{f_id}"
                is_selected = (slot_key in medico.orari_contatto)
                if is_selected:
                    pdf.set_fill_color(220, 252, 231)
                    pdf.set_text_color(22, 101, 52)
                    pdf.cell(col_w_day, 5.5, "[X] SI", border=1, fill=True, align='C')
                else:
                    pdf.set_fill_color(255, 255, 255)
                    pdf.set_text_color(148, 163, 184)
                    pdf.cell(col_w_day, 5.5, "-", border=1, fill=True, align='C')
            pdf.ln()

        pdf.ln(3)
        start_sign_y = pdf.get_y()
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(12, start_sign_y, 186, 24)
        pdf.set_xy(15, start_sign_y + 2)
        pdf.set_font('helvetica', 'B', 8)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(90, 4, f"Data Consenso: {medico.data_ora_inserimento}", new_x="RIGHT", new_y="TOP")
        pdf.cell(90, 4, "Firma del Medico:", new_x="LMARGIN", new_y="NEXT")

        if medico.firma_base64:
            try:
                b64 = medico.firma_base64
                if ',' in b64:
                    b64 = b64.split(',')[1]
                img_bytes = base64.b64decode(b64)
                with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
                    tf.write(img_bytes)
                    temp_sign_path = tf.name
                pdf.image(temp_sign_path, x=105, y=start_sign_y + 4, w=45, h=18)
                try:
                    os.remove(temp_sign_path)
                except Exception:
                    pass
            except Exception:
                pass

    return bytes(pdf.output())
