/**
 * Sistema de Transcrição - Frontend JavaScript
 * Gerencia autenticação, projetos e transcrições
 */

const API_BASE = '/api';
let currentUser = null;
let currentProject = null;
let token = null;
let eventSource = null;
let transcriptionState = {
    page: 1,
    perPage: 50,
    sort: 'file_date',
    order: 'desc',
    query: '',
    dateFrom: '',
    dateTo: '',
    minSize: '',
    maxSize: '',
    minDuration: '',
    maxDuration: '',
    status: ''
};

const LOG_MAX_ENTRIES = 200;
let logBuffer = [];
let logFlushTimer = null;
let lastTranscriptionRefresh = 0;
const REFRESH_THROTTLE_MS = 10000;

const STATUS_LABELS = {
    'completed':  'Concluído',
    'processing': 'Processando',
    'error':      'Erro',
    'pending':    'Pendente',
};
function statusLabel(s) { return STATUS_LABELS[s] || s; }

const WHISPER_MODELS = [
    { id: 'tiny',   name: 'tiny',   speed: 'Muito rápido (~10×)', desc: 'Básica — ideal para testes',   vram: '~1 GB' },
    { id: 'base',   name: 'base',   speed: 'Rápido (~7×)',        desc: 'Boa qualidade geral',          vram: '~1 GB', recommended: true },
    { id: 'small',  name: 'small',  speed: 'Equilibrado (~4×)',   desc: 'Equilibrado',                  vram: '~2 GB' },
    { id: 'medium', name: 'medium', speed: 'Moderado (~2×)',      desc: 'Excelente precisão',           vram: '~5 GB' },
    { id: 'large',  name: 'large',  speed: 'Lento (1×)',          desc: 'Qualidade máxima',             vram: '~10 GB' },
];

// ========== Model Selection ==========
function renderModelOptions(containerId, selectedModel, groupName) {
    const container = document.getElementById(containerId);
    if (!container) return;
    container.innerHTML = WHISPER_MODELS.map(m => `
        <label class="model-option${m.id === selectedModel ? ' selected' : ''}">
            <input type="radio" name="${groupName}" value="${m.id}" ${m.id === selectedModel ? 'checked' : ''} style="display:none">
            <div class="model-option-name">${m.name}${m.recommended ? ' <span class="model-option-badge">Recomendado</span>' : ''}</div>
            <div class="model-option-speed">${m.speed}</div>
            <small>${m.desc} — VRAM: ${m.vram}</small>
        </label>
    `).join('');
    container.querySelectorAll('.model-option').forEach(card => {
        card.addEventListener('click', () => {
            container.querySelectorAll('.model-option').forEach(c => c.classList.remove('selected'));
            card.classList.add('selected');
            card.querySelector('input[type=radio]').checked = true;
        });
    });
}

async function checkFirstRun() {
    try {
        const cfg = await apiRequest('/utils/config');
        if (cfg.first_run) {
            renderModelOptions('modelFastOptions',    cfg.recommended_fast,    'setup_fast');
            renderModelOptions('modelQualityOptions', cfg.recommended_quality, 'setup_quality');
            document.getElementById('setupModal').classList.remove('d-none');
        }
    } catch (e) {
        console.error('Erro ao verificar first-run:', e);
    }
}

async function saveSetupConfig() {
    const fastInput    = document.querySelector('#modelFastOptions input[type=radio]:checked');
    const qualityInput = document.querySelector('#modelQualityOptions input[type=radio]:checked');
    if (!fastInput || !qualityInput) {
        showToast('Selecione um modelo para cada modo.', 'error');
        return;
    }
    try {
        await apiRequest('/utils/config', {
            method: 'POST',
            body: JSON.stringify({ model_fast: fastInput.value, model_quality: qualityInput.value, setup_done: true })
        });
        document.getElementById('setupModal').classList.add('d-none');
        showToast('Configuração salva com sucesso!', 'success');
    } catch (e) {
        showToast('Erro ao salvar configuração: ' + e.message, 'error');
    }
}

async function saveSysConfig() {
    const fastInput    = document.querySelector('#sysModelFastOptions input[type=radio]:checked');
    const qualityInput = document.querySelector('#sysModelQualityOptions input[type=radio]:checked');
    if (!fastInput || !qualityInput) {
        showToast('Selecione um modelo para cada modo.', 'error');
        return;
    }
    try {
        await apiRequest('/utils/config', {
            method: 'POST',
            body: JSON.stringify({ model_fast: fastInput.value, model_quality: qualityInput.value })
        });
        showToast('Modelos atualizados com sucesso!', 'success');
    } catch (e) {
        showToast('Erro ao atualizar modelos: ' + e.message, 'error');
    }
}

// ========== Inicialização ==========
document.addEventListener('DOMContentLoaded', () => {
    initApp();
});

async function initApp() {
    // Verificar se já temos token
    token = localStorage.getItem('token');
    
    // Auto-login para ambiente desktop
    if (!token) {
        try {
            console.log('Iniciando auto-login desktop...');
            const data = await fetch(`${API_BASE}/auth/login`, { method: 'POST' }).then(r => r.json());
            if (data.access_token) {
                token = data.access_token;
                localStorage.setItem('token', token);
            }
        } catch (error) {
            console.error('Falha no auto-login:', error);
        }
    }

    // Carregar usuário
    try {
        currentUser = await apiRequest('/auth/me');
        console.log('Modo Desktop Ativo');
        loadProjects();
        loadHardwareSummary();
        checkFirstRun();
    } catch (error) {
        console.error('Erro ao inicializar:', error);
        showToast('Erro de conexão com o servidor local.', 'error');
    }

    // Event listeners
    setupEventListeners();
}

function setupEventListeners() {
    // Modals
    document.querySelectorAll('.closeModal').forEach(btn => {
        btn.addEventListener('click', () => closeAllModals());
    });

    // Novo projeto
    document.getElementById('newProjectBtn').addEventListener('click', () => {
        // Limpar form
        document.getElementById('newProjectForm').reset();
        document.getElementById('projectId').value = '';
        document.getElementById('projectModalTitle').textContent = 'Novo Projeto';
        document.getElementById('submitProjectBtn').textContent = 'Criar Projeto';
        clearAdditionalDirectories();
        
        document.getElementById('newProjectModal').classList.remove('d-none');
    });

    document.getElementById('newProjectForm').addEventListener('submit', handleCreateProject);

    // User menu
    document.getElementById('userMenu').addEventListener('click', () => {
        if (confirm('Deseja sair?')) {
            logout();
        }
    });

    // System info
    document.getElementById('systemInfoBtn').addEventListener('click', showSystemInfo);

    // Help modal
    document.getElementById('helpBtn').addEventListener('click', () => {
        document.getElementById('helpModal').classList.remove('d-none');
    });
}

async function loadHardwareSummary() {
    try {
        const info = await apiRequest('/utils/hardware-info');
        const summary = document.getElementById('hardwareSummary');
        if (info.gpu && info.gpu.vram_gb > 0) {
            summary.textContent = `GPU: ${info.gpu.model} (${Math.round(info.gpu.vram_gb)}GB)`;
        } else {
            summary.textContent = `CPU Mode (${Math.round(info.ram_gb)}GB RAM)`;
        }
    } catch (e) {
        console.error('Erro ao carregar summary de hardware');
    }
}

// ========== API ==========
async function apiRequest(endpoint, options = {}) {
    if (!token) {
        throw new Error('No token available');
    }
    
    const headers = {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
    };

    const response = await fetch(`${API_BASE}${endpoint}`, {
        ...options,
        headers: { ...headers, ...options.headers }
    });

    if (response.status === 401) {
        logout();
        throw new Error('Não autorizado');
    }

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || 'Erro na requisição');
    }

    return data;
}

// ========== Autenticação ==========
function logout() {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    window.location.href = '/';
}

function updateUserInfo() {
    if (currentUser) {
        document.getElementById('userName').textContent = currentUser.full_name || currentUser.username;
        const avatar = document.getElementById('userAvatar');
        avatar.textContent = (currentUser.full_name || currentUser.username).charAt(0).toUpperCase();
    }
}

// ========== Projetos ==========
async function loadProjects() {
    try {
        const projects = await apiRequest('/projects/?include_stats=true');
        renderProjects(projects);
    } catch (error) {
        showToast('Erro ao carregar projetos', 'error');
    }
}

function renderProjects(projects) {
    const container = document.getElementById('projectsList');

    if (projects.length === 0) {
        container.innerHTML = '<div class="empty-state"><p>Nenhum projeto</p></div>';
        return;
    }

    container.innerHTML = projects.map(p => `
        <div class="project-item ${currentProject && currentProject.id === p.id ? 'active' : ''}" 
             onclick="selectProject(${p.id})">
            <div class="project-name">${escapeHtml(p.name)}</div>
            <div class="project-directory" style="font-size: 0.75rem; color: var(--gray-600); margin-top: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${escapeHtml(p.audio_directory)}">📁 ${escapeHtml(p.audio_directory)}</div>
            <div class="project-stats">
                ${p.stats ? p.stats.completed : 0} transcrições
            </div>
        </div>
    `).join('');
}

async function selectProject(projectId) {
    if (eventSource) {
        eventSource.close();
        eventSource = null;
    }
    try {
        const project = await apiRequest(`/projects/${projectId}`);
        currentProject = project;
        // Update active class without re-fetching all projects
        document.querySelectorAll('.project-item').forEach(el => {
            el.classList.toggle('active', el.getAttribute('onclick') === `selectProject(${projectId})`);
        });
        loadProjectContent();
    } catch (error) {
        showToast('Erro ao carregar projeto', 'error');
    }
}

async function loadProjectContent() {
    if (!currentProject) return;

    const contentArea = document.getElementById('contentArea');

    contentArea.innerHTML = `
        <!-- Stats -->
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-icon">📄</div>
                <div class="stat-label">Total</div>
                <div class="stat-value" id="statTotal">0</div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">✅</div>
                <div class="stat-label">Concluídos</div>
                <div class="stat-value" id="statCompleted">0</div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">⏱️</div>
                <div class="stat-label">Duração Total</div>
                <div class="stat-value" id="statDuration">0m</div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">💾</div>
                <div class="stat-label">Tamanho Total</div>
                <div class="stat-value" id="statSize">0 MB</div>
            </div>
        </div>

        <!-- Project Info -->
        <div class="card">
            <div style="padding: 16px;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 12px;">
                    <div>
                        <h2 class="card-title">${escapeHtml(currentProject.name)}</h2>
                        ${currentProject.description ? `<p style="color: var(--gray-600); margin-top: 4px;">${escapeHtml(currentProject.description)}</p>` : ''}
                    </div>
                    <div class="d-flex gap-2">
                        <button class="btn btn-ghost" onclick="editProject()" title="Editar projeto">✏️</button>
                        <button class="btn btn-ghost" onclick="clearProjectTranscriptions()" title="Limpar transcrições">🗑️</button>
                        <button class="btn btn-danger-ghost" onclick="deleteProjectConfirm()" title="Deletar projeto">❌</button>
                    </div>
                </div>
                <div style="background: var(--gray-100); padding: 8px 12px; border-radius: 4px; margin-bottom: 12px; font-size: 0.875rem;">
                    <strong>📁 Pasta Principal:</strong> <code style="color: var(--gray-700); word-break: break-all;">${escapeHtml(currentProject.audio_directory)}</code>
                    ${currentProject.additional_directories && currentProject.additional_directories.length > 0 ? `
                        <div style="margin-top: 8px;">
                            <strong>📂 Pastas adicionais:</strong>
                            ${currentProject.additional_directories.map(dir => `
                                <div style="margin-top: 4px;"><code style="color: var(--gray-700); word-break: break-all;">${escapeHtml(dir)}</code></div>
                            `).join('')}
                        </div>
                    ` : ''}
                </div>
            </div>
        </div>

        <!-- Actions -->
        <div class="card">
            <div class="card-header">
                <h3 style="margin: 0;">Transcrições</h3>
                <div class="d-flex gap-2">
                    <button class="btn btn-secondary" onclick="scanProjectFiles()">🔍 Escanear Novos Arquivos</button>
                    <button class="btn btn-primary" onclick="showUploadDialog()">📤 Upload de Arquivo</button>
                </div>
            </div>

            <div id="progressSection" class="d-none"></div>
            
            <div class="filter-row">
                <input type="text" id="searchInput" class="form-input" placeholder="Buscar transcrições...">
                <select id="sortSelect" class="form-input">
                    <option value="file_date">Data do arquivo</option>
                    <option value="file_size">Tamanho</option>
                    <option value="duration">Duração</option>
                    <option value="created_at">Data de processamento</option>
                </select>
                <select id="statusFilter" class="form-input">
                    <option value="">Todos os status</option>
                    <option value="completed">Concluídos</option>
                    <option value="processing">Processando</option>
                    <option value="error">Erros</option>
                    <option value="pending">Pendentes</option>
                </select>
                <select id="orderSelect" class="form-input">
                    <option value="desc">Desc</option>
                    <option value="asc">Asc</option>
                </select>
                <input type="date" id="dateFrom" class="form-input" title="Data inicial">
                <input type="date" id="dateTo" class="form-input" title="Data final">
                <input type="number" id="minSize" class="form-input" placeholder="Min MB" min="0">
                <input type="number" id="maxSize" class="form-input" placeholder="Max MB" min="0">
            </div>

            <div class="transcription-list" id="transcriptionList">
                <div class="empty-state">
                    <p>Carregando...</p>
                </div>
            </div>

            <div class="pagination" id="transcriptionPagination"></div>
        </div>
    `;

    // Carregar dados
    loadProjectStats();
    loadTranscriptions();

    // Filtros e busca
    document.getElementById('searchInput').addEventListener('input', debounce(handleSearch, 300));
    document.getElementById('sortSelect').addEventListener('change', handleFiltersChange);
    document.getElementById('statusFilter').addEventListener('change', handleFiltersChange);
    document.getElementById('orderSelect').addEventListener('change', handleFiltersChange);
    document.getElementById('dateFrom').addEventListener('change', handleFiltersChange);
    document.getElementById('dateTo').addEventListener('change', handleFiltersChange);
    document.getElementById('minSize').addEventListener('change', handleFiltersChange);
    document.getElementById('maxSize').addEventListener('change', handleFiltersChange);
}

async function loadProjectStats() {
    try {
        const stats = await apiRequest(`/projects/${currentProject.id}/stats`);
        document.getElementById('statTotal').textContent = stats.total;
        document.getElementById('statCompleted').textContent = stats.completed;
        document.getElementById('statDuration').textContent = formatDuration(stats.total_duration);
        document.getElementById('statSize').textContent = formatFileSize(stats.total_size);
    } catch (error) {
        console.error('Erro ao carregar stats:', error);
    }
}

function buildTranscriptionQueryParams() {
    const params = new URLSearchParams();
    params.set('page', transcriptionState.page);
    params.set('per_page', transcriptionState.perPage);
    params.set('sort', transcriptionState.sort);
    params.set('order', transcriptionState.order);
    if (transcriptionState.query) params.set('query', transcriptionState.query);
    if (transcriptionState.dateFrom) params.set('date_from', transcriptionState.dateFrom);
    if (transcriptionState.dateTo) params.set('date_to', transcriptionState.dateTo);
    if (transcriptionState.status) params.set('status', transcriptionState.status);
    if (transcriptionState.minSize) params.set('min_size', Math.round(parseFloat(transcriptionState.minSize) * 1024 * 1024));
    if (transcriptionState.maxSize) params.set('max_size', Math.round(parseFloat(transcriptionState.maxSize) * 1024 * 1024));
    return params.toString();
}

async function loadTranscriptions() {
    try {
        const queryString = buildTranscriptionQueryParams();
        const transcriptions = await apiRequest(`/projects/${currentProject.id}/transcriptions?${queryString}`);
        renderTranscriptions(transcriptions);
    } catch (error) {
        showToast('Erro ao carregar transcrições', 'error');
    }
}

function renderTranscriptions(response) {
    const container = document.getElementById('transcriptionList');
    const pagination = document.getElementById('transcriptionPagination');
    const transcriptions = Array.isArray(response) ? response : response.items;

    if (!transcriptions || transcriptions.length === 0) {
        container.innerHTML = '<div class="empty-state"><p>Nenhuma transcrição encontrada</p></div>';
        if (pagination) pagination.innerHTML = '';
        return;
    }

    container.innerHTML = transcriptions.map(t => `
        <div class="transcription-item" onclick="showTranscriptionDetails(${t.id})">
            <div class="transcription-header">
                <div class="transcription-filename">${escapeHtml(t.original_filename)}</div>
                <span class="badge badge-${t.status}">${statusLabel(t.status)}</span>
            </div>
            <div class="transcription-meta">
                <span>💾 ${formatFileSize(t.file_size)}</span>
                <span>⏱️ ${formatDuration(t.duration)}</span>
                <span>📅 ${formatDate(t.file_date || t.created_at)}</span>
                ${t.model_used ? `<span>🤖 ${t.model_used}</span>` : ''}
            </div>
            ${t.text ? `<div class="transcription-preview">${escapeHtml(t.text)}</div>` : ''}
        </div>
    `).join('');

    if (pagination && response && response.page) {
        renderPagination(response, pagination);
    }
}

function renderPagination(response, container) {
    const { page, total_pages, total } = response;
    const prevDisabled = page <= 1 ? 'disabled' : '';
    const nextDisabled = page >= total_pages ? 'disabled' : '';
    container.innerHTML = `
        <button class="btn btn-secondary" ${prevDisabled} onclick="goToPage(${page - 1})">◀</button>
        <span>Página ${page} de ${total_pages} (${total})</span>
        <button class="btn btn-secondary" ${nextDisabled} onclick="goToPage(${page + 1})">▶</button>
    `;
}

function goToPage(page) {
    transcriptionState.page = Math.max(1, page);
    loadTranscriptions();
}

async function handleSearch() {
    const query = document.getElementById('searchInput').value;
    transcriptionState.query = query;
    transcriptionState.page = 1;
    try {
        await loadTranscriptions();
    } catch (error) {
        console.error('Erro na busca:', error);
        }
}

function handleFiltersChange() {
    transcriptionState.sort = document.getElementById('sortSelect').value;
    transcriptionState.order = document.getElementById('orderSelect').value;
    transcriptionState.status = document.getElementById('statusFilter').value;
    transcriptionState.dateFrom = document.getElementById('dateFrom').value;
    transcriptionState.dateTo = document.getElementById('dateTo').value;
    transcriptionState.minSize = document.getElementById('minSize').value;
    transcriptionState.maxSize = document.getElementById('maxSize').value;
    transcriptionState.page = 1;
    loadTranscriptions();
}

// ========== Transcrições ==========
async function showTranscriptionDetails(transcriptionId) {
    try {
        const t = await apiRequest(`/transcriptions/${transcriptionId}`);
        
        document.getElementById('transcriptionModalTitle').textContent = t.original_filename;
        document.getElementById('transcriptionDetails').innerHTML = `
            <p><strong>Arquivo:</strong> ${escapeHtml(t.filename)}</p>
            <p><strong>Tamanho:</strong> ${formatFileSize(t.file_size)}</p>
            <p><strong>Duração:</strong> ${formatDuration(t.duration)}</p>
            <p><strong>Status:</strong> <span class="badge badge-${t.status}">${statusLabel(t.status)}</span></p>
            <p><strong>Modelo:</strong> ${t.model_used || 'N/A'}</p>
            <p><strong>Data do Arquivo:</strong> ${formatDate(t.file_date || t.created_at)}</p>
        `;
        document.getElementById('transcriptionText').textContent = t.text || 'Sem transcrição';
        
        // Audio player (adicionar token na query string para autenticação)
        const audioPlayer = document.getElementById('audioPlayer');
        audioPlayer.src = `/api/audio/${currentProject.id}/${encodeURIComponent(t.filename)}?access_token=${token}`;
        
        // Event listeners
        document.getElementById('copyTextBtn').onclick = () => {
            navigator.clipboard.writeText(t.text);
            showToast('Texto copiado!', 'success');
        };

        document.getElementById('downloadTextBtn').onclick = () => {
            const dlFilename = t.original_filename.replace(/\.[^/.]+$/, '.txt');
            if (window.pywebview && window.pywebview.api) {
                window.pywebview.api.export_txt(t.text || '', dlFilename)
                    .then(res => {
                        if (res && res.ok) showToast('Arquivo salvo: ' + res.path, 'success');
                        else if (res && !res.ok) showToast('Download cancelado', 'info');
                    })
                    .catch(() => showToast('Erro ao salvar arquivo', 'error'));
            } else {
                // Fallback para ambiente de browser (dev)
                const blob = new Blob([t.text || ''], { type: 'text/plain;charset=utf-8' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url; a.download = dlFilename;
                document.body.appendChild(a); a.click(); document.body.removeChild(a);
                setTimeout(() => URL.revokeObjectURL(url), 1000);
            }
        };

        document.getElementById('retranscribeBtn').onclick = () => retranscribe(transcriptionId);
        document.getElementById('deleteTranscriptionBtn').onclick = () => deleteTranscription(transcriptionId);

        document.getElementById('transcriptionModal').classList.remove('d-none');
    } catch (error) {
        showToast('Erro ao carregar detalhes', 'error');
    }
}

async function retranscribe(transcriptionId) {
    if (!confirm('Re-transcrever com modelo de alta qualidade? Isso pode demorar mais.')) return;

    try {
        showToast('Re-transcrevendo...', 'info');
        await apiRequest(`/transcriptions/${transcriptionId}/retranscribe`, { method: 'POST' });
        showToast('Re-transcrição concluída!', 'success');
        closeAllModals();
        loadTranscriptions();
        loadProjectStats();
    } catch (error) {
        showToast('Erro ao re-transcrever', 'error');
    }
}

async function deleteTranscription(transcriptionId) {
    if (!confirm('Deletar esta transcrição? Isso não pode ser desfeito.')) return;

    try {
        await apiRequest(`/transcriptions/${transcriptionId}`, { method: 'DELETE' });
        showToast('Transcrição deletada', 'success');
        closeAllModals();
        loadTranscriptions();
        loadProjectStats();
    } catch (error) {
        showToast('Erro ao deletar', 'error');
    }
}

// ========== Upload ==========
function showUploadDialog() {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.opus,.mp4a,.mpga,.mp3,.wav,.m4a,.ogg,.webm';
    input.onchange = (e) => uploadFile(e.target.files[0]);
    input.click();
}

let uploadStartTime = 0;
let uploadLastTime = 0;
let uploadLastLoaded = 0;

async function uploadFile(file) {
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
        // Mostrar modal de progresso
        document.getElementById('uploadFileName').textContent = escapeHtml(file.name);
        document.getElementById('uploadProgressModal').classList.remove('d-none');
        document.getElementById('uploadStatus').textContent = 'Enviando arquivo...';
        document.getElementById('uploadPercent').textContent = '0';
        document.getElementById('uploadProgressBar').style.width = '0%';
        document.getElementById('uploadSpeed').textContent = '';
        document.getElementById('uploadETA').textContent = '';
        
        uploadStartTime = Date.now();
        uploadLastTime = uploadStartTime;
        uploadLastLoaded = 0;
        
        const xhr = new XMLHttpRequest();
        
        // Acompanhar progresso do upload
        xhr.upload.addEventListener('progress', (e) => {
            if (e.lengthComputable) {
                const percentComplete = Math.round((e.loaded / e.total) * 100);
                document.getElementById('uploadPercent').textContent = percentComplete;
                document.getElementById('uploadProgressBar').style.width = percentComplete + '%';
                
                // Calcular velocidade e ETA
                const currentTime = Date.now();
                const timeElapsed = (currentTime - uploadLastTime) / 1000; // segundos
                
                if (timeElapsed > 0.5) {
                    const bytesDiff = e.loaded - uploadLastLoaded;
                    const speedBps = bytesDiff / timeElapsed;
                    const speedMBps = speedBps / (1024 * 1024);
                    
                    const bytesRemaining = e.total - e.loaded;
                    const etaSeconds = bytesRemaining / speedBps;
                    
                    document.getElementById('uploadSpeed').textContent = `Velocidade: ${speedMBps.toFixed(2)} MB/s`;
                    document.getElementById('uploadETA').textContent = `ETA: ${formatDuration(Math.round(etaSeconds))}`;
                    
                    uploadLastTime = currentTime;
                    uploadLastLoaded = e.loaded;
                }
            }
        });
        
        xhr.addEventListener('loadstart', () => {
            document.getElementById('uploadStatus').textContent = 'Enviando arquivo...';
        });
        
        xhr.addEventListener('load', () => {
            if (xhr.status === 200) {
                document.getElementById('uploadStatus').textContent = 'Transcrevendo...';
                document.getElementById('uploadPercent').textContent = '100';
                document.getElementById('uploadProgressBar').style.width = '100%';
                
                const response = JSON.parse(xhr.responseText);
                
                setTimeout(() => {
                    showToast('Transcrição concluída!', 'success');
                    closeUploadModal();
                    loadTranscriptions();
                    loadProjectStats();
                }, 1500);
            }
        });
        
        xhr.addEventListener('error', () => {
            const response = JSON.parse(xhr.responseText);
            showToast(response.error || 'Erro no upload', 'error');
            closeUploadModal();
        });
        
        xhr.open('POST', `${API_BASE}/projects/${currentProject.id}/upload`);
        xhr.setRequestHeader('Authorization', `Bearer ${token}`);
        xhr.send(formData);
        
    } catch (error) {
        showToast('Erro ao enviar arquivo', 'error');
        closeUploadModal();
    }
}

function closeUploadModal() {
    document.getElementById('uploadProgressModal').classList.add('d-none');
}

// ========== Scan & Batch ==========
async function scanProjectFiles() {
    try {
        const result = await apiRequest(`/projects/${currentProject.id}/scan`, { method: 'POST' });
        
        if (result.pending_count === 0) {
            showToast('Nenhum arquivo novo encontrado', 'info');
            return;
        }

        const msg = `Encontrados ${result.pending_count} arquivos novos.\n\nIniciar transcrição em lote? (Usando modelo rápido)`;
        
        if (confirm(msg)) {
            startBatchTranscription();
        }
    } catch (error) {
        showToast('Erro ao escanear diretório', 'error');
    }
}

function startBatchTranscription() {
    const progressSection = document.getElementById('progressSection');
    progressSection.className = 'progress-section';
    progressSection.innerHTML = `
        <div class="progress-header">
            <h3>Processando arquivos...</h3>
            <span class="progress-percent" id="progressPercent">0%</span>
        </div>
        <div class="progress-meta">
            <span id="progressWorkers">Workers: -</span>
            <span id="progressActive">Ativos: 0</span>
            <span id="progressQueued">Enfileirados: 0</span>
            <span id="progressDone">Concluídos: 0</span>
        </div>
        <div class="progress-bar">
            <div class="progress-fill" id="progressFill"></div>
        </div>
        <div class="mt-4">
            <span id="progressCurrent">0</span> de <span id="progressTotal">0</span> arquivos
        </div>
        <div class="progress-log" id="progressLog"></div>
         <button class="btn btn-danger mt-4" onclick="stopBatchTranscription()">⏹️ Parar</button>
    `;

    eventSource = new EventSource(`${API_BASE}/projects/${currentProject.id}/batch-transcribe?access_token=${token}`);
    
    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        handleSSEMessage(data);
    };

    eventSource.onerror = () => {
        eventSource.close();
        showToast('Erro na conexão', 'error');
    };
}

function handleSSEMessage(data) {
    switch (data.type) {
        case 'start':
            document.getElementById('progressTotal').textContent = data.total;
            document.getElementById('progressQueued').textContent = 'Enfileirados: 0';
            document.getElementById('progressDone').textContent = 'Concluídos: 0';
            document.getElementById('progressActive').textContent = 'Ativos: 0';
            addLogEntry(`Iniciando processamento de ${data.total} arquivos...`);
            break;
        
        case 'processing': {
            const mlEl = document.getElementById('modelLoadingStatus');
            if (mlEl) mlEl.style.display = 'none';
            if (typeof data.submitted === 'number') {
                document.getElementById('progressCurrent').textContent = data.submitted;
                document.getElementById('progressQueued').textContent = `Enfileirados: ${data.submitted}`;
                if (typeof data.completed === 'number') {
                    const active = Math.max(0, data.submitted - data.completed);
                    document.getElementById('progressActive').textContent = `Ativos: ${active}`;
                }
            } else {
                document.getElementById('progressCurrent').textContent = data.current;
            }
            addLogEntry(`Em fila: ${data.filename}`);
            break;
        }
        
        case 'success':
            if (typeof data.completed === 'number') {
                updateProgress(data.completed, data.total);
                document.getElementById('progressCurrent').textContent = data.completed;
                document.getElementById('progressDone').textContent = `Concluídos: ${data.completed}`;
                if (typeof data.submitted === 'number') {
                    const active = Math.max(0, data.submitted - data.completed);
                    document.getElementById('progressActive').textContent = `Ativos: ${active}`;
                }
            } else {
                updateProgress(data.current, data.total);
                document.getElementById('progressCurrent').textContent = data.current;
            }
            addLogEntry(`✓ ${data.filename}`);
            const now = Date.now();
            if (now - lastTranscriptionRefresh > REFRESH_THROTTLE_MS) {
                lastTranscriptionRefresh = now;
                loadTranscriptions();
            }
            break;
        
        case 'error_file':
            if (typeof data.completed === 'number') {
                updateProgress(data.completed, data.total);
                document.getElementById('progressCurrent').textContent = data.completed;
                document.getElementById('progressDone').textContent = `Concluídos: ${data.completed}`;
                if (typeof data.submitted === 'number') {
                    const active = Math.max(0, data.submitted - data.completed);
                    document.getElementById('progressActive').textContent = `Ativos: ${active}`;
                }
            }
            addLogEntry(`✗ ${data.filename}: ${data.error}`);
            break;

        case 'model_loading': {
            const mlEl = document.getElementById('modelLoadingStatus');
            if (mlEl) { mlEl.textContent = `⏳ ${data.message}`; mlEl.style.display = 'block'; }
            document.getElementById('progressPercent').textContent = 'Aguardando...';
            addLogEntry(`⏳ ${data.message}`);
            break;
        }

        case 'info':
            if (data.message && data.message.includes('Workers:')) {
                document.getElementById('progressWorkers').textContent = data.message;
            }
            addLogEntry(`ℹ️ ${data.message}`);
            break;

        case 'stopped':
            if (eventSource) eventSource.close();
            addLogEntry('⏹️ Processamento interrompido');
            showToast('Processamento interrompido', 'info');
            break;
        
        case 'complete':
            eventSource.close();
            addLogEntry(`✓ Concluído! ${data.processed} processados, ${data.errors} erros`);
            showToast(`Processamento concluído: ${data.processed} arquivos`, 'success');
            setTimeout(() => {
                loadTranscriptions();
                loadProjectStats();
            }, 600);
            setTimeout(() => {
                document.getElementById('progressSection').classList.add('d-none');
            }, 3000);
            break;
    }
}

function updateProgress(current, total) {
    const percent = Math.round((current / total) * 100);
    document.getElementById('progressPercent').textContent = `${percent}%`;
    document.getElementById('progressFill').style.width = `${percent}%`;
}

function addLogEntry(message) {
    logBuffer.push(`[${new Date().toLocaleTimeString()}] ${message}`);
    if (logFlushTimer) return;
    logFlushTimer = setTimeout(flushLogBuffer, 200);
}

function flushLogBuffer() {
    const log = document.getElementById('progressLog');
    if (!log) {
        logBuffer = [];
        logFlushTimer = null;
        return;
    }

    const fragment = document.createDocumentFragment();
    logBuffer.forEach(text => {
        const entry = document.createElement('div');
        entry.className = 'log-entry';
        entry.textContent = text;
        fragment.appendChild(entry);
    });
    logBuffer = [];
    log.appendChild(fragment);

    while (log.children.length > LOG_MAX_ENTRIES) {
        log.removeChild(log.firstChild);
    }
    log.scrollTop = log.scrollHeight;
    logFlushTimer = null;
}

function stopBatchTranscription() {
    if (eventSource) {
        eventSource.close();
    }

    if (currentProject && token) {
        apiRequest(`/projects/${currentProject.id}/batch-transcribe/stop`, {
            method: 'POST'
        }).then(() => {
            showToast('Parada solicitada', 'info');
        }).catch(() => {
            showToast('Erro ao solicitar parada', 'error');
        });
    }
}

// ========== Criar Projeto ==========
let additionalDirCounter = 0;

function addDirectoryField(value = '') {
    const container = document.getElementById('additionalDirectoriesContainer');
    const id = ++additionalDirCounter;
    
    const fieldDiv = document.createElement('div');
    fieldDiv.className = 'additional-dir-field';
    fieldDiv.id = `additional-dir-${id}`;
    fieldDiv.style.cssText = 'display: flex; gap: 8px; margin-bottom: 8px;';
    
    fieldDiv.innerHTML = `
        <input type="text" id="additional-dir-input-${id}" class="form-input additional-directory" placeholder="C:\\Outra\\Pasta" value="${escapeHtml(value)}" style="flex: 1;">
        <button type="button" class="btn btn-secondary" onclick="browseFolder('additional-dir-input-${id}')">Procurar...</button>
        <button type="button" class="btn btn-danger" onclick="removeDirectoryField(${id})" title="Remover">❌</button>
    `;
    
    container.appendChild(fieldDiv);
}

async function browseFolder(inputId) {
    try {
        const data = await apiRequest('/utils/browse-folder');
        if (data.path) {
            document.getElementById(inputId).value = data.path;
        }
    } catch (error) {
        console.error('Erro ao selecionar pasta:', error);
        showToast('Erro ao abrir selecionador de pastas', 'error');
    }
}

function removeDirectoryField(id) {
    const element = document.getElementById(`additional-dir-${id}`);
    if (element) {
        element.remove();
    }
}

function getAdditionalDirectories() {
    const inputs = document.querySelectorAll('.additional-directory');
    const directories = [];
    
    inputs.forEach(input => {
        const value = input.value.trim();
        if (value) {
            directories.push(value);
        }
    });
    
    return directories;
}

function clearAdditionalDirectories() {
    document.getElementById('additionalDirectoriesContainer').innerHTML = '';
}

async function handleCreateProject(e) {
    e.preventDefault();

    const projectId = document.getElementById('projectId').value;
    const name = document.getElementById('projectName').value;
    const description = document.getElementById('projectDescription').value;
    const audio_directory = document.getElementById('projectDirectory').value;
    const additional_directories = getAdditionalDirectories();

    try {
        if (projectId) {
            // Atualizar projeto
            await apiRequest(`/projects/${projectId}`, {
                method: 'PUT',
                body: JSON.stringify({ name, description, audio_directory, additional_directories })
            });
            showToast('Projeto atualizado com sucesso!', 'success');
        } else {
            // Criar novo projeto
            await apiRequest('/projects/', {
                method: 'POST',
                body: JSON.stringify({ name, description, audio_directory, additional_directories })
            });
            showToast('Projeto criado com sucesso!', 'success');
        }
        
        closeAllModals();
        document.getElementById('newProjectForm').reset();
        document.getElementById('projectId').value = '';
        clearAdditionalDirectories();
        loadProjects();
    } catch (error) {
        showToast(error.message || 'Erro ao salvar projeto', 'error');
    }
}

function editProject() {
    if (!currentProject) return;
    
    document.getElementById('projectId').value = currentProject.id;
    document.getElementById('projectModalTitle').textContent = 'Editar Projeto';
    document.getElementById('submitProjectBtn').textContent = 'Atualizar Projeto';
    document.getElementById('projectName').value = currentProject.name;
    document.getElementById('projectDescription').value = currentProject.description || '';
    document.getElementById('projectDirectory').value = currentProject.audio_directory;
    
    // Limpar e adicionar diretórios adicionais
    clearAdditionalDirectories();
    if (currentProject.additional_directories && currentProject.additional_directories.length > 0) {
        currentProject.additional_directories.forEach(dir => {
            addDirectoryField(dir);
        });
    }
    
    document.getElementById('newProjectModal').classList.remove('d-none');
}

async function deleteProjectConfirm() {
    if (!currentProject) return;
    
    if (!confirm(`Tem certeza que deseja deletar o projeto "${currentProject.name}"? Todos os dados serão perdidos.`)) {
        return;
    }
    
    try {
        await apiRequest(`/projects/${currentProject.id}`, { method: 'DELETE' });
        showToast('Projeto deletado com sucesso!', 'success');
        currentProject = null;
        loadProjects();
        document.getElementById('contentArea').innerHTML = `
            <div class="empty-state" style="margin-top: 100px;">
                <div class="empty-state-icon">📁</div>
                <p class="empty-state-text">Nenhum projeto selecionado</p>
                <p class="empty-state-subtext">Crie um novo projeto ou selecione um existente</p>
            </div>
        `;
    } catch (error) {
        showToast('Erro ao deletar projeto', 'error');
    }
}

async function clearProjectTranscriptions() {
    if (!currentProject) return;
    
    if (!confirm(`Deseja limpar todas as ${currentProject.stats?.completed || 0} transcrições deste projeto?\n\nOs arquivos de áudio NÃO serão deletados.`)) {
        return;
    }
    
    try {
        showToast('Limpando transcrições...', 'info');
        const response = await apiRequest(`/projects/${currentProject.id}/transcriptions`);
        const transcriptions = Array.isArray(response) ? response : response.items || [];
        
        const batchSize = 10;
        let deleted = 0;
        for (let i = 0; i < transcriptions.length; i += batchSize) {
            const batch = transcriptions.slice(i, i + batchSize);
            const results = await Promise.allSettled(
                batch.map(t => apiRequest(`/transcriptions/${t.id}`, { method: 'DELETE' }))
            );
            deleted += results.filter(r => r.status === 'fulfilled').length;
        }
        
        showToast(`${deleted} transcrições deletadas!`, 'success');
        loadProjectStats();
        loadTranscriptions();
    } catch (error) {
        showToast('Erro ao limpar transcrições', 'error');
    }
}

// ========== System Info ==========
async function showSystemInfo() {
    try {
        const [info, cfg] = await Promise.all([
            apiRequest('/system/info'),
            apiRequest('/utils/config')
        ]);
        
        document.getElementById('systemInfo').innerHTML = `
            <div class="card">
                <p><strong>Dispositivo:</strong> ${info.device.toUpperCase()}</p>
                <p><strong>Modelo Rápido:</strong> ${info.model_fast}</p>
                <p><strong>Modelo Qualidade:</strong> ${info.model_quality}</p>
                ${info.gpu_name ? `<p><strong>GPU:</strong> ${info.gpu_name}</p>` : ''}
                ${info.gpu_memory_total ? `<p><strong>Memória GPU:</strong> ${info.gpu_memory_total}</p>` : ''}
            </div>
        `;

        renderModelOptions('sysModelFastOptions',    cfg.model_fast,    'sys_fast');
        renderModelOptions('sysModelQualityOptions', cfg.model_quality, 'sys_quality');
        
        document.getElementById('systemInfoModal').classList.remove('d-none');
    } catch (error) {
        showToast('Erro ao carregar informações', 'error');
    }
}

// ========== Utilities ==========
function closeAllModals() {
    document.querySelectorAll('.modal').forEach(modal => {
        modal.classList.add('d-none');
    });
    
    // Parar áudio
    const audioPlayer = document.getElementById('audioPlayer');
    if (audioPlayer) {
        audioPlayer.pause();
        audioPlayer.src = '';
    }
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatFileSize(bytes) {
    if (!bytes) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return (bytes / Math.pow(k, i)).toFixed(1) + ' ' + sizes[i];
}

function formatDuration(seconds) {
    if (!seconds) return '0s';
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    if (hours > 0) return `${hours}h ${minutes}m`;
    if (minutes > 0) return `${minutes}m ${secs}s`;
    return `${secs}s`;
}

function formatDate(dateString) {
    return new Date(dateString).toLocaleString('pt-BR', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function debounce(func, wait) {
    let timeout;
    return function(...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.remove();
    }, 4000);
}
