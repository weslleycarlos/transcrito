# Transcrito 🎙️

**Transcrito** é uma aplicação desktop inteligente para transcrição automática de áudios utilizando a tecnologia **OpenAI Whisper**. Projetado para ser portátil, eficiente e local, ele oferece uma interface premium para gerenciar projetos de transcrição com facilidade.

## ✨ Principais Funcionalidades

- **Transcrição Local**: Seus dados não saem do seu computador.
- **Detecção de Hardware**: Otimiza automaticamente as configurações baseadas na sua GPU/RAM.
- **Interface Premium**: Design moderno com suporte a filtros avançados e visualização em tempo real.
- **Desktop Nativo**: Funciona como um programa independente (janela própria).
- **Portátil**: Pode ser empacotado em um único arquivo executável (`.exe`).

## 🚀 Instalação e Uso (Desenvolvimento)

1. **Clone o repositório**:
   ```bash
   git clone https://github.com/weslleycarlos/transcrito.git
   cd transcrito
   ```

2. **Prepare o ambiente**:
   Recomendamos o uso de um ambiente virtual Python 3.10+.
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   ```

3. **Instale as dependências**:
   ```bash
   python pre_build_setup.py
   ```
   *Este comando também baixará automaticamente o FFmpeg se ele não estiver presente.*

4. **Inicie a aplicação**:
   ```bash
   python run.py
   ```

## 📦 Gerando o Executável (.exe)

Para criar uma versão portátil de arquivo único:

1. Certifique-se de que todas as dependências estão instaladas.
2. Execute o PyInstaller usando o arquivo de especificação personalizado:
   ```bash
   pyinstaller portable_build.spec
   ```
3. O executável final estará disponível na pasta `dist/Transcrito.exe`.

## 🛠️ Tecnologias Utilizadas

- **Backend**: Python, Flask, SQLite.
- **IA/ML**: OpenAI Whisper, PyTorch.
- **Frontend**: HTML5, Vanilla CSS (Glassmorphism), JavaScript.
- **Desktop Layer**: PyWebView.
- **Build**: PyInstaller.

## 📄 Licença

Este projeto está sob a licença MIT. Veja o arquivo `LICENSE` para mais detalhes.
