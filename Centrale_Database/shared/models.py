from __future__ import annotations
from typing import Optional, List, Any
import uuid
from datetime import datetime

try:
    from pydantic import BaseModel, Field
except ImportError:
    # Fallback Zero-Dipendenze se pydantic non è installato sul computer
    class _FieldDefault:
        def __init__(self, default=None, default_factory=None):
            self.default = default
            self.default_factory = default_factory

    def Field(default=None, default_factory=None, **kwargs):
        return _FieldDefault(default=default, default_factory=default_factory)

    class BaseModel:
        def __init__(self, **kwargs):
            for cls_attr in dir(self.__class__):
                if cls_attr.startswith('_') or callable(getattr(self.__class__, cls_attr)):
                    continue
                val = getattr(self.__class__, cls_attr)
                if isinstance(val, _FieldDefault):
                    if val.default_factory is not None:
                        setattr(self, cls_attr, val.default_factory())
                    else:
                        setattr(self, cls_attr, val.default)
                else:
                    setattr(self, cls_attr, val)
            for k, v in kwargs.items():
                setattr(self, k, v)

        def model_dump(self) -> dict:
            out = {}
            for k, v in self.__dict__.items():
                if hasattr(v, 'model_dump'):
                    out[k] = v.model_dump()
                elif isinstance(v, list):
                    out[k] = [x.model_dump() if hasattr(x, 'model_dump') else x for x in v]
                else:
                    out[k] = v
            return out


class EventConfig(BaseModel):
    nome: str = "Congresso Medico Nazionale"
    data_inizio: str = "2026-11-15"
    data_fine: str = "2026-11-18"
    luogo: str = "Milano Convention Centre"


class FasciaOraria(BaseModel):
    id: str = "m1"
    label: str = "Mattina 1 (08:30 - 10:30)"


DEFAULT_PRIVACY_TEXT = (
    "Ai sensi del Regolamento UE 2016/679 (GDPR) e della normativa italiana vigente in materia di protezione dei dati personali, "
    "i dati raccolti verranno trattati esclusivamente per ricontattare il medico per informazioni scientifiche, documentazione clinica "
    "e visite degli Informatori Scientifici del Farmaco (ISF). I dati saranno trattati con la massima riservatezza e non saranno ceduti a terzi. "
    "In qualsiasi momento e' possibile richiedere l'accesso, la rettifica o la cancellazione dei dati registrati."
)


class AppConfig(BaseModel):
    evento: EventConfig = Field(default_factory=EventConfig)
    logo_path: str = 'config/logo.png'
    postazione_default: str = 'Postazione 1'
    prodotti_interesse: List[str] = Field(default_factory=lambda: [
        'Cardiologia',
        'Oncologia',
        'Neurologia',
        'Medicina Generale',
        'Gastroenterologia'
    ])
    fasce_orarie: List[FasciaOraria] = Field(default_factory=lambda: [
        FasciaOraria(id='m1', label='Mattina 1 (08:30 - 10:30)'),
        FasciaOraria(id='m2', label='Mattina 2 (10:30 - 13:00)'),
        FasciaOraria(id='p1', label='Pomeriggio 1 (14:00 - 16:30)'),
        FasciaOraria(id='p2', label='Pomeriggio 2 (16:30 - 19:00)')
    ])
    giorni_settimana: List[str] = Field(default_factory=lambda: [
        'Lunedì',
        'Martedì',
        'Mercoledì',
        'Giovedì',
        'Venerdì',
        'Sabato',
        'Domenica'
    ])
    titolare_trattamento: str = 'Azienda Farmaceutica S.p.A.'
    informativa_privacy: str = DEFAULT_PRIVACY_TEXT


class MedicoRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    titolo: str = 'Dott.'  # 'Dott.' oppure 'Dott.ssa'
    nome: str = ''
    cognome: str = ''
    ospedale: str = ''
    specializzazione: str = ''
    citta: str = ''
    cellulare: str = ''
    email: str = ''
    prodotti_interesse: List[str] = Field(default_factory=list)
    orari_contatto: List[str] = Field(default_factory=list)  # es: ['Lunedì_m1', 'Martedì_p2']
    note: str = ''
    postazione: str = ''
    privacy_accettata: bool = True
    data_ora_inserimento: str = Field(default_factory=lambda: datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    firma_base64: Optional[str] = None  # stringa base64 png
    evento_nome: str = ''
    evento_luogo: str = ''


class MedicoRecordList(BaseModel):
    evento: EventConfig = Field(default_factory=EventConfig)
    versione_export: str = '2.0'
    data_export: str = Field(default_factory=lambda: datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    records: List[MedicoRecord] = Field(default_factory=list)
