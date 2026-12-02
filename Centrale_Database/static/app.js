// Prendi_info - Logica Database Centrale & Statistiche (Modalità Ibrida Server + Standalone File JSON)
document.addEventListener('DOMContentLoaded', () => {
    let allMedici = [];
    let filteredMedici = [];
    let selectedIds = new Set();
    let selectedFiles = [];
    let appConfig = null;
    let isServerMode = false;
    let fileSystemHandle = null; // FileSystemFileHandle per scrittura diretta su archivio_centrale.json
    let modalSelectedSlots = new Set(); // Fasce orarie selezionate nel modal di modifica

    const STORAGE_KEY_MEDICI = 'prendi_info_centrale_medici_v2';
    const STORAGE_KEY_CONFIG = 'prendi_info_centrale_config_v2';

    const DEFAULT_PRIVACY = (
        "Ai sensi degli artt. 13 e 14 del Regolamento UE 2016/679 (GDPR), "
        + "La informiamo che i dati personali da Lei forniti in occasione del presente evento congressuale "
        + "saranno trattati nel rispetto della normativa vigente. "
        + "Il trattamento è finalizzato esclusivamente a: (1) ricontatto professionale post-evento e invio "
        + "di documentazione scientifica; (2) pianificazione di incontri informativi negli orari indicati. "
        + "Con la sottoscrizione mediante firma grafometrica, l'interessato dichiara di aver letto l'informativa "
        + "e presta il consenso al trattamento dei dati."
    );

    const DEFAULT_CONFIG = {
        evento: {
            nome: "Congresso Medico Nazionale",
            data_inizio: "2026-06-14",
            data_fine: "2026-06-16",
            luogo: "Milano Convention Centre"
        },
        logo_path: "config/logo.png",
        postazione_default: "Stand 1",
        prodotti_interesse: [
            "CardioPlus 50mg",
            "NeuroVasc Retard",
            "ImmunoShield Pro",
            "GastroProtect 20mg",
            "Dermacare Ultra"
        ],
        fasce_orarie: [
            "08:00 - 10:00",
            "10:00 - 12:00",
            "12:00 - 14:00",
            "14:00 - 16:00",
            "16:00 - 18:00",
            "18:00 - 20:00"
        ],
        giorni_settimana: [
            "Lunedì",
            "Martedì",
            "Mercoledì",
            "Giovedì",
            "Venerdì"
        ],
        titolare_trattamento: {
            ragione_sociale: "BioPharma Italia S.p.A.",
            indirizzo: "Via delle Scienze 42, 20100 Milano (MI)",
            email_dpo: "dpo@biopharma-italia.it"
        },
        informativa_privacy: DEFAULT_PRIVACY
    };

    // DOM Elements
    const statEventiEl = document.getElementById('stat-eventi');
    const statMediciEl = document.getElementById('stat-medici');
    const statDbFilenameEl = document.getElementById('stat-db-filename');
    const statDbCreatedEl = document.getElementById('stat-db-created');
    const statDbLastSaveEl = document.getElementById('stat-db-lastsave');
    const eventiBreakdownEl = document.getElementById('eventi-breakdown');
    const specBreakdownEl = document.getElementById('spec-breakdown');
    const cittaBreakdownEl = document.getElementById('citta-breakdown');
    const alertBannerEl = document.getElementById('alert-banner');
    const companyLogoEl = document.getElementById('company-logo');
    const centralEventTitle = document.getElementById('central-event-title');
    const centralEventSubtitle = document.getElementById('central-event-subtitle');
    const centralJsonBadge = document.getElementById('central-json-status-badge');
    const centralJsonFilename = document.getElementById('central-json-filename');
    const btnBindCentralJson = document.getElementById('btn-bind-central-json');

    // File upload & Progress / Riepilogo Importazione
    const jsonFileInput = document.getElementById('json-file-input');
    const selectedFilesListEl = document.getElementById('selected-files-list');
    const btnImport = document.getElementById('btn-import');
    const importProgressContainer = document.getElementById('import-progress-container');
    const importProgressStatus = document.getElementById('import-progress-status');
    const importProgressPercent = document.getElementById('import-progress-percent');
    const importProgressBar = document.getElementById('import-progress-bar');
    const importSummaryBox = document.getElementById('import-summary-box');
    const importSummaryText = document.getElementById('import-summary-text');
    const importCountNuovi = document.getElementById('import-count-nuovi');
    const importCountAggiornati = document.getElementById('import-count-aggiornati');
    const importCountSaltati = document.getElementById('import-count-saltati');
    const importCountDuplicati = document.getElementById('import-count-duplicati');
    const importCountTotale = document.getElementById('import-count-totale');
    const importDuplicatesBox = document.getElementById('import-duplicates-box');
    const importDuplicatesTableBody = document.getElementById('import-duplicates-table-body');

    // Filters & Table
    const filterSearch = document.getElementById('filter-search');
    const filterEvento = document.getElementById('filter-evento');
    const filterSpec = document.getElementById('filter-spec');
    const filterCitta = document.getElementById('filter-citta');
    const btnResetFilters = document.getElementById('btn-reset-filters');
    const selectAllCheckbox = document.getElementById('select-all');
    const mediciTbody = document.getElementById('medici-tbody');
    const btnPrintMulti = document.getElementById('btn-print-multi');
    const btnExportCsv = document.getElementById('btn-export-csv');
    const btnExportJsonDb = document.getElementById('btn-export-json-db');
    const btnDeleteSelected = document.getElementById('btn-delete-selected');
    const selectedDeleteCountEl = document.getElementById('selected-delete-count');

    // Config Elements
    const centralConfigForm = document.getElementById('central-config-form');
    const btnDownloadPackage = document.getElementById('btn-download-package');
    const logoFileInput = document.getElementById('logo-file-input');
    const logoPreview = document.getElementById('logo-preview');

    // Modal Elements
    const modalDetail = document.getElementById('modal-medico-detail');
    const formEditMedico = document.getElementById('form-edit-medico');
    const btnCloseModal = document.getElementById('btn-close-modal');
    const btnModalCancel = document.getElementById('btn-modal-cancel');
    const btnModalDelete = document.getElementById('btn-modal-delete');
    const btnModalPrintPdf = document.getElementById('btn-modal-print-pdf');
    const modalTitleEl = document.getElementById('modal-medico-title');
    const modalSubtitleEl = document.getElementById('modal-medico-subtitle');
    const modalScheduleGrid = document.getElementById('modal-schedule-grid');
    const editSignatureContainer = document.getElementById('edit-signature-container');

    function showAlert(msg, type = 'success') {
        if (!alertBannerEl) return;
        alertBannerEl.className = `alert-banner alert-${type}`;
        alertBannerEl.textContent = msg;
        alertBannerEl.style.display = 'block';
        window.scrollTo({ top: 0, behavior: 'smooth' });
        setTimeout(() => { alertBannerEl.style.display = 'none'; }, 6000);
    }

    function updateStorageBadge(mode, filename, count, lastSave, dataCreazione) {
        const createdDisplay = dataCreazione ? ` | Creato: ${dataCreazione}` : '';
        if (centralJsonFilename) {
            centralJsonFilename.textContent = `DB JSON: ${filename} (${count} medici)${createdDisplay}`;
        }
        if (statDbFilenameEl) {
            statDbFilenameEl.textContent = filename;
        }
        if (statDbCreatedEl) {
            statDbCreatedEl.textContent = dataCreazione
                ? `Data creazione DB: ${dataCreazione}`
                : `File DB: ${filename}`;
        }
        if (statDbLastSaveEl) {
            statDbLastSaveEl.textContent = lastSave
                ? `Ultimo salvataggio su file JSON: ${lastSave}`
                : `Scrittura immediata attiva (${mode})`;
        }
        if (centralJsonBadge) {
            if (mode === 'SERVER' || mode === 'FILE_DIRETTO') {
                centralJsonBadge.style.borderColor = '#a7f3d0';
                centralJsonBadge.style.background = '#ecfdf5';
                centralJsonBadge.style.color = '#065f46';
            } else {
                centralJsonBadge.style.borderColor = '#fde68a';
                centralJsonBadge.style.background = '#fffbeb';
                centralJsonBadge.style.color = '#92400e';
            }
        }
    }

    // Tabs
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.content-tab').forEach(t => t.classList.remove('active'));
            btn.classList.add('active');
            const target = btn.getAttribute('data-target');
            const targetEl = document.getElementById(target);
            if (targetEl) targetEl.classList.add('active');
        });
    });

    // Helpers per salvataggio su file JSON locale (in modalità Standalone)
    function buildCentralJsonPayload(mediciList) {
        const nowStr = new Date().toLocaleString('it-IT');
        return {
            metadata: {
                applicazione: "Prendi_info - Database Centrale",
                formato_versione: "2.0",
                data_creazione: appConfig?.data_creazione || nowStr,
                data_ultimo_salvataggio: nowStr,
                totale_medici: mediciList.length
            },
            data_creazione: appConfig?.data_creazione || nowStr,
            ultimo_salvataggio: nowStr,
            records: mediciList
        };
    }

    async function writeDirectlyToBoundFile(mediciList) {
        if (!fileSystemHandle) return false;
        try {
            const payload = buildCentralJsonPayload(mediciList);
            const writable = await fileSystemHandle.createWritable();
            await writable.write(JSON.stringify(payload, null, 2));
            await writable.close();
            updateStorageBadge('FILE_DIRETTO', fileSystemHandle.name, mediciList.length, payload.metadata.data_ultimo_salvataggio, payload.data_creazione);
            return true;
        } catch (err) {
            console.warn('Scrittura diretta su file JSON fallita:', err);
            return false;
        }
    }

    function triggerImmediateJsonDownload(mediciList, filename = 'archivio_centrale.json') {
        const payload = buildCentralJsonPayload(mediciList);
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    }

    // Pulsante Collega File JSON Locale
    if (btnBindCentralJson) {
        btnBindCentralJson.addEventListener('click', async () => {
            if (!window.showOpenFilePicker) {
                if (isServerMode) {
                    showAlert('Il server locale salva già automaticamente ogni dato su archivio_centrale.json nella cartella di Centrale_Database.', 'success');
                } else {
                    triggerImmediateJsonDownload(allMedici, 'archivio_centrale.json');
                }
                return;
            }
            try {
                const [handle] = await window.showOpenFilePicker({
                    types: [{
                        description: 'Database JSON Centrale (archivio_centrale.json)',
                        accept: { 'application/json': ['.json'] }
                    }],
                    multiple: false
                });
                fileSystemHandle = handle;
                const file = await handle.getFile();
                const text = await file.text();
                let parsed = null;
                try {
                    parsed = JSON.parse(text);
                } catch (e) {
                    parsed = null;
                }

                let incoming = [];
                if (Array.isArray(parsed)) {
                    incoming = parsed;
                } else if (parsed && Array.isArray(parsed.records)) {
                    incoming = parsed.records;
                } else if (parsed && Array.isArray(parsed.medici)) {
                    incoming = parsed.medici;
                }

                if (incoming.length > 0) {
                    const mergedMap = new Map();
                    allMedici.forEach(m => { if (m && m.id) mergedMap.set(m.id, m); });
                    incoming.forEach(m => { if (m && m.id) mergedMap.set(m.id, m); });
                    allMedici = Array.from(mergedMap.values());
                    localStorage.setItem(STORAGE_KEY_MEDICI, JSON.stringify(allMedici));
                    if (isServerMode) {
                        await fetch('/api/sync-json', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ records: allMedici })
                        });
                    }
                }
                await writeDirectlyToBoundFile(allMedici);
                await loadStats();
                await loadMedici();
                showAlert(`✅ File JSON "${handle.name}" collegato! Ogni modifica o cancellazione verrà scritta immediatamente su quel file.`);
            } catch (err) {
                if (err.name !== 'AbortError') {
                    showAlert('Operazione annullata o non riuscita.', 'danger');
                }
            }
        });
    }

    // Carica Configurazione Master
    async function loadConfig() {
        try {
            if (window.location.protocol === 'file:') throw new Error('File protocol');
            const res = await fetch('/api/config');
            if (!res.ok) throw new Error('API non disponibile');
            appConfig = await res.json();
            isServerMode = true;
            localStorage.setItem(STORAGE_KEY_CONFIG, JSON.stringify(appConfig));

            companyLogoEl.src = `/config/logo.png?v=${Date.now()}`;
            logoPreview.src = `/config/logo.png?v=${Date.now()}`;

            try {
                const dbRes = await fetch('/api/db-status');
                if (dbRes.ok) {
                    const dbSt = await dbRes.json();
                    updateStorageBadge(
                        'SERVER',
                        dbSt.file_nome || dbSt.file_name || 'archivio_centrale.json',
                        dbSt.totale_medici || 0,
                        dbSt.ultimo_salvataggio || '',
                        dbSt.data_creazione || ''
                    );
                }
            } catch (err) {
                // Ignora errore secondario
            }
        } catch (e) {
            isServerMode = false;
            const savedCfg = localStorage.getItem(STORAGE_KEY_CONFIG);
            if (savedCfg) {
                try { appConfig = JSON.parse(savedCfg); } catch (err) { appConfig = DEFAULT_CONFIG; }
            } else {
                appConfig = DEFAULT_CONFIG;
            }
            const savedMedici = localStorage.getItem(STORAGE_KEY_MEDICI);
            if (savedMedici) {
                try { allMedici = JSON.parse(savedMedici); } catch (err) { allMedici = []; }
            }
            updateStorageBadge('STANDALONE', fileSystemHandle ? fileSystemHandle.name : 'archivio_centrale.json', allMedici.length, '', '');
        }

        centralEventTitle.textContent = (appConfig.evento && appConfig.evento.nome) || 'Database Centrale Congressi';
        centralEventSubtitle.textContent = `Evento: ${appConfig.evento.nome} • Date: ${appConfig.evento.data_inizio} → ${appConfig.evento.data_fine} • Sede: ${appConfig.evento.luogo}`;

        // Popola Form Configurazione
        document.getElementById('cfg-nome-evento').value = appConfig.evento.nome || '';
        document.getElementById('cfg-data-inizio').value = appConfig.evento.data_inizio || '';
        document.getElementById('cfg-data-fine').value = appConfig.evento.data_fine || '';
        document.getElementById('cfg-luogo').value = appConfig.evento.luogo || '';
        document.getElementById('cfg-postazione').value = appConfig.postazione_default || '';
        document.getElementById('cfg-prodotti').value = (appConfig.prodotti_interesse || []).join(', ');
        document.getElementById('cfg-privacy').value = appConfig.informativa_privacy || DEFAULT_PRIVACY;
    }

    // Salva Configurazione Master
    centralConfigForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const prodottiList = document.getElementById('cfg-prodotti').value
            .split(',')
            .map(s => s.trim())
            .filter(Boolean);

        const updatedConfig = {
            evento: {
                nome: document.getElementById('cfg-nome-evento').value.trim(),
                data_inizio: document.getElementById('cfg-data-inizio').value,
                data_fine: document.getElementById('cfg-data-fine').value,
                luogo: document.getElementById('cfg-luogo').value.trim()
            },
            logo_path: (appConfig && appConfig.logo_path) || 'config/logo.png',
            postazione_default: document.getElementById('cfg-postazione').value.trim() || 'Postazione 1',
            prodotti_interesse: prodottiList,
            fasce_orarie: (appConfig && appConfig.fasce_orarie) || DEFAULT_CONFIG.fasce_orarie,
            giorni_settimana: (appConfig && appConfig.giorni_settimana) || DEFAULT_CONFIG.giorni_settimana,
            titolare_trattamento: (appConfig && appConfig.titolare_trattamento) || DEFAULT_CONFIG.titolare_trattamento,
            informativa_privacy: document.getElementById('cfg-privacy').value.trim()
        };

        appConfig = updatedConfig;
        localStorage.setItem(STORAGE_KEY_CONFIG, JSON.stringify(updatedConfig));

        if (isServerMode) {
            try {
                const res = await fetch('/api/config', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(updatedConfig)
                });
                if (!res.ok) throw new Error('Errore salvataggio config');
                showAlert('✅ Configurazione Master salvata su file config.json! Ora puoi scaricare il pacchetto per i terminali.');
                await loadConfig();
                return;
            } catch (err) {
                showAlert('Errore durante il salvataggio della configurazione sul server.', 'danger');
            }
        } else {
            const blob = new Blob([JSON.stringify(updatedConfig, null, 2)], { type: 'application/json' });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'config.json';
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
            showAlert('✅ Configurazione Master salvata e file config.json scaricato!');
            await loadConfig();
        }
    });

    // Ripristina Privacy Default
    const btnResetPrivacy = document.getElementById('btn-reset-privacy');
    if (btnResetPrivacy) {
        btnResetPrivacy.addEventListener('click', async () => {
            if (isServerMode) {
                try {
                    const res = await fetch('/api/config/default-privacy');
                    const data = await res.json();
                    if (data.default_privacy) {
                        document.getElementById('cfg-privacy').value = data.default_privacy;
                        showAlert('Informativa privacy ripristinata al testo predefinito (salva la configurazione per confermare).');
                        return;
                    }
                } catch (e) {
                    // Fallback locale
                }
            }
            document.getElementById('cfg-privacy').value = DEFAULT_PRIVACY;
            showAlert('Informativa privacy ripristinata al testo predefinito.');
        });
    }

    // Upload Logo
    logoFileInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        if (isServerMode) {
            const formData = new FormData();
            formData.append('file', file);
            try {
                const res = await fetch('/api/config/logo', {
                    method: 'POST',
                    body: formData
                });
                if (!res.ok) throw new Error('Errore upload logo');
                showAlert('Logo aziendale caricato e aggiornato con successo!');
                const newSrc = `/config/logo.png?v=${Date.now()}`;
                companyLogoEl.src = newSrc;
                logoPreview.src = newSrc;
            } catch (err) {
                showAlert('Errore upload logo.', 'danger');
            } finally {
                e.target.value = '';
            }
        } else {
            const reader = new FileReader();
            reader.onload = () => {
                companyLogoEl.src = reader.result;
                logoPreview.src = reader.result;
                showAlert('Logo aggiornato in anteprima locale.');
            };
            reader.readAsDataURL(file);
        }
    });

    // Scarica Pacchetto ZIP per Terminali
    btnDownloadPackage.addEventListener('click', () => {
        if (isServerMode) {
            window.location.href = '/api/config/package-zip';
        } else {
            const blob = new Blob([JSON.stringify(appConfig || DEFAULT_CONFIG, null, 2)], { type: 'application/json' });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'config.json';
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
            showAlert('File config.json pronto per essere copiato nelle Postazioni Stand.');
        }
    });

    // Render barre analitiche per Specializzazione e Città
    function renderAnalyticsProgressBars(containerEl, mapData, totalMedici) {
        if (!containerEl) return;
        containerEl.innerHTML = '';
        const entries = Object.entries(mapData || {}).filter(([k]) => k && k.trim() !== '');
        if (entries.length === 0) {
            containerEl.innerHTML = '<span class="text-muted">Nessun dato disponibile.</span>';
            return;
        }
        entries.slice(0, 6).forEach(([label, count]) => {
            const pct = totalMedici > 0 ? Math.min(100, Math.round((count / totalMedici) * 100)) : 0;
            const row = document.createElement('div');
            row.className = 'analytics-bar-row';
            row.innerHTML = `
                <div class="analytics-bar-label">
                    <span>${label}</span>
                    <strong>${count} (${pct}%)</strong>
                </div>
                <div class="analytics-bar-track">
                    <div class="analytics-bar-fill" style="width: ${pct}%;"></div>
                </div>
            `;
            containerEl.appendChild(row);
        });
    }

    function computeStatsFromList(mediciList) {
        const perEvento = {};
        const perSpec = {};
        const perCitta = {};
        mediciList.forEach(m => {
            const ev = m.evento_nome || 'Non specificato';
            perEvento[ev] = (perEvento[ev] || 0) + 1;
            const sp = (m.specializzazione || '').trim();
            if (sp) perSpec[sp] = (perSpec[sp] || 0) + 1;
            const ci = (m.citta || '').trim();
            if (ci) perCitta[ci] = (perCitta[ci] || 0) + 1;
        });
        return {
            totale_medici: mediciList.length,
            totale_eventi: Object.keys(perEvento).length,
            medici_per_evento: perEvento,
            medici_per_specializzazione: perSpec,
            medici_per_citta: perCitta
        };
    }

    // Carica Statistiche
    async function loadStats() {
        let data = null;
        if (isServerMode) {
            try {
                const res = await fetch('/api/stats');
                if (res.ok) {
                    data = await res.json();
                }
            } catch (e) {
                console.warn('Fallback statistiche locali:', e);
            }
        }
        if (!data) {
            data = computeStatsFromList(allMedici);
        }

        statEventiEl.textContent = data.totale_eventi || 0;
        statMediciEl.textContent = data.totale_medici || 0;

        const dbFileName = data.db_file || (data.db_status && data.db_status.file_nome) || 'archivio_centrale.json';
        const lastSave = data.ultimo_salvataggio || (data.db_status && data.db_status.ultimo_salvataggio) || '';
        const dataCreazione = data.data_creazione || (data.db_status && data.db_status.data_creazione) || '';

        updateStorageBadge(
            isServerMode ? 'SERVER' : 'STANDALONE',
            dbFileName,
            data.totale_medici || 0,
            lastSave,
            dataCreazione
        );

        // Breakdown eventi
        eventiBreakdownEl.innerHTML = '';
        const evMap = data.medici_per_evento || {};
        const evKeys = Object.keys(evMap);

        const currentFilterEv = filterEvento.value;
        filterEvento.innerHTML = '<option value="">Tutti gli Eventi</option>';

        if (evKeys.length === 0) {
            eventiBreakdownEl.innerHTML = '<span class="text-muted">Nessun evento registrato.</span>';
        } else {
            evKeys.forEach(k => {
                const count = evMap[k];
                const badge = document.createElement('div');
                badge.className = 'breakdown-badge';
                badge.innerHTML = `<strong>${k}</strong>: ${count} medici`;
                eventiBreakdownEl.appendChild(badge);

                const opt = document.createElement('option');
                opt.value = k;
                opt.textContent = `${k} (${count})`;
                filterEvento.appendChild(opt);
            });
            filterEvento.value = currentFilterEv;
        }

        renderAnalyticsProgressBars(specBreakdownEl, data.medici_per_specializzazione || {}, data.totale_medici || 0);
        renderAnalyticsProgressBars(cittaBreakdownEl, data.medici_per_citta || {}, data.totale_medici || 0);
    }

    // Gestione Drag and Drop & Selezione File
    jsonFileInput.addEventListener('change', (e) => {
        handleFilesSelected(Array.from(e.target.files));
    });

    const dropzone = document.getElementById('dropzone');
    dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.style.borderColor = 'var(--primary)';
    });
    dropzone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        dropzone.style.borderColor = '#cbd5e1';
    });
    dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.style.borderColor = '#cbd5e1';
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            handleFilesSelected(Array.from(e.dataTransfer.files));
        }
    });

    function handleFilesSelected(files) {
        selectedFiles = files.filter(f => f.name.endsWith('.json'));
        if (selectedFiles.length === 0) {
            selectedFilesListEl.textContent = 'Nessun file .json valido selezionato.';
            btnImport.disabled = true;
            return;
        }

        const fileNames = selectedFiles.map(f => `${f.name} (${(f.size / 1024).toFixed(1)} KB)`).join(', ');
        selectedFilesListEl.innerHTML = `📄 <strong>${selectedFiles.length} file selezionati:</strong> ${fileNames}`;
        btnImport.disabled = false;
    }

    function updateImportProgress(percent, statusText) {
        const clamped = Math.max(0, Math.min(100, Math.round(percent)));
        if (importProgressContainer) importProgressContainer.style.display = 'block';
        if (importProgressBar) importProgressBar.style.width = `${clamped}%`;
        if (importProgressPercent) importProgressPercent.textContent = `${clamped}%`;
        if (importProgressStatus && statusText) importProgressStatus.textContent = statusText;
    }

    function showImportSummary(totaleFile, nuovi, aggiornati, saltati, totaleRecords, dettaglioDuplicati = []) {
        if (importSummaryBox) importSummaryBox.style.display = 'block';
        if (importCountNuovi) importCountNuovi.textContent = nuovi;
        if (importCountAggiornati) importCountAggiornati.textContent = aggiornati;
        if (importCountSaltati) importCountSaltati.textContent = saltati;
        if (importCountDuplicati) importCountDuplicati.textContent = (aggiornati + saltati);
        if (importCountTotale) importCountTotale.textContent = totaleRecords;
        if (importSummaryText) {
            importSummaryText.textContent =
                `✅ Importazione completata (${totaleFile} file): `
                + `${nuovi} nuovi contatti, ${aggiornati} aggiornati (arricchiti), ${saltati} duplicati saltati (su ${totaleRecords} esaminati).`;
        }

        if (importDuplicatesBox && importDuplicatesTableBody) {
            if (Array.isArray(dettaglioDuplicati) && dettaglioDuplicati.length > 0) {
                importDuplicatesTableBody.innerHTML = '';
                dettaglioDuplicati.forEach(d => {
                    const tr = document.createElement('tr');
                    const badgeClass = d.azione === 'aggiornato' ? 'badge-action-aggiornato' : 'badge-action-saltato';
                    const badgeLabel = d.azione === 'aggiornato' ? '🔄 Aggiornato' : '⏹️ Saltato';

                    const tdNome = document.createElement('td');
                    const strong = document.createElement('strong');
                    strong.textContent = d.nome_medico || 'Medico';
                    tdNome.appendChild(strong);

                    const tdEv = document.createElement('td');
                    tdEv.textContent = d.evento || '-';

                    const tdMot = document.createElement('td');
                    tdMot.textContent = d.motivo || '-';

                    const tdAct = document.createElement('td');
                    tdAct.style.textAlign = 'center';
                    const spanBadge = document.createElement('span');
                    spanBadge.className = badgeClass;
                    spanBadge.textContent = badgeLabel;
                    tdAct.appendChild(spanBadge);

                    tr.appendChild(tdNome);
                    tr.appendChild(tdEv);
                    tr.appendChild(tdMot);
                    tr.appendChild(tdAct);
                    importDuplicatesTableBody.appendChild(tr);
                });
                importDuplicatesBox.style.display = 'block';
            } else {
                importDuplicatesBox.style.display = 'none';
                importDuplicatesTableBody.innerHTML = '';
            }
        }
    }

    // Importazione
    btnImport.addEventListener('click', async () => {
        if (selectedFiles.length === 0) return;

        const filesToProcess = [...selectedFiles];
        btnImport.disabled = true;
        btnImport.textContent = '⏳ Importazione in corso...';
        if (importSummaryBox) importSummaryBox.style.display = 'none';
        updateImportProgress(10, 'Inizializzazione importazione e verifica file...');
        await new Promise(r => setTimeout(r, 150));

        if (isServerMode) {
            try {
                let totNuovi = 0;
                let totAggiornati = 0;
                let totSaltati = 0;
                let totRecords = 0;
                let tuttiDettagli = [];

                for (let i = 0; i < filesToProcess.length; i++) {
                    const f = filesToProcess[i];
                    const stepStartPct = 15 + Math.round((i / filesToProcess.length) * 70);
                    updateImportProgress(
                        stepStartPct,
                        `Importazione file ${i + 1} di ${filesToProcess.length}: ${f.name}...`
                    );

                    const formData = new FormData();
                    formData.append('files', f);

                    const res = await fetch('/api/import-json', {
                        method: 'POST',
                        body: formData
                    });

                    if (!res.ok) throw new Error('Errore durante l\'importazione');
                    const result = await res.json();

                    const nNuovi = result.nuovi || 0;
                    const nAggiornati = result.aggiornati || 0;
                    const nSaltati = result.duplicati_saltati || 0;
                    const nTot = result.totale_records !== undefined ? result.totale_records : (nNuovi + nAggiornati + nSaltati);

                    totNuovi += nNuovi;
                    totAggiornati += nAggiornati;
                    totSaltati += nSaltati;
                    totRecords += nTot;
                    if (Array.isArray(result.dettaglio_duplicati)) {
                        tuttiDettagli.push(...result.dettaglio_duplicati);
                    }

                    const stepEndPct = 15 + Math.round(((i + 1) / filesToProcess.length) * 75);
                    updateImportProgress(
                        stepEndPct,
                        `Elaborato ${f.name}: ${nNuovi} nuovi, ${nAggiornati} aggiornati, ${nSaltati} saltati`
                    );
                    await new Promise(r => setTimeout(r, 180));
                }

                updateImportProgress(100, `Importazione completata: ${totNuovi} nuovi, ${totAggiornati} aggiornati, ${totSaltati} duplicati saltati.`);
                showImportSummary(filesToProcess.length, totNuovi, totAggiornati, totSaltati, totRecords, tuttiDettagli);

                showAlert(
                    `✅ Importazione completata! Nuovi: ${totNuovi} • Aggiornati: ${totAggiornati} • Duplicati saltati: ${totSaltati} (su ${totRecords} contatti esaminati in ${filesToProcess.length} file).`
                );

                selectedFiles = [];
                selectedFilesListEl.innerHTML = '';
                jsonFileInput.value = '';
                btnImport.textContent = '⬆️ Avvia Consolidamento nel Database JSON';

                await loadStats();
                await loadMedici();
                if (fileSystemHandle) {
                    await writeDirectlyToBoundFile(allMedici);
                }
                return;
            } catch (e) {
                console.error('Errore import server:', e);
                updateImportProgress(0, 'Errore durante l\'importazione.');
                showAlert('Si è verificato un errore durante l\'importazione dei file.', 'danger');
                btnImport.disabled = false;
                btnImport.textContent = '⬆️ Avvia Consolidamento nel Database JSON';
                return;
            }
        }

        // Modalità Standalone: legge i file JSON direttamente nel browser e scrive su archivio_centrale.json
        try {
            let totNuovi = 0;
            let totAggiornati = 0;
            let totSaltati = 0;
            let totRecords = 0;
            let tuttiDettagli = [];

            function jsNormPhone(phone) {
                let digits = String(phone || '').replace(/\D/g, '');
                if (digits.startsWith('0039') && digits.length > 10) digits = digits.substring(4);
                else if (digits.startsWith('39') && digits.length > 10) digits = digits.substring(2);
                return digits;
            }

            function jsNormNC(nome, cognome) {
                const n = String(nome || '').trim().toLowerCase().replace(/\s+/g, ' ');
                const c = String(cognome || '').trim().toLowerCase().replace(/\s+/g, ' ');
                if (!n && !c) return '';
                return `${n} ${c}`.trim();
            }

            function jsNormStr(s) {
                return String(s || '').trim().toLowerCase().replace(/\s+/g, ' ');
            }

            for (let i = 0; i < filesToProcess.length; i++) {
                const f = filesToProcess[i];
                const stepPct = 15 + Math.round(((i + 0.5) / filesToProcess.length) * 75);
                updateImportProgress(
                    stepPct,
                    `Importazione file ${i + 1} di ${filesToProcess.length}: ${f.name}...`
                );

                const text = await f.text();
                const parsed = JSON.parse(text);
                const list = Array.isArray(parsed) ? parsed : (parsed.records || parsed.medici || []);
                const metaEv = parsed.evento || (parsed.metadata && parsed.metadata.evento) || {};

                for (const item of list) {
                    if (!item || typeof item !== 'object') continue;
                    totRecords++;
                    if (!item.id) item.id = 'doc-' + Math.random().toString(36).substring(2, 10);
                    if (!item.evento_nome && metaEv.nome) item.evento_nome = metaEv.nome;
                    if (!item.evento_luogo && metaEv.luogo) item.evento_luogo = metaEv.luogo;

                    const recEv = (item.evento_nome || 'Evento').trim();
                    const itemEvNorm = jsNormStr(recEv);
                    const itemEmail = (item.email || '').trim().toLowerCase();
                    const itemPhone = jsNormPhone(item.cellulare);
                    const itemNC = jsNormNC(item.nome, item.cognome);

                    let matchIdx = -1;
                    let motivo = '';

                    // Regola 1: Stesso ID
                    if (item.id) {
                        matchIdx = allMedici.findIndex(ex => ex && ex.id && String(ex.id).trim() === String(item.id).trim());
                        if (matchIdx !== -1) motivo = 'Stesso ID';
                    }

                    // Regola 2: Stessa email nello stesso evento
                    if (matchIdx === -1 && itemEmail) {
                        matchIdx = allMedici.findIndex(ex => {
                            if (!ex) return false;
                            const exEv = jsNormStr(ex.evento_nome || 'Evento');
                            const exEmail = (ex.email || '').trim().toLowerCase();
                            return exEv === itemEvNorm && exEmail && exEmail === itemEmail;
                        });
                        if (matchIdx !== -1) motivo = `Stessa email (${item.email.trim()})`;
                    }

                    // Regola 3: Stesso cellulare nello stesso evento
                    if (matchIdx === -1 && itemPhone) {
                        matchIdx = allMedici.findIndex(ex => {
                            if (!ex) return false;
                            const exEv = jsNormStr(ex.evento_nome || 'Evento');
                            const exPhone = jsNormPhone(ex.cellulare);
                            return exEv === itemEvNorm && exPhone && exPhone === itemPhone;
                        });
                        if (matchIdx !== -1) motivo = `Stesso cellulare (${String(item.cellulare).trim()})`;
                    }

                    // Regola 4: Stesso nome e cognome nello stesso evento
                    if (matchIdx === -1 && itemNC) {
                        matchIdx = allMedici.findIndex(ex => {
                            if (!ex) return false;
                            const exEv = jsNormStr(ex.evento_nome || 'Evento');
                            const exNC = jsNormNC(ex.nome, ex.cognome);
                            return exEv === itemEvNorm && exNC && exNC === itemNC;
                        });
                        if (matchIdx !== -1) motivo = 'Stesso nome e cognome nello stesso evento';
                    }

                    const docName = `${item.titolo || 'Dott.'} ${item.nome || ''} ${item.cognome || ''}`.trim();

                    if (matchIdx !== -1) {
                        const existing = allMedici[matchIdx];
                        const fieldsToCheck = ['ospedale', 'specializzazione', 'citta', 'cellulare', 'email', 'note', 'titolo', 'nome', 'cognome', 'postazione'];

                        const hasNewSig = Boolean(item.firma_base64 && !existing.firma_base64);
                        const hasFilledEmpty = fieldsToCheck.some(k => !String(existing[k] || '').trim() && Boolean(String(item[k] || '').trim()));

                        const exProd = Array.isArray(existing.prodotti_interesse) ? existing.prodotti_interesse : [];
                        const inProd = Array.isArray(item.prodotti_interesse) ? item.prodotti_interesse : [];
                        const hasNewProd = inProd.some(p => !exProd.includes(p));

                        const exOrari = Array.isArray(existing.orari_contatto) ? existing.orari_contatto : [];
                        const inOrari = Array.isArray(item.orari_contatto) ? item.orari_contatto : [];
                        const hasNewOrari = inOrari.some(o => !exOrari.includes(o));

                        const hasChangedFields = fieldsToCheck.some(k => Boolean(String(item[k] || '').trim()) && String(item[k] || '').trim() !== String(existing[k] || '').trim());
                        const inDt = String(item.data_ora_inserimento || '');
                        const exDt = String(existing.data_ora_inserimento || '');
                        const isNewer = (inDt && exDt) ? (inDt > exDt) : Boolean(inDt && !exDt);

                        const shouldUpdate = hasNewSig || hasFilledEmpty || hasNewProd || hasNewOrari || (isNewer && hasChangedFields);

                        if (shouldUpdate) {
                            const merged = Object.assign({}, existing);
                            merged.id = existing.id || item.id;
                            fieldsToCheck.forEach(k => {
                                if (item[k] !== undefined && String(item[k]).trim() !== '') merged[k] = item[k];
                            });
                            merged.prodotti_interesse = Array.from(new Set([...exProd, ...inProd]));
                            merged.orari_contatto = Array.from(new Set([...exOrari, ...inOrari]));
                            if (item.firma_base64) merged.firma_base64 = item.firma_base64;
                            if (isNewer || !existing.data_ora_inserimento) merged.data_ora_inserimento = item.data_ora_inserimento;
                            merged.evento_nome = item.evento_nome || existing.evento_nome;
                            merged.evento_luogo = item.evento_luogo || existing.evento_luogo;

                            allMedici[matchIdx] = merged;
                            totAggiornati++;
                            tuttiDettagli.push({
                                nome_medico: docName || 'Medico',
                                motivo: motivo,
                                azione: 'aggiornato',
                                evento: recEv
                            });
                        } else {
                            totSaltati++;
                            tuttiDettagli.push({
                                nome_medico: docName || 'Medico',
                                motivo: motivo,
                                azione: 'saltato',
                                evento: recEv
                            });
                        }
                    } else {
                        allMedici.push(item);
                        totNuovi++;
                    }
                }
                await new Promise(r => setTimeout(r, 180));
            }

            localStorage.setItem(STORAGE_KEY_MEDICI, JSON.stringify(allMedici));

            const wroteDirectly = await writeDirectlyToBoundFile(allMedici);
            if (!wroteDirectly) {
                triggerImmediateJsonDownload(allMedici, 'archivio_centrale.json');
            }

            updateImportProgress(100, `Importazione completata: ${totNuovi} nuovi, ${totAggiornati} aggiornati, ${totSaltati} duplicati saltati.`);
            showImportSummary(filesToProcess.length, totNuovi, totAggiornati, totSaltati, totRecords, tuttiDettagli);

            showAlert(
                `✅ Importazione completata! Nuovi: ${totNuovi} • Aggiornati: ${totAggiornati} • Duplicati saltati: ${totSaltati} (su ${totRecords} contatti esaminati in ${filesToProcess.length} file).`
            );
            selectedFiles = [];
            selectedFilesListEl.innerHTML = '';
            jsonFileInput.value = '';
            btnImport.textContent = '⬆️ Avvia Consolidamento nel Database JSON';

            await loadStats();
            await loadMedici();
        } catch (err) {
            console.error('Errore import standalone:', err);
            updateImportProgress(0, 'Errore nella lettura dei file JSON selezionati.');
            showAlert('Errore nella lettura dei file JSON selezionati.', 'danger');
            btnImport.disabled = false;
            btnImport.textContent = '⬆️ Avvia Consolidamento nel Database JSON';
        }
    });

    function filterListLocally(list) {
        const search = filterSearch.value.trim().toLowerCase();
        const evento = filterEvento.value;
        const spec = filterSpec.value.trim().toLowerCase();
        const citta = filterCitta.value.trim().toLowerCase();

        return list.filter(m => {
            if (evento && (m.evento_nome || '') !== evento) return false;
            if (spec && !(m.specializzazione || '').toLowerCase().includes(spec)) return false;
            if (citta && !(m.citta || '').toLowerCase().includes(citta)) return false;
            if (search) {
                const hay = [
                    m.nome, m.cognome, m.ospedale, m.specializzazione,
                    m.citta, m.email, m.cellulare
                ].map(x => (x || '').toLowerCase()).join(' ');
                if (!hay.includes(search)) return false;
            }
            return true;
        });
    }

    // Caricamento e Filtro Medici
    async function loadMedici() {
        const queryParams = new URLSearchParams();
        const search = filterSearch.value.trim();
        const evento = filterEvento.value;
        const spec = filterSpec.value.trim();
        const citta = filterCitta.value.trim();

        if (search) queryParams.append('search', search);
        if (evento) queryParams.append('evento', evento);
        if (spec) queryParams.append('specializzazione', spec);
        if (citta) queryParams.append('citta', citta);

        if (isServerMode) {
            try {
                const res = await fetch(`/api/medici?${queryParams.toString()}`);
                if (!res.ok) throw new Error('Errore fetch medici');
                filteredMedici = await res.json();
                if (!search && !evento && !spec && !citta) {
                    allMedici = filteredMedici;
                    localStorage.setItem(STORAGE_KEY_MEDICI, JSON.stringify(allMedici));
                }
                renderTable(filteredMedici);
                return;
            } catch (e) {
                console.warn('Fallback filtro locale:', e);
            }
        }

        filteredMedici = filterListLocally(allMedici);
        renderTable(filteredMedici);
    }

    // Stampa scheda HTML standalone quando il server non è attivo
    function printRichSchedaFallback(mediciToPrint) {
        const win = window.open('', '_blank');
        if (!win) {
            showAlert('Abilita i popup per aprire l\'anteprima di stampa.', 'danger');
            return;
        }
        const pagesHtml = mediciToPrint.map(m => {
            const prods = (m.prodotti_interesse || []).join(', ') || 'Nessuno';
            const dispRows = Object.entries(m.disponibilita || {}).map(([g, fasce]) =>
                `<tr><td style="padding:6px 10px;border:1px solid #cbd5e1;font-weight:bold;">${g}</td><td style="padding:6px 10px;border:1px solid #cbd5e1;">${(fasce || []).join(', ')}</td></tr>`
            ).join('') || '<tr><td colspan="2" style="padding:6px 10px;border:1px solid #cbd5e1;">Nessuna fascia specificata</td></tr>';

            const firmaImg = m.firma_base64
                ? `<img src="${m.firma_base64}" style="max-height:85px;border:1px solid #cbd5e1;padding:4px;border-radius:6px;background:#fff;">`
                : '<em>Firma acquisita</em>';

            return `
                <div style="page-break-after: always; font-family: Arial, sans-serif; color: #0f172a; padding: 24px; max-width: 780px; margin: 0 auto;">
                    <div style="border-bottom: 2px solid #0284c7; padding-bottom: 12px; margin-bottom: 16px; display:flex; justify-content:space-between; align-items:center;">
                        <div>
                            <h2 style="margin:0;color:#0284c7;">Scheda Contatto Medico - ${m.evento_nome || 'Evento Congressuale'}</h2>
                            <div style="font-size:12px;color:#475569;">Luogo: ${m.evento_luogo || '-'} | Data registrazione: ${m.data_ora_inserimento || '-'}</div>
                        </div>
                        <div style="font-size:11px;color:#64748b;">ID: ${(m.id || '').slice(0, 8)}</div>
                    </div>
                    <h3 style="background:#f1f5f9;padding:8px 12px;border-radius:6px;font-size:14px;">1. Dati Anagrafici e Professionali</h3>
                    <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:14px;">
                        <tr><td style="padding:5px 0;"><strong>Nominativo:</strong> ${m.titolo || 'Dott.'} ${m.cognome || ''} ${m.nome || ''}</td><td><strong>Specializzazione:</strong> ${m.specializzazione || '-'}</td></tr>
                        <tr><td style="padding:5px 0;"><strong>Struttura / Ospedale:</strong> ${m.ospedale || '-'}</td><td><strong>Città:</strong> ${m.citta || '-'}</td></tr>
                        <tr><td style="padding:5px 0;"><strong>Telefono / Cellulare:</strong> ${m.cellulare || '-'}</td><td><strong>Email:</strong> ${m.email || '-'}</td></tr>
                        <tr><td colspan="2" style="padding:5px 0;"><strong>Indirizzo:</strong> ${m.indirizzo_struttura || '-'}</td></tr>
                    </table>
                    <h3 style="background:#f1f5f9;padding:8px 12px;border-radius:6px;font-size:14px;">2. Prodotti / Aree di Interesse</h3>
                    <p style="font-size:13px;margin:8px 0 14px;">${prods}</p>
                    <h3 style="background:#f1f5f9;padding:8px 12px;border-radius:6px;font-size:14px;">3. Disponibilità Settimanale al Ricontatto</h3>
                    <table style="width:100%;border-collapse:collapse;font-size:12px;margin-bottom:14px;">${dispRows}</table>
                    <h3 style="background:#f1f5f9;padding:8px 12px;border-radius:6px;font-size:14px;">4. Consenso Privacy GDPR e Firma Grafometrica</h3>
                    <p style="font-size:10px;color:#475569;text-align:justify;line-height:1.4;">${(appConfig && appConfig.informativa_privacy) || DEFAULT_PRIVACY}</p>
                    <div style="margin-top:12px;display:flex;justify-content:space-between;align-items:center;">
                        <div style="font-size:12px;"><strong>Consenso prestato:</strong> SÌ<br><strong>Data e Ora:</strong> ${m.data_ora_inserimento || '-'}</div>
                        <div>${firmaImg}</div>
                    </div>
                </div>
            `;
        }).join('');

        win.document.write(`<html><head><title>Fascicolo Schede Medici</title></head><body>${pagesHtml}<script>window.onload=function(){window.print();}</script></body></html>`);
        win.document.close();
    }

    // Modal Consultazione e Modifica
    function openMedicoDetailModal(medicoId) {
        const medico = allMedici.find(m => m.id === medicoId);
        if (!medico) {
            showAlert('Impossibile trovare la scheda del medico selezionato.', 'danger');
            return;
        }

        document.getElementById('edit-id').value = medico.id || '';
        document.getElementById('edit-titolo').value = medico.titolo || 'Dott.';
        document.getElementById('edit-cognome').value = medico.cognome || '';
        document.getElementById('edit-nome').value = medico.nome || '';
        document.getElementById('edit-ospedale').value = medico.ospedale || '';
        document.getElementById('edit-specializzazione').value = medico.specializzazione || '';
        document.getElementById('edit-citta').value = medico.citta || '';
        document.getElementById('edit-indirizzo').value = medico.indirizzo_struttura || '';
        document.getElementById('edit-cellulare').value = medico.cellulare || '';
        document.getElementById('edit-email').value = medico.email || '';
        document.getElementById('edit-prodotti').value = (medico.prodotti_interesse || []).join(', ');
        document.getElementById('edit-note').value = medico.note || '';
        document.getElementById('edit-privacy').checked = medico.privacy_accettata !== false;

        modalTitleEl.textContent = `${medico.titolo || 'Dott.'} ${medico.cognome} ${medico.nome}`;
        modalSubtitleEl.textContent = `ID: ${(medico.id || '').slice(0, 8)} • Evento: ${medico.evento_nome || 'N/D'} • Registrato il: ${medico.data_ora_inserimento || 'N/D'}`;

        const postazione = medico.postazione || 'Non specificata';
        const dataIns = medico.data_ora_inserimento || 'N/D';
        document.getElementById('edit-meta-provenienza').textContent = `Postazione di raccolta: ${postazione} • Data e Ora registrazione: ${dataIns}`;

        // Firma grafometrica preview
        if (medico.firma_base64) {
            editSignatureContainer.innerHTML = `<img src="${medico.firma_base64}" alt="Firma Grafometrica">`;
        } else {
            editSignatureContainer.innerHTML = `<span class="text-muted">Nessuna firma grafometrica acquisita</span>`;
        }

        // Griglia orari
        buildModalScheduleGrid(medico.orari_contatto || []);

        modalDetail.style.display = 'flex';
    }

    function closeModal() {
        modalDetail.style.display = 'none';
    }

    if (btnCloseModal) btnCloseModal.addEventListener('click', closeModal);
    if (btnModalCancel) btnModalCancel.addEventListener('click', closeModal);

    // Costruisce la griglia orari cliccabile nel modal
    function buildModalScheduleGrid(selectedSlots) {
        modalSelectedSlots = new Set(selectedSlots);
        modalScheduleGrid.innerHTML = '';

        const giorni = (appConfig && appConfig.giorni_settimana) || [
            "Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì"
        ];
        const slotKeys = [
            { id: "m1", label: "Mattina 1 (08-11)" },
            { id: "m2", label: "Mattina 2 (11-14)" },
            { id: "p1", label: "Pom. 1 (14-17)" },
            { id: "p2", label: "Pom. 2 (17-20)" }
        ];

        giorni.forEach(giorno => {
            const dayBox = document.createElement('div');
            dayBox.className = 'modal-schedule-day';

            const title = document.createElement('div');
            title.className = 'modal-schedule-day-title';
            title.textContent = giorno;
            dayBox.appendChild(title);

            slotKeys.forEach(slot => {
                const fullKey = `${giorno}_${slot.id}`;
                const pill = document.createElement('button');
                pill.type = 'button';
                pill.className = `slot-pill ${modalSelectedSlots.has(fullKey) ? 'active' : ''}`;
                pill.textContent = slot.label;
                pill.addEventListener('click', () => {
                    if (modalSelectedSlots.has(fullKey)) {
                        modalSelectedSlots.delete(fullKey);
                        pill.classList.remove('active');
                    } else {
                        modalSelectedSlots.add(fullKey);
                        pill.classList.add('active');
                    }
                });
                dayBox.appendChild(pill);
            });

            modalScheduleGrid.appendChild(dayBox);
        });
    }

    // Salva Modifiche Scheda Medico
    formEditMedico.addEventListener('submit', async (e) => {
        e.preventDefault();
        const id = document.getElementById('edit-id').value;
        const currentMedico = allMedici.find(m => m.id === id);
        if (!currentMedico) return;

        const updatedData = {
            ...currentMedico,
            titolo: document.getElementById('edit-titolo').value,
            cognome: document.getElementById('edit-cognome').value.trim(),
            nome: document.getElementById('edit-nome').value.trim(),
            ospedale: document.getElementById('edit-ospedale').value.trim(),
            specializzazione: document.getElementById('edit-specializzazione').value.trim(),
            citta: document.getElementById('edit-citta').value.trim(),
            indirizzo_struttura: document.getElementById('edit-indirizzo').value.trim(),
            cellulare: document.getElementById('edit-cellulare').value.trim(),
            email: document.getElementById('edit-email').value.trim(),
            prodotti_interesse: document.getElementById('edit-prodotti').value
                .split(',')
                .map(s => s.trim())
                .filter(Boolean),
            note: document.getElementById('edit-note').value.trim(),
            orari_contatto: Array.from(modalSelectedSlots),
            privacy_accettata: document.getElementById('edit-privacy').checked
        };

        if (isServerMode) {
            try {
                const res = await fetch(`/api/medici/${id}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(updatedData)
                });
                if (!res.ok) throw new Error('Errore salvataggio modifiche');
            } catch (err) {
                showAlert('Errore durante il salvataggio delle modifiche sul server.', 'danger');
                return;
            }
        }

        // Aggiorna stato locale
        allMedici = allMedici.map(m => m.id === id ? updatedData : m);
        localStorage.setItem(STORAGE_KEY_MEDICI, JSON.stringify(allMedici));
        if (fileSystemHandle) {
            await writeDirectlyToBoundFile(allMedici);
        }

        closeModal();
        showAlert(`✅ Scheda di ${updatedData.cognome} ${updatedData.nome} aggiornata e salvata su archivio_centrale.json.`);
        await loadStats();
        await loadMedici();
    });

    // Elimina Medico dal Modal
    btnModalDelete.addEventListener('click', async () => {
        const id = document.getElementById('edit-id').value;
        const medico = allMedici.find(m => m.id === id);
        if (!confirm(`Vuoi davvero eliminare definitivamente la scheda di ${medico ? medico.cognome + ' ' + medico.nome : id}?`)) return;

        if (isServerMode) {
            try {
                const res = await fetch(`/api/medici/${id}`, { method: 'DELETE' });
                if (!res.ok) throw new Error('Errore cancellazione');
            } catch (err) {
                showAlert('Errore durante l\'eliminazione del contatto.', 'danger');
                return;
            }
        }
        allMedici = allMedici.filter(x => x.id !== id);
        selectedIds.delete(id);
        localStorage.setItem(STORAGE_KEY_MEDICI, JSON.stringify(allMedici));
        if (fileSystemHandle) {
            await writeDirectlyToBoundFile(allMedici);
        }
        closeModal();
        showAlert('Contatto eliminato e database locale aggiornato.');
        await loadStats();
        await loadMedici();
    });

    // Stampa PDF dal Modal
    btnModalPrintPdf.addEventListener('click', () => {
        const id = document.getElementById('edit-id').value;
        if (isServerMode) {
            window.open(`/api/pdf/scheda/${id}`, '_blank');
        } else {
            const medico = allMedici.find(x => x.id === id);
            if (medico) printRichSchedaFallback([medico]);
        }
    });

    // Render Tabella Medici
    function renderTable(medici) {
        mediciTbody.innerHTML = '';
        if (medici.length === 0) {
            mediciTbody.innerHTML = `<tr><td colspan="10" class="text-center text-muted">Nessun medico trovato con i filtri attuali.</td></tr>`;
            updateSelectedCounter();
            return;
        }

        medici.forEach(m => {
            const tr = document.createElement('tr');
            tr.className = 'clickable-row';
            const isChecked = selectedIds.has(m.id);
            const prods = (m.prodotti_interesse && m.prodotti_interesse.length > 0)
                ? m.prodotti_interesse.join(', ')
                : '-';

            const titStr = m.titolo || 'Dott.';
            tr.innerHTML = `
                <td><input type="checkbox" class="row-checkbox" data-id="${m.id}" ${isChecked ? 'checked' : ''}></td>
                <td><strong class="doctor-name-link" data-id="${m.id}" style="cursor: pointer; color: var(--primary); text-decoration: underline;">${titStr} ${m.cognome} ${m.nome}</strong></td>
                <td>${m.ospedale || '-'}</td>
                <td>${m.specializzazione || '-'}</td>
                <td>${m.citta || '-'}</td>
                <td>📞 ${m.cellulare || '-'}<br>✉️ ${m.email || '-'}</td>
                <td>${prods}</td>
                <td><span class="breakdown-badge" style="font-size: 11px;">${m.evento_nome || '-'}</span></td>
                <td>${m.data_ora_inserimento || '-'}</td>
                <td>
                    <div style="display: flex; gap: 6px; justify-content: flex-end;">
                        <button class="btn btn-primary btn-sm btn-edit-single" data-id="${m.id}" title="Consulta e Modifica Scheda">👁️ Scheda</button>
                        <button class="btn btn-outline btn-sm btn-print-single" data-id="${m.id}" title="Stampa Scheda PDF">🖨️ PDF</button>
                        <button class="btn btn-outline btn-sm btn-delete-single" data-id="${m.id}" title="Elimina scheda" style="color: #dc2626; border-color: #fecaca;">🗑️</button>
                    </div>
                </td>
            `;
            mediciTbody.appendChild(tr);
        });

        // Event listeners checkbox riga
        mediciTbody.querySelectorAll('.row-checkbox').forEach(cb => {
            cb.addEventListener('change', () => {
                const id = cb.getAttribute('data-id');
                if (cb.checked) {
                    selectedIds.add(id);
                } else {
                    selectedIds.delete(id);
                }
                updateSelectedCounter();
            });
        });

        // Event listeners apertura scheda per modifica / consultazione
        mediciTbody.querySelectorAll('.btn-edit-single, .doctor-name-link').forEach(el => {
            el.addEventListener('click', (e) => {
                e.stopPropagation();
                const id = el.getAttribute('data-id');
                openMedicoDetailModal(id);
            });
        });

        // Event listener stampa singolo
        mediciTbody.querySelectorAll('.btn-print-single').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const id = btn.getAttribute('data-id');
                if (isServerMode) {
                    window.open(`/api/pdf/scheda/${id}`, '_blank');
                } else {
                    const medico = medici.find(x => x.id === id);
                    if (medico) printRichSchedaFallback([medico]);
                }
            });
        });

        // Event listener elimina singolo
        mediciTbody.querySelectorAll('.btn-delete-single').forEach(btn => {
            btn.addEventListener('click', async (e) => {
                e.stopPropagation();
                const id = btn.getAttribute('data-id');
                const medico = medici.find(x => x.id === id);
                if (!confirm(`Vuoi davvero eliminare la scheda di ${medico ? medico.cognome + ' ' + medico.nome : id}?`)) return;

                if (isServerMode) {
                    try {
                        const res = await fetch(`/api/medici/${id}`, { method: 'DELETE' });
                        if (!res.ok) throw new Error('Errore cancellazione');
                    } catch (err) {
                        showAlert('Errore durante l\'eliminazione del contatto.', 'danger');
                        return;
                    }
                }
                allMedici = allMedici.filter(x => x.id !== id);
                selectedIds.delete(id);
                localStorage.setItem(STORAGE_KEY_MEDICI, JSON.stringify(allMedici));
                if (fileSystemHandle) {
                    await writeDirectlyToBoundFile(allMedici);
                }
                showAlert('Contatto eliminato e file archivio_centrale.json aggiornato.');
                await loadStats();
                await loadMedici();
            });
        });

        updateSelectedCounter();
    }

    // Selezione di tutti
    selectAllCheckbox.addEventListener('change', () => {
        const checked = selectAllCheckbox.checked;
        mediciTbody.querySelectorAll('.row-checkbox').forEach(cb => {
            cb.checked = checked;
            const id = cb.getAttribute('data-id');
            if (checked) selectedIds.add(id);
            else selectedIds.delete(id);
        });
        updateSelectedCounter();
    });

    function updateSelectedCounter() {
        const currentSelectedCountEl = document.getElementById('selected-count');
        if (currentSelectedCountEl) {
            if (selectedIds.size > 0) {
                currentSelectedCountEl.textContent = `${selectedIds.size} selezionati`;
            } else {
                currentSelectedCountEl.textContent = 'Tutti i filtrati';
            }
        }

        if (btnDeleteSelected) {
            if (selectedIds.size > 0) {
                btnDeleteSelected.style.display = 'inline-flex';
                if (selectedDeleteCountEl) selectedDeleteCountEl.textContent = selectedIds.size;
            } else {
                btnDeleteSelected.style.display = 'none';
            }
        }
    }

    // Cancellazione Multipla Medici Selezionati
    if (btnDeleteSelected) {
        btnDeleteSelected.addEventListener('click', async () => {
            if (selectedIds.size === 0) return;
            const count = selectedIds.size;
            if (!confirm(`Sei sicuro di voler eliminare DEFINITIVAMENTE i ${count} medici selezionati dal database centrale?`)) {
                return;
            }

            const idsArray = Array.from(selectedIds);
            if (isServerMode) {
                try {
                    const res = await fetch('/api/medici/batch-delete', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(idsArray)
                    });
                    if (!res.ok) throw new Error('Errore cancellazione multipla');
                } catch (err) {
                    showAlert('Errore durante la cancellazione multipla sul server.', 'danger');
                    return;
                }
            }

            allMedici = allMedici.filter(m => !selectedIds.has(m.id));
            selectedIds.clear();
            selectAllCheckbox.checked = false;
            localStorage.setItem(STORAGE_KEY_MEDICI, JSON.stringify(allMedici));

            if (fileSystemHandle) {
                await writeDirectlyToBoundFile(allMedici);
            }

            showAlert(`✅ ${count} medici eliminati con successo e file archivio_centrale.json aggiornato.`);
            await loadStats();
            await loadMedici();
        });
    }

    // Filtri
    let filterTimeout = null;
    function triggerFilter() {
        clearTimeout(filterTimeout);
        filterTimeout = setTimeout(loadMedici, 200);
    }

    filterSearch.addEventListener('input', triggerFilter);
    filterEvento.addEventListener('change', loadMedici);
    filterSpec.addEventListener('input', triggerFilter);
    filterCitta.addEventListener('input', triggerFilter);

    btnResetFilters.addEventListener('click', () => {
        filterSearch.value = '';
        filterEvento.value = '';
        filterSpec.value = '';
        filterCitta.value = '';
        selectedIds.clear();
        selectAllCheckbox.checked = false;
        loadMedici();
    });

    // Stampa Fascicolo Multiplo
    btnPrintMulti.addEventListener('click', async () => {
        const idsArray = Array.from(selectedIds);

        if (!isServerMode) {
            const toPrint = idsArray.length > 0
                ? filteredMedici.filter(m => selectedIds.has(m.id))
                : filteredMedici;
            if (toPrint.length === 0) {
                showAlert('Nessun medico da stampare.', 'danger');
                return;
            }
            printRichSchedaFallback(toPrint);
            return;
        }

        const queryParams = new URLSearchParams();
        if (filterSearch.value.trim()) queryParams.append('search', filterSearch.value.trim());
        if (filterEvento.value) queryParams.append('evento', filterEvento.value);
        if (filterSpec.value.trim()) queryParams.append('specializzazione', filterSpec.value.trim());
        if (filterCitta.value.trim()) queryParams.append('citta', filterCitta.value.trim());

        btnPrintMulti.disabled = true;
        btnPrintMulti.textContent = '⏳ Generazione PDF...';

        try {
            const res = await fetch(`/api/pdf-multiplo?${queryParams.toString()}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(idsArray)
            });

            if (!res.ok) throw new Error('Errore nella generazione del fascicolo PDF');
            const blob = await res.blob();
            const url = window.URL.createObjectURL(blob);
            window.open(url, '_blank');
        } catch (e) {
            showAlert('Errore durante la generazione del fascicolo PDF.', 'danger');
        } finally {
            btnPrintMulti.disabled = false;
            btnPrintMulti.innerHTML = `🖨️ Stampa Fascicolo PDF (<span id="selected-count">${selectedIds.size > 0 ? selectedIds.size + ' selezionati' : 'Tutti i filtrati'}</span>)`;
        }
    });

    // Esporta CSV
    btnExportCsv.addEventListener('click', () => {
        if (isServerMode) {
            const queryParams = new URLSearchParams();
            if (filterSearch.value.trim()) queryParams.append('search', filterSearch.value.trim());
            if (filterEvento.value) queryParams.append('evento', filterEvento.value);
            if (filterSpec.value.trim()) queryParams.append('specializzazione', filterSpec.value.trim());
            if (filterCitta.value.trim()) queryParams.append('citta', filterCitta.value.trim());

            window.location.href = `/api/export-csv?${queryParams.toString()}`;
            return;
        }

        // Export CSV locale con BOM UTF-8 per Excel
        if (filteredMedici.length === 0) {
            showAlert('Nessun contatto da esportare.', 'danger');
            return;
        }
        const headers = [
            'ID', 'Titolo', 'Cognome', 'Nome', 'Ospedale / Struttura', 'Specializzazione',
            'Città', 'Indirizzo Struttura', 'Cellulare', 'Email', 'Prodotti di Interesse',
            'Disponibilità Orarie', 'Consenso Privacy', 'Data Ora Inserimento', 'Postazione',
            'Evento', 'Data Inizio Evento', 'Data Fine Evento', 'Luogo Evento'
        ];
        const esc = v => `"${String(v == null ? '' : v).replace(/"/g, '""')}"`;
        const rows = [headers.join(';')];
        filteredMedici.forEach(m => {
            const prods = (m.prodotti_interesse || []).join(', ');
            const disp = Object.entries(m.disponibilita || {}).map(([g, f]) => `${g}: ${(f || []).join(', ')}`).join(' | ');
            rows.push([
                m.id, m.titolo || 'Dott.', m.cognome, m.nome, m.ospedale, m.specializzazione,
                m.citta, m.indirizzo_struttura || '', m.cellulare, m.email, prods,
                disp, m.privacy_accettata ? 'SI' : 'NO', m.data_ora_inserimento, m.postazione_id || '',
                m.evento_nome || '', m.evento_data_inizio || '', m.evento_data_fine || '', m.evento_luogo || ''
            ].map(esc).join(';'));
        });
        const csvContent = '\uFEFF' + rows.join('\r\n');
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'esportazione_medici_centrale.csv';
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    });

    // Scarica DB JSON Centrale
    if (btnExportJsonDb) {
        btnExportJsonDb.addEventListener('click', () => {
            if (isServerMode) {
                window.location.href = '/api/export-json';
            } else {
                triggerImmediateJsonDownload(allMedici, 'archivio_centrale.json');
            }
        });
    }

    // Avvio
    (async () => {
        await loadConfig();
        await loadStats();
        await loadMedici();
    })();
});
