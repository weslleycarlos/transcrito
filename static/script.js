// DOM Elements
const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const uploadProgress = document.getElementById('uploadProgress');
const uploadStatus = document.getElementById('uploadStatus');
const progressFill = document.getElementById('progressFill');
const searchInput = document.getElementById('searchInput');
const clearSearchBtn = document.getElementById('clearSearchBtn');
const transcriptionsList = document.getElementById('transcriptionsList');
const count = document.getElementById('count');
const refreshBtn = document.getElementById('refreshBtn');
const reloadListBtn = document.getElementById('reloadListBtn');
const deleteAllBtn = document.getElementById('deleteAllBtn');
const dirInfo = document.getElementById('dirInfo');
const statsBar = document.getElementById('statsBar');
const termsContainer = document.getElementById('termsContainer');
const toggleFiltersBtn = document.getElementById('toggleFiltersBtn');
const filtersPanel = document.getElementById('filtersPanel');

// Filter elements
const minDuration = document.getElementById('minDuration');
const maxDuration = document.getElementById('maxDuration');
const minSize = document.getElementById('minSize');
const maxSize = document.getElementById('maxSize');
const statusFilter = document.getElementById('statusFilter');
const dateFrom = document.getElementById('dateFrom');
const dateTo = document.getElementById('dateTo');
const applyFiltersBtn = document.getElementById('applyFiltersBtn');
const clearFiltersBtn = document.getElementById('clearFiltersBtn');

// Modal elements
const detailsModal = document.getElementById('detailsModal');
const closeModalBtn = document.getElementById('closeModalBtn');
const copyTextBtn = document.getElementById('copyTextBtn');
const downloadTextBtn = document.getElementById('downloadTextBtn');
const retranscribeBtn = document.getElementById('retranscribeBtn');
const deleteOneBtn = document.getElementById('deleteOneBtn');
const audioPlayer = document.getElementById('audioPlayer');

// Confirm modal
const confirmModal = document.getElementById('confirmModal');
const closeConfirmBtn = document.getElementById('closeConfirmBtn');
const confirmYesBtn = document.getElementById('confirmYesBtn');
const confirmNoBtn = document.getElementById('confirmNoBtn');
const confirmMessage = document.getElementById('confirmMessage');
const deleteFilesCheckbox = document.getElementById('deleteFilesCheckbox');

let allTranscriptions = [];
let currentConfirmAction = null;
let eventSource = null;  // Para SSE

// Progress elements
const progressPanel = document.getElementById('progressPanel');
const progressPercent = document.getElementById('progressPercent');
const progressFillLarge = document.getElementById('progressFillLarge');
const progressCurrent = document.getElementById('progressCurrent');
const progressTotal = document.getElementById('progressTotal');
const progressSuccess = document.getElementById('progressSuccess');
const progressErrors = document.getElementById('progressErrors');
const currentFileName = document.getElementById('currentFileName');
const progressLog = document.getElementById('progressLog');
const stopRefreshBtn = document.getElementById('stopRefreshBtn');

// ============ Inicialização ============
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    loadTranscriptions();
    loadStats();
    loadFrequentTerms();
    getDirectory();
});

function setupEventListeners() {
    // Upload
    uploadArea.addEventListener('click', () => fileInput.click());
    uploadArea.addEventListener('dragover', handleDragOver);
    uploadArea.addEventListener('dragleave', handleDragLeave);
    uploadArea.addEventListener('drop', handleDrop);
    fileInput.addEventListener('change', handleFileSelect);

    // Search
    searchInput.addEventListener('input', debounce(handleSearch, 300));
    clearSearchBtn.addEventListener('click', clearSearch);
    toggleFiltersBtn.addEventListener('click', toggleFilters);
    applyFiltersBtn.addEventListener('click', applyFilters);
    clearFiltersBtn.addEventListener('click', clearFilters);

    // Buttons
    refreshBtn.addEventListener('click', handleRefresh);
    stopRefreshBtn.addEventListener('click', stopRefresh);
    reloadListBtn.addEventListener('click', () => {
        loadTranscriptions();
        loadStats();
        loadFrequentTerms();
    });
    deleteAllBtn.addEventListener('click', () => showConfirm('deleteAll'));

    // Modal
    closeModalBtn.addEventListener('click', closeModal);
    detailsModal.addEventListener('click', closeModalOnOverlay);
    copyTextBtn.addEventListener('click', copyToClipboard);
    downloadTextBtn.addEventListener('click', downloadAsText);
    retranscribeBtn.addEventListener('click', handleRetranscribe);
    deleteOneBtn.addEventListener('click', () => showConfirm('deleteOne'));

    // Confirm modal
    closeConfirmBtn.addEventListener('click', closeConfirmModal);
    confirmNoBtn.addEventListener('click', closeConfirmModal);
    confirmYesBtn.addEventListener('click', executeConfirmAction);
    confirmModal.addEventListener('click', (e) => {
        if (e.target === confirmModal) closeConfirmModal();
    });
}

// ============ Debounce ============
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// ============ Upload ============
function handleDragOver(e) {
    e.preventDefault();
    uploadArea.classList.add('dragover');
}

function handleDragLeave(e) {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
}

function handleDrop(e) {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        fileInput.files = files;
        handleFileSelect();
    }
}

function handleFileSelect() {
    const file = fileInput.files[0];
    if (!file) return;
    uploadFile(file);
}

function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);

    uploadProgress.style.display = 'block';
    uploadStatus.textContent = `Enviando ${file.name}...`;
    progressFill.style.width = '0%';

    const xhr = new XMLHttpRequest();

    xhr.upload.addEventListener('progress', (e) => {
        if (e.lengthComputable) {
            const percentComplete = (e.loaded / e.total) * 100;
            progressFill.style.width = percentComplete + '%';
            if (percentComplete < 100) {
                uploadStatus.textContent = `Enviando ${file.name}... ${Math.round(percentComplete)}%`;
            } else {
                uploadStatus.textContent = `Transcrevendo ${file.name}... Aguarde...`;
            }
        }
    });

    xhr.addEventListener('load', () => {
        if (xhr.status === 200) {
            showToast('✓ Transcrição concluída!', 'success');
            uploadProgress.style.display = 'none';
            fileInput.value = '';
            loadTranscriptions();
            loadStats();
            loadFrequentTerms();
        } else {
            const error = JSON.parse(xhr.responseText);
            showToast(`Erro: ${error.error}`, 'error');
            uploadProgress.style.display = 'none';
        }
    });

    xhr.addEventListener('error', () => {
        showToast('Erro ao enviar arquivo', 'error');
        uploadProgress.style.display = 'none';
    });

    xhr.open('POST', '/api/upload');
    xhr.send(formData);
}

// ============ Stats ============
async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const stats = await response.json();
        
        statsBar.innerHTML = `
            <div class="stat-item">
                <div class="stat-value">${stats.total || 0}</div>
                <div class="stat-label">Total</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${stats.completed || 0}</div>
                <div class="stat-label">Concluídos</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${stats.errors || 0}</div>
                <div class="stat-label">Erros</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${formatDuration(stats.total_duration || 0)}</div>
                <div class="stat-label">Duração Total</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${formatFileSize(stats.total_size || 0)}</div>
                <div class="stat-label">Tamanho Total</div>
            </div>
        `;
    } catch (error) {
        console.error('Erro ao carregar estatísticas:', error);
    }
}

// ============ Frequent Terms ============
async function loadFrequentTerms() {
    try {
        const response = await fetch('/api/frequent-terms?limit=15');
        const terms = await response.json();
        
        if (terms.length === 0) {
            termsContainer.innerHTML = '<span style="color: var(--gray-600); font-style: italic;">Nenhum termo ainda</span>';
            return;
        }
        
        termsContainer.innerHTML = terms.map(t => 
            `<span class="term-tag" onclick="searchTerm('${escapeHtml(t.term)}')">${escapeHtml(t.term)}<span class="count">(${t.count})</span></span>`
        ).join('');
    } catch (error) {
        console.error('Erro ao carregar termos frequentes:', error);
    }
}

function searchTerm(term) {
    searchInput.value = term;
    handleSearch();
}

// ============ Filters ============
function toggleFilters() {
    filtersPanel.style.display = filtersPanel.style.display === 'none' ? 'block' : 'none';
}

async function applyFilters() {
    const filters = {
        query: searchInput.value.trim(),
        min_duration: minDuration.value ? parseFloat(minDuration.value) : null,
        max_duration: maxDuration.value ? parseFloat(maxDuration.value) : null,
        min_size: minSize.value ? parseInt(minSize.value) * 1024 : null,
        max_size: maxSize.value ? parseInt(maxSize.value) * 1024 : null,
        status: statusFilter.value || null,
        date_from: dateFrom.value || null,
        date_to: dateTo.value || null
    };

    try {
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(filters)
        });
        const results = await response.json();
        renderTranscriptions(results);
        clearSearchBtn.style.display = 'block';
    } catch (error) {
        console.error('Erro ao aplicar filtros:', error);
        showToast('Erro ao aplicar filtros', 'error');
    }
}

function clearFilters() {
    minDuration.value = '';
    maxDuration.value = '';
    minSize.value = '';
    maxSize.value = '';
    statusFilter.value = '';
    dateFrom.value = '';
    dateTo.value = '';
    searchInput.value = '';
    clearSearchBtn.style.display = 'none';
    loadTranscriptions();
}

// ============ Transcrições ============
async function loadTranscriptions() {
    try {
        const response = await fetch('/api/transcriptions');
        const data = await response.json();
        allTranscriptions = data;
        renderTranscriptions(allTranscriptions);
    } catch (error) {
        console.error('Erro ao carregar transcrições:', error);
        showToast('Erro ao carregar transcrições', 'error');
    }
}

function renderTranscriptions(transcriptions) {
    count.textContent = transcriptions.length;

    if (transcriptions.length === 0) {
        transcriptionsList.innerHTML = '<p class="empty-state">Nenhuma transcrição encontrada.</p>';
        return;
    }

    transcriptionsList.innerHTML = transcriptions.map(t => `
        <div class="transcription-item" onclick="showDetails('${escapeAttr(t.filename)}')">
            <div class="item-header">
                <div class="item-filename">📄 ${escapeHtml(t.original_filename)}</div>
                <span class="item-status status-${t.status}">${t.status}</span>
            </div>
            <div class="item-meta">
                <span>💾 ${formatFileSize(t.file_size)}</span>
                <span>⏱️ ${t.duration ? formatDuration(t.duration) : 'N/A'}</span>
                <span>📅 ${formatDate(t.created_at)}</span>
            </div>
            ${t.text ? `<div class="item-preview">${escapeHtml(t.text)}</div>` : '<div class="item-preview"><em>Sem transcrição</em></div>'}
        </div>
    `).join('');
}

// ============ Busca ============
async function handleSearch() {
    const query = searchInput.value.trim();
    
    if (query.length === 0) {
        clearSearchBtn.style.display = 'none';
        renderTranscriptions(allTranscriptions);
    } else {
        clearSearchBtn.style.display = 'block';
        try {
            const response = await fetch('/api/search', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query })
            });
            const results = await response.json();
            renderTranscriptions(results);
        } catch (error) {
            console.error('Erro na busca:', error);
        }
    }
}

function clearSearch() {
    searchInput.value = '';
    clearSearchBtn.style.display = 'none';
    renderTranscriptions(allTranscriptions);
    searchInput.focus();
}

// ============ Refresh com SSE ============
async function handleRefresh() {
    // Primeiro, verificar quantos arquivos pendentes existem
    try {
        refreshBtn.disabled = true;
        refreshBtn.innerHTML = '<span class="spinning">🔄</span> Verificando...';
        
        const response = await fetch('/api/refresh', { method: 'POST' });
        const data = await response.json();
        
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = '🔄 Carregar Novos';
        
        if (data.pending_count === 0) {
            showToast('Nenhum arquivo novo encontrado', 'info');
            return;
        }
        
        // Mostrar informações detalhadas
        const msg = `📊 Arquivos encontrados:\n\n` +
            `• Novos para processar: ${data.pending_count.toLocaleString()}\n` +
            `• Já transcritos: ${data.total_existing.toLocaleString()}\n` +
            `• Total na pasta: ${data.total_in_folder.toLocaleString()}\n\n` +
            `⚡ Usando modelo RÁPIDO (tiny) para processamento inicial.\n` +
            `Use "Retranscrever" depois para melhor qualidade.\n\n` +
            `Continuar processamento?`;
        
        if (!confirm(msg)) {
            return;
        }
        
        // Iniciar processamento com SSE
        startRefreshStream();
        
    } catch (error) {
        console.error('Erro ao verificar arquivos:', error);
        showToast('Erro ao verificar arquivos', 'error');
        refreshBtn.disabled = false;
        refreshBtn.innerHTML = '🔄 Carregar Novos';
    }
}

function startRefreshStream() {
    // Mostrar painel de progresso
    progressPanel.style.display = 'block';
    refreshBtn.style.display = 'none';
    stopRefreshBtn.style.display = 'inline-flex';
    
    // Resetar valores
    progressPercent.textContent = '0%';
    progressFillLarge.style.width = '0%';
    progressCurrent.textContent = '0';
    progressTotal.textContent = '0';
    progressSuccess.textContent = '0';
    progressErrors.textContent = '0';
    currentFileName.textContent = 'Iniciando...';
    progressLog.innerHTML = '';
    
    // Conectar ao SSE
    eventSource = new EventSource('/api/refresh-stream');
    
    eventSource.onmessage = function(event) {
        const data = JSON.parse(event.data);
        handleSSEMessage(data);
    };
    
    eventSource.onerror = function(error) {
        console.error('Erro no SSE:', error);
        eventSource.close();
        finishRefresh();
        showToast('Erro na conexão com o servidor', 'error');
    };
}

function handleSSEMessage(data) {
    const time = new Date().toLocaleTimeString('pt-BR');
    
    switch(data.type) {
        case 'start':
            progressTotal.textContent = data.total;
            addLogEntry(`Iniciando processamento de ${data.total} arquivos...`, 'processing', time);
            break;
            
        case 'processing':
            progressCurrent.textContent = data.current;
            currentFileName.textContent = data.filename;
            updateProgress(data.current, data.total);
            break;
            
        case 'success':
            progressSuccess.textContent = data.processed;
            addLogEntry(`✓ ${data.filename}`, 'success', time);
            updateProgress(data.current, data.total);
            // Atualizar lista a cada 10 arquivos
            if (data.processed % 10 === 0) {
                loadTranscriptions();
            }
            break;
            
        case 'error_file':
            progressErrors.textContent = data.errors;
            addLogEntry(`✗ ${data.filename}: ${data.error}`, 'error', time);
            updateProgress(data.current, data.total);
            break;
            
        case 'complete':
            addLogEntry(`Concluído! ${data.processed} processados, ${data.errors} erros`, 'success', time);
            eventSource.close();
            finishRefresh();
            showToast(`Processamento concluído: ${data.processed} arquivos`, 'success');
            loadTranscriptions();
            loadStats();
            loadFrequentTerms();
            break;
            
        case 'error':
            addLogEntry(`Erro: ${data.message}`, 'error', time);
            eventSource.close();
            finishRefresh();
            showToast(`Erro: ${data.message}`, 'error');
            break;
    }
}

function updateProgress(current, total) {
    const percent = Math.round((current / total) * 100);
    progressPercent.textContent = `${percent}%`;
    progressFillLarge.style.width = `${percent}%`;
}

function addLogEntry(message, type, time) {
    const entry = document.createElement('div');
    entry.className = `log-entry log-${type}`;
    entry.innerHTML = `<span class="log-time">${time}</span>${escapeHtml(message)}`;
    progressLog.appendChild(entry);
    progressLog.scrollTop = progressLog.scrollHeight;
}

function stopRefresh() {
    if (eventSource) {
        eventSource.close();
        eventSource = null;
    }
    addLogEntry('Processamento interrompido pelo usuário', 'error', new Date().toLocaleTimeString('pt-BR'));
    finishRefresh();
    showToast('Processamento interrompido', 'info');
    loadTranscriptions();
    loadStats();
}

function finishRefresh() {
    refreshBtn.style.display = 'inline-flex';
    stopRefreshBtn.style.display = 'none';
    currentFileName.textContent = 'Concluído';
}

// ============ Diretório ============
async function getDirectory() {
    try {
        const response = await fetch('/api/directory');
        const data = await response.json();
        dirInfo.textContent = `📁 ${data.directory}`;
    } catch (error) {
        console.error('Erro ao obter diretório:', error);
    }
}

// ============ Modal de Detalhes ============
async function showDetails(filename) {
    try {
        const response = await fetch(`/api/transcriptions/${encodeURIComponent(filename)}`);
        const t = await response.json();

        document.getElementById('detailFilename').textContent = t.original_filename;
        document.getElementById('detailSize').textContent = formatFileSize(t.file_size);
        document.getElementById('detailDuration').textContent = t.duration ? formatDuration(t.duration) : 'N/A';
        document.getElementById('detailStatus').textContent = t.status;
        document.getElementById('detailDate').textContent = new Date(t.created_at).toLocaleString('pt-BR');
        document.getElementById('detailText').textContent = t.text || 'Sem transcrição';
        document.getElementById('modalTitle').textContent = `Detalhes: ${t.original_filename}`;

        // Configurar player de áudio
        audioPlayer.src = `/api/audio/${encodeURIComponent(filename)}`;

        detailsModal.dataset.filename = filename;
        detailsModal.style.display = 'flex';
    } catch (error) {
        console.error('Erro ao carregar detalhes:', error);
        showToast('Erro ao carregar detalhes', 'error');
    }
}

function closeModal() {
    detailsModal.style.display = 'none';
    audioPlayer.pause();
    audioPlayer.src = '';
}

function closeModalOnOverlay(e) {
    if (e.target === detailsModal) {
        closeModal();
    }
}

function copyToClipboard() {
    const text = document.getElementById('detailText').textContent;
    navigator.clipboard.writeText(text).then(() => {
        showToast('Texto copiado!', 'success');
    }).catch(err => {
        showToast('Erro ao copiar', 'error');
    });
}

function downloadAsText() {
    const text = document.getElementById('detailText').textContent;
    const originalFilename = document.getElementById('detailFilename').textContent;
    
    const element = document.createElement('a');
    element.setAttribute('href', 'data:text/plain;charset=utf-8,' + encodeURIComponent(text));
    element.setAttribute('download', originalFilename.replace(/\.[^/.]+$/, '.txt'));
    element.style.display = 'none';
    
    document.body.appendChild(element);
    element.click();
    document.body.removeChild(element);
    
    showToast('Arquivo baixado!', 'success');
}

async function handleRetranscribe() {
    const filename = detailsModal.dataset.filename;
    
    retranscribeBtn.disabled = true;
    retranscribeBtn.innerHTML = '<span class="spinning">🔄</span> Transcrevendo...';

    try {
        const response = await fetch(`/api/retranscribe/${encodeURIComponent(filename)}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ high_quality: true })
        });
        
        const data = await response.json();
        
        if (response.ok) {
            showToast('Re-transcrição concluída!', 'success');
            document.getElementById('detailText').textContent = data.text;
            loadTranscriptions();
            loadFrequentTerms();
        } else {
            showToast(data.error || 'Erro na re-transcrição', 'error');
        }
    } catch (error) {
        console.error('Erro na re-transcrição:', error);
        showToast('Erro na re-transcrição', 'error');
    } finally {
        retranscribeBtn.disabled = false;
        retranscribeBtn.innerHTML = '🔄 Re-transcrever (Alta Qualidade)';
    }
}

// ============ Confirmação ============
function showConfirm(action) {
    currentConfirmAction = action;
    
    if (action === 'deleteAll') {
        confirmMessage.textContent = 'Tem certeza que deseja deletar TODAS as transcrições?';
        deleteFilesCheckbox.parentElement.style.display = 'flex';
    } else if (action === 'deleteOne') {
        confirmMessage.textContent = 'Tem certeza que deseja deletar esta transcrição?';
        deleteFilesCheckbox.parentElement.style.display = 'flex';
    }
    
    deleteFilesCheckbox.checked = false;
    confirmModal.style.display = 'flex';
}

function closeConfirmModal() {
    confirmModal.style.display = 'none';
    currentConfirmAction = null;
}

async function executeConfirmAction() {
    const deleteFiles = deleteFilesCheckbox.checked;
    
    if (currentConfirmAction === 'deleteAll') {
        await deleteAllTranscriptions(deleteFiles);
    } else if (currentConfirmAction === 'deleteOne') {
        await deleteOneTranscription(deleteFiles);
    }
    
    closeConfirmModal();
}

async function deleteAllTranscriptions(deleteFiles) {
    try {
        const response = await fetch(`/api/transcriptions?delete_files=${deleteFiles}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            showToast('Todas as transcrições foram deletadas', 'success');
            loadTranscriptions();
            loadStats();
            loadFrequentTerms();
        } else {
            showToast('Erro ao deletar transcrições', 'error');
        }
    } catch (error) {
        console.error('Erro ao deletar:', error);
        showToast('Erro ao deletar transcrições', 'error');
    }
}

async function deleteOneTranscription(deleteFile) {
    const filename = detailsModal.dataset.filename;
    
    try {
        const response = await fetch(`/api/transcriptions/${encodeURIComponent(filename)}?delete_file=${deleteFile}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            showToast('Transcrição deletada', 'success');
            closeModal();
            loadTranscriptions();
            loadStats();
            loadFrequentTerms();
        } else {
            showToast('Erro ao deletar transcrição', 'error');
        }
    } catch (error) {
        console.error('Erro ao deletar:', error);
        showToast('Erro ao deletar transcrição', 'error');
    }
}

// ============ Utilitários ============
function formatFileSize(bytes) {
    if (!bytes) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

function formatDuration(seconds) {
    if (!seconds) return '0s';
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    if (hours > 0) {
        return `${hours}h ${minutes}m`;
    } else if (minutes > 0) {
        return `${minutes}m ${secs}s`;
    } else {
        return `${secs}s`;
    }
}

function formatDate(dateString) {
    return new Date(dateString).toLocaleString('pt-BR', {
        year: '2-digit',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function escapeAttr(text) {
    if (!text) return '';
    return text.replace(/'/g, "\\'").replace(/"/g, '\\"');
}

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// Expor função para uso em onclick
window.showDetails = showDetails;
window.searchTerm = searchTerm;
