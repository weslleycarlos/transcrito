# Transcrito

Sistema desktop local de transcrição automática de áudio com IA, baseado no [OpenAI Whisper](https://github.com/openai/whisper). Todo o processamento acontece no seu computador — nenhum arquivo é enviado para a internet.

![Python](https://img.shields.io/badge/Python-3.11-blue) ![Flask](https://img.shields.io/badge/Flask-2.3-lightgrey) ![Whisper](https://img.shields.io/badge/Whisper-OpenAI-orange) ![PyTorch](https://img.shields.io/badge/PyTorch-CUDA_11.8-red)

---

## Funcionalidades

- **Projetos**: organize transcrições por projeto, cada um apontando para uma ou mais pastas de áudio
- **Escaneamento recursivo**: detecta automaticamente todos os arquivos de áudio novos nas subpastas
- **Transcrição em lote**: processa múltiplos arquivos em sequência com log em tempo real (SSE)
- **Re-transcrição de alta qualidade**: reprocessa arquivos individuais com modelo mais preciso
- **Upload avulso**: transcrição imediata de arquivos enviados manualmente
- **Busca e filtros**: filtre por status, data, tamanho e busque no conteúdo das transcrições
- **Exportação**: baixe qualquer transcrição como `.txt`
- **Seleção de modelos**: escolha os modelos Whisper na primeira execução ou a qualquer momento
- **Detecção de hardware**: configura automaticamente os modelos recomendados conforme GPU/RAM disponível
- **Persistência de configuração**: escolhas de modelo salvas entre reinicializações

### Formatos suportados

`.mp3` `.wav` `.m4a` `.ogg` `.opus` `.webm` `.aac` `.flac` `.wma` `.mp4` `.mkv` `.avi` `.mov` `.mp4a` `.mpga`

---

## Requisitos

| Componente | Versão |
|---|---|
| Python | 3.10 ou superior |
| CUDA (opcional) | 11.8 (para uso com GPU NVIDIA) |
| FFmpeg | Qualquer versão recente |
| RAM mínima | 4 GB (8 GB recomendado) |
| VRAM (GPU) | 1 GB mínimo para modelo `tiny` |

> Sem GPU, a aplicação usa CPU automaticamente (mais lento, mas funcional).

---

## Instalação (Desenvolvimento)

```bash
# 1. Clone o repositório
git clone https://github.com/weslleycarlos/transcrito.git
cd transcrito

# 2. Crie o ambiente virtual
python -m venv venv
.\venv\Scripts\activate     # Windows
# source venv/bin/activate  # Linux/macOS

# 3. Instale as dependências (inclui download automático do FFmpeg)
python pre_build_setup.py

# 4. Inicie a aplicação
python run.py
```

Na primeira execução, a interface pedirá que você escolha os modelos Whisper. Os modelos são baixados automaticamente na primeira vez que forem usados e ficam salvos em `.\models\whisper\`.

---

## Modelos Whisper

| Modelo | Velocidade | Qualidade | VRAM |
|--------|-----------|-----------|------|
| tiny | ~10× tempo real | Básica | ~1 GB |
| base | ~7× tempo real | Boa | ~1 GB |
| small | ~4× tempo real | Muito boa | ~2 GB |
| medium | ~2× tempo real | Excelente | ~5 GB |
| large | ~1× tempo real | Máxima | ~10 GB |

**Padrão com GPU:** `base` (rápido) + `small` (qualidade)  
**Padrão sem GPU:** `tiny` (rápido) + `base` (qualidade)

---

## Gerando o Executável Portátil (.exe)

```bash
# Ativar o ambiente virtual antes
.\venv\Scripts\activate

# Build completo (~3–4 GB)
pyinstaller --clean --workpath build --distpath dist portable_build.spec
```

O executável estará em `dist\portable_build\Transcrito.exe`.  
Copie a pasta `dist\portable_build\` para qualquer máquina Windows — não requer instalação de Python.

> **Nota:** o modelo Whisper **não** está incluído no executável. Ele será baixado na primeira transcrição e salvo em `.\models\whisper\` ao lado do `.exe`.

---

## Tecnologias

- **Backend:** Python · Flask · Flask-JWT-Extended · Flask-SQLAlchemy · SQLite
- **IA/ML:** OpenAI Whisper · PyTorch (CUDA 11.8)
- **Frontend:** HTML5 · CSS3 · Vanilla JavaScript · Server-Sent Events
- **Desktop:** PyWebView (EdgeChromium)
- **Build:** PyInstaller

---

## Licença

MIT — veja o arquivo `LICENSE` para detalhes.
