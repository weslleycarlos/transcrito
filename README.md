# 🎙️ Sistema Pericial de Transcrição de Áudios

Sistema profissional de transcrição de áudios com IA (Whisper OpenAI), gerenciamento de projetos, autenticação JWT e suporte a GPU.

## 🚀 Recursos Principais

- ✅ **Autenticação JWT** - Sistema seguro de login e gerenciamento de usuários
- ✅ **Projetos Organizados** - Organize transcrições em projetos independentes
- ✅ **Multi-Banco de Dados** - SQLite (dev) e PostgreSQL (prod) com SQLAlchemy
- ✅ **Otimização de Hardware** - Suporte automático a GPU (CUDA) para acelerar transcrições
- ✅ **Modelos Aprimorados** - Modelo rápido: `small`, Modelo qualidade: `medium`
- ✅ **Interface Profissional** - Design clean e responsivo com paleta neutra
- ✅ **Transcrição em Lote** - Processe centenas de arquivos com progresso em tempo real (SSE)
- ✅ **Busca Avançada** - Busque em todo o texto transcrito
- ✅ **Player de Áudio Integrado** - Ouça e revise transcrições
- ✅ **Segurança** - Path traversal protection, validação de uploads, rate limiting ready

## 📋 Pré-requisitos

1. **Python 3.8+**
2. **FFmpeg** - Necessário para processar áudios
   - Windows: `choco install ffmpeg` ou [baixar aqui](https://ffmpeg.org/download.html)
   - Linux: `sudo apt-get install ffmpeg`
   - macOS: `brew install ffmpeg`
3. **GPU NVIDIA (Opcional)** - Para acelerar transcrições
   - Instalar PyTorch com CUDA: `pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118`

## 🛠️ Instalação

### 1. Clone e configure

```bash
cd transcrito
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/macOS
source venv/bin/activate
```

### 2. Instale as dependências

```bash
pip install -r requirements.txt
```

### 3. Configure o ambiente

Copie o arquivo de exemplo e edite:
```bash
cp .env.example .env
```

Edite `.env` com suas configurações:
```env
ENV=development  # development ou production

# Database (deixe vazio para SQLite)
DATABASE_URL=

# Segurança (ALTERE ESTES VALORES!)
SECRET_KEY=sua-chave-secreta-super-segura
JWT_SECRET_KEY=sua-chave-jwt-secreta-super-segura

# Whisper
WHISPER_MODEL_FAST=small     # tiny, base, small, medium, large
WHISPER_MODEL_QUALITY=medium  # small, medium, large
WHISPER_DEVICE=auto          # auto, cpu, cuda

# FFmpeg (deixe vazio para auto-detect)
FFMPEG_PATH=

# Upload
MAX_FILE_SIZE_MB=500
```

### 4. Execute

```bash
python run.py
```

Acesse: **http://localhost:8000**

## 👤 Primeiro Acesso

**Usuário padrão:**
- Username: `admin`
- Senha: `admin123`

⚠️ **IMPORTANTE:** Altere a senha após o primeiro login!

## 📁 Estrutura do Projeto

```
transcrito/
├── app/
│   ├── __init__.py              # Factory da aplicação
│   ├── models.py                # Modelos SQLAlchemy (User, Project, Transcription)
│   ├── auth.py                  # Decoradores JWT
│   ├── transcriber.py           # Engine de transcrição Whisper
│   ├── routes.py                # Consolidação de rotas
│   ├── routes_auth.py           # Rotas de autenticação
│   ├── routes_projects.py       # Rotas de projetos
│   ├── routes_transcription.py  # Rotas de transcrição
│   └── routes_web.py            # Rotas web (templates)
├── templates/
│   ├── index.html               # Página de login
│   └── app.html                 # Aplicação principal
├── static/
│   ├── style.css                # Estilos profissionais
│   └── app.js                   # Lógica do frontend
├── config.py                    # Configurações
├── run.py                       # Ponto de entrada
├── requirements.txt             # Dependências
├── .env                         # Variáveis de ambiente
└── transcriptions.db            # Banco SQLite (gerado automaticamente)
```

## 🔧 Uso

### 1. Criar Projeto

1. Faça login
2. Clique em **"+ Novo Projeto"**
3. Preencha:
   - Nome do projeto
   - Descrição (opcional)
   - Diretório de áudios (onde estão os arquivos)

### 2. Transcrever Áudios

**Opção A: Upload Individual**
- Selecione o projeto
- Clique em **"📤 Upload de Arquivo"**
- Selecione o áudio
- Aguarde a transcrição (modelo rápido)

**Opção B: Transcrição em Lote**
- Coloque os áudios no diretório do projeto
- Clique em **"🔍 Escanear Novos Arquivos"**
- Confirme a transcrição em lote
- Acompanhe o progresso em tempo real

### 3. Re-transcrever com Alta Qualidade

- Clique em uma transcrição
- Clique em **"🔄 Re-transcrever (Alta Qualidade)"**
- Aguarde (usa modelo `medium` - mais preciso)

### 4. Buscar Transcrições

- Use o campo de busca na página do projeto
- Busca em tempo real no texto e nome do arquivo

## 🎨 Interface

### Paleta de Cores Profissional

- **Primary:** `#2563eb` (Azul Profissional)
- **Secondary:** `#64748b` (Cinza Neutro)
- **Success:** `#059669` (Verde Discreto)
- **Danger:** `#dc2626` (Vermelho)
- **Background:** `#f8fafc` (Cinza Clarinho)

### Design Clean
- Sem gradientes excessivos
- Bordas arredondadas sutis
- Sombras profissionais
- Responsivo (mobile-friendly)

## ⚙️ Otimização de Performance

### GPU (CUDA)

O sistema detecta automaticamente se você tem GPU NVIDIA e CUDA instalados:

```python
# Forçar uso de GPU
WHISPER_DEVICE=cuda

# Forçar uso de CPU
WHISPER_DEVICE=cpu

# Auto-detectar (padrão)
WHISPER_DEVICE=auto
```

**Ganho de Performance:**
- CPU: ~1x tempo real (60 min de áudio = 60 min de processamento)
- GPU: ~5-10x tempo real (60 min de áudio = 6-12 min de processamento)

### Modelos Whisper

| Modelo | Tamanho | Memória | Velocidade | Qualidade |
|--------|---------|---------|------------|-----------|
| tiny   | 39M     | ~1GB    | Muito rápido | Básica  |
| base   | 74M     | ~1GB    | Rápido      | Boa     |
| small  | 244M    | ~2GB    | Moderado    | Muito Boa |
| medium | 769M    | ~5GB    | Lento       | Excelente |
| large  | 1550M   | ~10GB   | Muito Lento | Máxima  |

**Configuração Atual:**
- **Rápido:** `small` (processamento em lote)
- **Qualidade:** `medium` (re-transcrição)

### Transcrições Paralelas

⚠️ **Não recomendado** - Whisper usa muita memória. Processar em paralelo pode:
- Esgotar RAM/VRAM
- Causar crashes
- Reduzir velocidade por contenção

**Melhor abordagem:** Processar sequencialmente com progresso em tempo real (já implementado).

## 🏭 Produção

### PostgreSQL

1. Configure o PostgreSQL
2. Crie o banco de dados:
```sql
CREATE DATABASE transcrito;
CREATE USER transcrito_user WITH PASSWORD 'senha';
GRANT ALL PRIVILEGES ON DATABASE transcrito TO transcrito_user;
```

3. Configure `.env`:
```env
ENV=production
DATABASE_URL=postgresql://transcrito_user:senha@localhost:5432/transcrito
DEBUG=False
SECRET_KEY=chave-super-secreta-aleatoria
JWT_SECRET_KEY=chave-jwt-super-secreta-aleatoria
```

4. Execute:
```bash
python run.py
```

### Deploy (Gunicorn)

```bash
pip install gunicorn

gunicorn -w 4 -b 0.0.0.0:8000 "app:create_app()" --timeout 300
```

### Nginx (Reverse Proxy)

```nginx
server {
    listen 80;
    server_name seudominio.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 600s;
    }
}
```

## 🔒 Segurança

### Implementado

- ✅ JWT Authentication
- ✅ Bcrypt password hashing
- ✅ Path traversal protection
- ✅ File extension validation
- ✅ File size validation
- ✅ Secure filename sanitization
- ✅ Debug mode disabled in production

### Recomendações Adicionais

- [ ] Implementar rate limiting (Flask-Limiter)
- [ ] Adicionar HTTPS (Let's Encrypt)
- [ ] Configurar firewall
- [ ] Backups automáticos do banco
- [ ] Logs estruturados (ELK stack)
- [ ] Monitoramento (Prometheus + Grafana)

## 📊 Formatos Suportados

- `.opus` - WhatsApp
- `.mp3` - Áudio comum
- `.wav` - Áudio não comprimido
- `.m4a` - Apple/iPhone
- `.mp4a` - MP4 Audio
- `.mpga` - MPEG Audio
- `.ogg` - Ogg Vorbis
- `.webm` - WebM Audio

## 🐛 Troubleshooting

### FFmpeg não encontrado

```
ERROR: FFmpeg não está instalado
```

**Solução:**
- Instale FFmpeg
- Configure `FFMPEG_PATH` no `.env`
- Ou adicione FFmpeg ao PATH do sistema

### Memória insuficiente

```
ERROR: CUDA out of memory
```

**Soluções:**
1. Use modelo menor: `WHISPER_MODEL_FAST=tiny`
2. Force CPU: `WHISPER_DEVICE=cpu`
3. Reduza FPS: adicione `fp16=False` no transcriber

### Transcrições lentas

**Soluções:**
1. Verifique se está usando GPU: Info do Sistema → Dispositivo
2. Use modelo menor para lote
3. Re-transcreva apenas arquivos importantes

## � Deploy no GitHub

### 1. Configurar o Git

```bash
# Inicializar repositório (se ainda não foi feito)
git init

# Adicionar arquivos
git add .

# Primeiro commit
git commit -m "Initial commit: Sistema de transcrição com Whisper"
```

### 2. Criar Repositório no GitHub

1. Acesse [GitHub](https://github.com) e faça login
2. Clique em **"New repository"**
3. Preencha:
   - **Repository name:** `transcrito` (ou nome de sua preferência)
   - **Description:** `Sistema profissional de transcrição de áudios com IA`
   - **Visibility:** Private (recomendado) ou Public
   - ⚠️ **NÃO** marque "Initialize with README" (já existe um)
4. Clique em **"Create repository"**

### 3. Conectar ao GitHub

```bash
# Adicionar remote
git remote add origin https://github.com/SEU-USUARIO/transcrito.git

# Enviar código
git branch -M main
git push -u origin main
```

### 4. Verificar Arquivos Ignorados

Antes do push, **confirme que arquivos sensíveis estão sendo ignorados**:

```bash
# Verificar o que será enviado
git status

# Arquivos que NÃO devem aparecer:
# ❌ .env (apenas .env.example)
# ❌ transcriptions.db (banco de dados)
# ❌ audios/* (arquivos de áudio)
# ❌ venv/ (ambiente virtual)
# ❌ __pycache__/
```

### 5. Configuração Pós-Deploy

**Para outros desenvolvedores clonarem:**

```bash
# Clonar
git clone https://github.com/SEU-USUARIO/transcrito.git
cd transcrito

# Instalar dependências
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Configurar ambiente
cp .env.example .env
# Editar .env com suas credenciais

# Criar diretórios necessários (se não existirem)
mkdir -p audios

# Executar
python run.py
```

### 6. Atualizações Futuras

```bash
# Fazer alterações no código
git add .
git commit -m "Descrição das mudanças"
git push origin main
```

### ⚠️ IMPORTANTE - Segurança no GitHub

**NUNCA comite:**
- ❌ `.env` (variáveis de ambiente com senhas)
- ❌ `*.db` (banco de dados com dados reais)
- ❌ Arquivos de áudio dos usuários
- ❌ Certificados/chaves privadas
- ❌ Tokens de API

**Se acidentalmente commitou dados sensíveis:**

```bash
# Remover arquivo do histórico (cuidado!)
git rm --cached .env
git commit -m "Remove .env do controle de versão"
git push origin main

# Se já foi para o GitHub, considere:
# 1. Trocar todas as senhas/tokens expostos
# 2. Usar git filter-branch ou BFG Repo-Cleaner para limpar histórico
```

### 🔐 GitHub Secrets (CI/CD)

Se usar GitHub Actions para deploy automático:

1. Vá em **Settings → Secrets and variables → Actions**
2. Adicione secrets:
   - `SECRET_KEY`
   - `JWT_SECRET_KEY`
   - `DATABASE_URL`
   - Outros valores sensíveis do `.env`

## �📞 Suporte

Para problemas:
1. Verifique os logs: `stderr` no terminal
2. Consulte as Issues no GitHub
3. Leia a documentação do Whisper: https://github.com/openai/whisper

## 📄 Licença

Este projeto é de código aberto. Use livremente.

## 🙏 Créditos

- **Whisper** - OpenAI
- **Flask** - Pallets
- **SQLAlchemy** - SQLAlchemy Team
