/**
 * Sistema de Transcrição - Frontend JavaScript
 * Gerencia autenticação, projetos e transcrições
 */

const API_BASE = '/api';
let currentUser = null;
let currentProject = null;
let token = null;
let eventSource = null;

// ========== Inicialização ==========
document.addEventListener('DOMContentLoaded', () => {
    initApp();
});

async function initApp() {
    // Verificar autenticação
    token = localStorage.getItem('token');
    if (!token) {
        window.location.href = '/';
        return;
    }

    // Carregar usuário
    try {
        currentUser = await apiRequest('/auth/me');
        console.log('Usuário carregado:', currentUser);
        updateUserInfo();
        loadProjects();
    } catch (error) {
        console.error('Erro ao carregar usuário:', error);
        console.error('Token:', token);
        showToast('Sessão expirada. Faça login novamente.', 'error');
        logout();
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
            <div class="project-stats">
                ${p.stats ? p.stats.completed : 0} transcrições
            </div>
        </div>
    `).join('');
}

async function selectProject(projectId) {
    try {
        const project = await apiRequest(`/projects/${projectId}`);
        currentProject = project;
        renderProjects(await apiRequest('/projects/?include_stats=true'));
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

        <!-- Actions -->
        <div class="card">
            <div class="card-header">
                <h2 class="card-title">${escapeHtml(currentProject.name)}</h2>
                <div class="d-flex gap-2">
                    <button class="btn btn-secondary" onclick="scanProjectFiles()">🔍 Escanear Novos Arquivos</button>
                    <button class="btn btn-primary" onclick="showUploadDialog()">📤 Upload de Arquivo</button>
                </div>
            </div>

            <div id="progressSection" class="d-none"></div>
            
            <div class="mb-3">
                <input type="text" id="searchInput" class="form-input" placeholder="Buscar transcrições...">
            </div>

            <div class="transcription-list" id="transcriptionList">
                <div class="empty-state">
                    <p>Carregando...</p>
                </div>
            </div>
        </div>
    `;

    // Carregar dados
    loadProjectStats();
    loadTranscriptions();

    // Search
    document.getElementById('searchInput').addEventListener('input', debounce(handleSearch, 300));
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

async function loadTranscriptions() {
    try {
        const transcriptions = await apiRequest(`/projects/${currentProject.id}/transcriptions`);
        renderTranscriptions(transcriptions);
    } catch (error) {
        showToast('Erro ao carregar transcrições', 'error');
    }
}

function renderTranscriptions(transcriptions) {
    const container = document.getElementById('transcriptionList');

    if (!transcriptions || transcriptions.length === 0) {
        container.innerHTML = '<div class="empty-state"><p>Nenhuma transcrição encontrada</p></div>';
        return;
    }

    container.innerHTML = transcriptions.map(t => `
        <div class="transcription-item" onclick="showTranscriptionDetails(${t.id})">
            <div class="transcription-header">
                <div class="transcription-filename">${escapeHtml(t.original_filename)}</div>
                <span class="badge badge-${t.status}">${t.status}</span>
            </div>
            <div class="transcription-meta">
                <span>💾 ${formatFileSize(t.file_size)}</span>
                <span>⏱️ ${formatDuration(t.duration)}</span>
                <span>📅 ${formatDate(t.created_at)}</span>
                ${t.model_used ? `<span>🤖 ${t.model_used}</span>` : ''}
            </div>
            ${t.text ? `<div class="transcription-preview">${escapeHtml(t.text)}</div>` : ''}
        </div>
    `).join('');
}

async function handleSearch() {
    const query = document.getElementById('searchInput').value;
    try {
        const results = await apiRequest('/search', {
            method: 'POST',
            body: JSON.stringify({ query, project_id: currentProject.id })
        });
        renderTranscriptions(results);
    } catch (error) {
        console.error('Erro na busca:', error);
        }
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
            <p><strong>Status:</strong> <span class="badge badge-${t.status}">${t.status}</span></p>
            <p><strong>Modelo:</strong> ${t.model_used || 'N/A'}</p>
            <p><strong>Data:</strong> ${formatDate(t.created_at)}</p>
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
            const blob = new Blob([t.text], { type: 'text/plain' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = t.original_filename.replace(/\.[^/.]+$/, '.txt');
            a.click();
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

async function uploadFile(file) {
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
        showToast('Enviando e transcrevendo...', 'info');
        
        const response = await fetch(`${API_BASE}/projects/${currentProject.id}/upload`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${token}` },
            body: formData
        });

        const data = await response.json();

        if (response.ok) {
            showToast('Transcrição concluída!', 'success');
            loadTranscriptions();
            loadProjectStats();
        } else {
            showToast(data.error || 'Erro no upload', 'error');
        }
    } catch (error) {
        showToast('Erro ao enviar arquivo', 'error');
    }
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
            addLogEntry(`Iniciando processamento de ${data.total} arquivos...`);
            break;
        
        case 'processing':
            document.getElementById('progressCurrent').textContent = data.current;
            updateProgress(data.current, data.total);
            addLogEntry(`Processando: ${data.filename}`);
            break;
        
        case 'success':
            updateProgress(data.current, data.total);
            addLogEntry(`✓ ${data.filename}`);
            if (data.current % 5 === 0) loadTranscriptions();
            break;
        
        case 'error_file':
            addLogEntry(`✗ ${data.filename}: ${data.error}`);
            break;
        
        case 'complete':
            eventSource.close();
            addLogEntry(`✓ Concluído! ${data.processed} processados, ${data.errors} erros`);
            showToast(`Processamento concluído: ${data.processed} arquivos`, 'success');
            loadTranscriptions();
            loadProjectStats();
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
    const log = document.getElementById('progressLog');
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    entry.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
    log.appendChild(entry);
    log.scrollTop = log.scrollHeight;
}

function stopBatchTranscription() {
    if (eventSource) {
        eventSource.close();
        showToast('Processamento interrompido', 'info');
    }
}

// ========== Criar Projeto ==========
async function handleCreateProject(e) {
    e.preventDefault();

    const name = document.getElementById('projectName').value;
    const description = document.getElementById('projectDescription').value;
    const audio_directory = document.getElementById('projectDirectory').value;

    try {
        await apiRequest('/projects/', {
            method: 'POST',
            body: JSON.stringify({ name, description, audio_directory })
        });

        showToast('Projeto criado com sucesso!', 'success');
        closeAllModals();
        document.getElementById('newProjectForm').reset();
        loadProjects();
    } catch (error) {
        showToast(error.message || 'Erro ao criar projeto', 'error');
    }
}

// ========== System Info ==========
async function showSystemInfo() {
    try {
        const info = await apiRequest('/system/info');
        
        document.getElementById('systemInfo').innerHTML = `
            <div class="card">
                <p><strong>Dispositivo:</strong> ${info.device.toUpperCase()}</p>
                <p><strong>Modelo Rápido:</strong> ${info.model_fast}</p>
                <p><strong>Modelo Qualidade:</strong> ${info.model_quality}</p>
                ${info.gpu_name ? `<p><strong>GPU:</strong> ${info.gpu_name}</p>` : ''}
                ${info.gpu_memory_total ? `<p><strong>Memória GPU:</strong> ${info.gpu_memory_total}</p>` : ''}
            </div>
        `;
        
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
