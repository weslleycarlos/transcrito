# Atualizações do Sistema de Transcrição

## Melhorias Implementadas

### 1. Gerenciamento Completo de Projetos
- ✅ **Editar Projeto**: Botão para editar nome, descrição e pastas do projeto
- ✅ **Deletar Projeto**: Botão para remover projeto (soft delete)
- ✅ **Limpar Transcrições**: Botão para limpar todas as transcrições do projeto sem deletar os arquivos

### 2. Visualização de Pastas
- ✅ **Caminho da Pasta**: O caminho da pasta principal agora é exibido no detalhe do projeto
- ✅ **Pastas Adicionais**: Suporte para adicionar múltiplas pastas ao projeto
- ✅ **Lista de Pastas**: Visualização de todas as pastas configuradas no projeto

### 3. Scanning Recursivo
- ✅ **Subpastas**: O sistema agora escaneia recursivamente todas as subpastas
- ✅ **Múltiplos Diretórios**: Suporte para escanear múltiplos diretórios em um único projeto
- ✅ **Transcrição em Lote**: A transcrição em lote agora processa arquivos de todas as pastas recursivamente

### 4. Progresso em Tempo Real
- ✅ **Upload com Progresso**: Modal mostrando progresso do upload em tempo real
- ✅ **Velocidade de Upload**: Exibição da velocidade de upload em MB/s
- ✅ **ETA**: Tempo estimado para conclusão do upload
- ✅ **Status de Transcrição**: Feedback visual do processo de transcrição

## Instalação das Atualizações

### Passo 1: Backup do Banco de Dados
Antes de aplicar as mudanças, faça backup do seu banco de dados:

**Para SQLite (desenvolvimento):**
```bash
copy instance\transcricoes.db instance\transcricoes.db.backup
```

**Para PostgreSQL (produção):**
```bash
pg_dump -U seu_usuario -d transcricoes > backup_transcricoes.sql
```

### Passo 2: Atualizar o Código
Os seguintes arquivos foram modificados:
- `app/models.py` - Adicionado campo `additional_directories`
- `app/routes_projects.py` - Suporte para múltiplas pastas e scanning recursivo
- `app/routes_transcription.py` - Scanning recursivo na transcrição em lote
- `templates/app.html` - Novos modais e elementos UI
- `static/app.js` - Novas funções JavaScript
- `static/style.css` - Novos estilos

### Passo 3: Executar Migração do Banco de Dados
Execute o script de migração para adicionar o novo campo ao banco:

```bash
python migrate_db.py
```

Este script irá:
- Adicionar a coluna `additional_directories` à tabela `projects`
- Inicializar valores existentes com array vazio `[]`
- Verificar se a coluna já existe (seguro executar múltiplas vezes)

### Passo 4: Reiniciar o Sistema
Reinicie o servidor:

**Windows:**
```bash
iniciar.bat
```

**Linux/Mac:**
```bash
./iniciar.sh
```

Ou manualmente:
```bash
python run.py
```

## Como Usar as Novas Funcionalidades

### Editar Projeto
1. Selecione um projeto na sidebar
2. Clique no botão ✏️ no topo da página
3. Modifique as informações desejadas
4. Adicione ou remova pastas adicionais usando o botão "+ Adicionar Pasta"
5. Clique em "Atualizar Projeto"

### Limpar Transcrições
1. Selecione um projeto
2. Clique no botão 🗑️
3. Confirme a ação
4. As transcrições serão removidas do banco, mas os arquivos permanecerão

### Deletar Projeto
1. Selecione um projeto
2. Clique no botão ❌ vermelho
3. Confirme a ação
4. O projeto será marcado como inativo (soft delete)

### Adicionar Múltiplas Pastas
1. Ao criar/editar um projeto:
   - Digite a pasta principal (obrigatória)
   - Clique em "+ Adicionar Pasta" para adicionar pastas extras
   - Todas as pastas serão escaneadas recursivamente
   - Subpastas são incluídas automaticamente

### Acompanhar Upload
1. Clique em "📤 Upload de Arquivo"
2. Selecione o arquivo
3. Um modal aparecerá mostrando:
   - Progresso do upload (%)
   - Velocidade de transferência
   - Tempo estimado restante
   - Status da transcrição

### Transcrição em Lote
1. Clique em "🔍 Escanear Novos Arquivos"
2. O sistema buscará em todas as pastas recursivamente
3. Confirme a transcrição em lote
4. Acompanhe o progresso em tempo real:
   - Arquivo atual sendo processado
   - Total de arquivos
   - Progressos e erros

## Notas Técnicas

### Banco de Dados
- **Campo Adicionado**: `additional_directories` (JSON/JSONB)
- **Tipo**: Lista de strings (caminhos absolutos)
- **Padrão**: Array vazio `[]`

### Compatibilidade
- ✅ SQLite (desenvolvimento)
- ✅ PostgreSQL (produção)
- ✅ Backward compatible (projetos antigos continuam funcionando)

### Performance
- Scanning recursivo usa `pathlib.rglob()` para eficiência
- Transcrição em lote usa streaming (SSE) para feedback em tempo real
- Upload usa XMLHttpRequest para monitoramento de progresso

### Atualização: Data de Modificação dos Arquivos (Versão 2.1)

#### O que mudou
- Antes: Sistema exibia a data de processamento (quando o arquivo foi adicionado ao sistema)
- Agora: Sistema exibe a data de modificação do arquivo original
- Campo: `file_date` adicionado ao modelo `Transcription`
- Interface: Label atualizada de "Data" para "Data do Arquivo"

#### Implementação Técnica
- Novo campo: `file_date` (TIMESTAMP com índice)
- Captura: `os.path.getmtime()` e `file_path.stat().st_mtime`
- Ordenação: Prioriza `file_date` com fallback para `created_at`
- Compatibilidade: Registros antigos usam `created_at` automaticamente

#### Migração
O script `migrate_db.py` foi atualizado para adicionar ambos os campos:
1. `additional_directories` na tabela `projects`
2. `file_date` na tabela `transcriptions` (com índice)

Execute novamente se já rodou a versão anterior:
```bash
python migrate_db.py
```

#### Frontend
- Lista de transcrições: Mostra data de modificação do arquivo
- Detalhes da transcrição: Label atualizada para "Data do Arquivo"
- Fallback automático: Se `file_date` não existe, usa `created_at`

## Troubleshooting

### Erro ao executar migração
Se o script de migração falhar:
1. Verifique se o banco de dados está acessível
2. Confirme as credenciais em `config.py`
3. Tente restaurar o backup e execute novamente

### Pastas adicionais não aparecem
1. Verifique se executou a migração do banco
2. Recarregue a página (Ctrl+F5)
3. Verifique o console do navegador para erros

### Scanning não encontra arquivos em subpastas
1. Confirme que os formatos de arquivo são suportados (.mp3, .wav, .m4a, etc.)
2. Verifique permissões de leitura nas pastas
3. Confira os logs do servidor para erros

## Suporte
Para problemas ou dúvidas, verifique os logs:
- Console do navegador (F12)
- Logs do servidor Python
- Arquivo de log da aplicação

---

**Versão**: 2.1
**Data**: Fevereiro 2025
**Compatibilidade**: Python 3.8+, Flask 2.x, SQLAlchemy 2.x
**Última Atualização**: Data de modificação dos arquivos
