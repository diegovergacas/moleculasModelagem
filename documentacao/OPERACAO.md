# Operação local

## Dados e porta

Para executar diretamente pelo Python, rode `.\.venv\Scripts\python.exe -m app.main` na pasta `D:\pos-doc\modelagem\modelagem`. A aplicação escuta em `127.0.0.1:8787`. Pare com Ctrl+C. Os [comandos Docker](../../README.md) rodam na pasta acima.

| Variável | Padrão | Uso |
| --- | --- | --- |
| `PORT` | `8787` | Porta local do servidor. |
| `MODELAGEM_DB` | `data/modelagem.sqlite` | Caminho para o catálogo SQLite. |
| `MODELAGEM_LOG_DIR` | `D:\pos-doc\modelagem\modelagem\logs` na execução direta | Pasta dos registros. No Docker, `/app/logs` é montada em `D:\pos-doc\modelagem\logs`. |
| `OLLAMA_URL` | Vazia | Endereço local do Ollama, por exemplo `http://127.0.0.1:11434`. |
| `OLLAMA_EMBED_MODEL` | `qwen3-embedding:0.6b` | Modelo de embeddings de texto disponível no Ollama. |
| `OLLAMA_CHAT_MODEL` | Vazia | Modelo de chat local usado ao clicar em **Responder com RAG**. |

O SQLite cria arquivos auxiliares na pasta do banco durante o uso. Para um backup simples, encerre a aplicação normalmente e copie a pasta `data`. Se configurou `MODELAGEM_DB`, use a pasta do banco configurado. Para restaurar, inicie a aplicação com `MODELAGEM_DB` apontando para o banco do backup.

## Registros do sistema

O arquivo `sistema.log` registra inicialização, encerramento, método e rota das requisições, código HTTP, duração e falhas não tratadas. A busca informa quando usa a recuperação por palavras-chave após falha do Ollama. Os registros usam o horário local do processo, UTC no contêiner por padrão. A rotação ocorre em 5.000.000 bytes e mantém até cinco arquivos anteriores.

No Docker, acompanhe o arquivo pelo PowerShell na pasta base.

```powershell
Set-Location 'D:\pos-doc\modelagem'
Get-Content -LiteralPath .\logs\sistema.log -Wait -Tail 50
```

Para acompanhar a saída do contêiner, execute `docker compose logs -f app` em outro terminal na mesma pasta.

Após alterar o código ou a configuração, aplique com `docker compose up --build -d --wait`. O log do arquivo persiste na pasta base e o comando `docker compose logs` mostra a saída do contêiner.

## Backup e restauração

1. Encerre a instância que escreve no catálogo. Use `docker compose stop` no Docker ou Ctrl+C no processo Python. Copie a pasta do banco indicada em **Dados e porta** para o destino do backup.
2. Copie o backup para uma pasta de teste. Abra a cópia no modo Python com `MODELAGEM_DB` apontando para ela. Para o Docker, use `MODELAGEM_DOCKER_DATA` apontando para a pasta de teste e `MODELAGEM_DOCKER_PORT` para selecionar uma porta disponível.
3. Confira a abertura do catálogo, uma biomolécula, um PDF e seu link por página. Confirme o vínculo entre uma medição e sua fonte no dossiê. Use o arquivo copiado durante a validação.

O schema atual é inicializado pelo catálogo. Ao introduzir uma migração que transforme dados, registre sua versão e verifique a abertura de uma cópia de um banco anterior. Confirme a integridade do catálogo e a possibilidade de restaurar a versão anterior a partir do backup.

## Ambiente Python

Use Python 3.12, versão verificada para este projeto. Se o ambiente ainda não foi criado, execute na pasta interna.

```powershell
Set-Location 'D:\pos-doc\modelagem\modelagem'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Em um ambiente criado com `uv venv`, instale com `uv pip install --python .venv/Scripts/python.exe -r requirements.txt`. Inicie o servidor com o executável Python do ambiente em que instalou as dependências.

## Biopython e MDAnalysis

Em **Visão geral**, selecione uma biomolécula com uma sequência ou PDB e use **Analisar registro**. O Biopython lê o FASTA e informa comprimento e composição. Para RNA e oligonucleotídeos, o cálculo de GC usa as bases canônicas e a interface conta separadamente os símbolos ambíguos. O MDAnalysis informa átomos, resíduos, cadeias identificadas, modelos no arquivo e extensão das coordenadas no primeiro modelo, em ångströms. [Bio.SeqIO](https://biopython.org/docs/latest/api/Bio.SeqIO.FastaIO.html) · [PDB no MDAnalysis](https://docs.mdanalysis.org/stable/documentation_pages/coordinates/PDB.html).

Na ficha de uma estrutura com pelo menos duas cadeias identificadas, clique em **Analisar registro** e use **Proximidade entre cadeias**. Selecione duas cadeias e uma distância máxima de até 10 Å. O resultado agrupa os pares de átomos pesados por par de resíduos e mostra a menor distância de cada par, com código de inserção quando presente. O cálculo usa o primeiro modelo e as coordenadas carregadas, incluindo conformações alternativas presentes no arquivo. A proximidade geométrica é uma observação estrutural que requer interpretação científica.

No seletor **Representação**, escolha **Fitas** para visualizar cadeias proteicas com cores distintas. O visualizador usa a biblioteca local 3Dmol.js e requer WebGL no navegador. Use o mouse para girar e ampliar. Se WebGL estiver indisponível, a aplicação mantém o visor de átomos. [3Dmol.js](https://3dmol.csb.pitt.edu/doc/).

No arquivo 7KMB em formato PDB legado, as cadeias proteicas identificadas pelo MDAnalysis são F e G. Em um teste local com distância de 5 Å, o cálculo encontrou 62 pares de resíduos e 447 pares de átomos pesados. O resultado depende do arquivo, das cadeias e do limite selecionado.

Os resultados de **Analisar registro** e da proximidade são calculados na hora a partir dos dados salvos. O dossiê atual reúne as medições e fontes cadastradas. Para registrar uma conclusão experimental, cadastre sua fonte e medição.

## Compilação do frontend

Ao editar os módulos de `frontend/`, use Node.js e npm na pasta interna para recompilar o JavaScript servido pelo FastAPI.

```powershell
Set-Location 'D:\pos-doc\modelagem\modelagem'
npm ci
npm run typecheck
npm run build
```

Os arquivos gerados em `public/` acompanham suas fontes TypeScript. A interface principal permanece em JavaScript e importa esses módulos.

## Busca semântica com Ollama

Com o Ollama local instalado e em execução, abra o PowerShell na pasta interna.

```powershell
Set-Location 'D:\pos-doc\modelagem\modelagem'
ollama pull qwen3-embedding:0.6b
$env:OLLAMA_URL = 'http://127.0.0.1:11434'
.\.venv\Scripts\python.exe -m app.main
```

Em **Evidências**, marque **Busca semântica** e faça uma consulta. O serviço recebe a consulta e os trechos elegíveis. A aplicação ranqueia as fontes por similaridade e mostra o próprio trecho cadastrado. O visor e o cadastro funcionam independentemente do Ollama.

A consulta semântica processa até 160 trechos por busca. Use os filtros para reduzir o acervo consultado. Se o serviço estiver indisponível, a aplicação informa a falha e realiza a consulta por palavras-chave. O primeiro acesso pode carregar o modelo; a consulta dispõe de 20 segundos. [API de embeddings do Ollama](https://docs.ollama.com/api/embed) · [Qwen3 Embedding](https://ollama.com/library/qwen3-embedding).

## Acervo científico

Em **Evidências**, clique em **Importar PDF**. Informe o título e, se disponíveis, os autores, o ano, o DOI e a URL de origem. Use **Fonte existente** para anexar o arquivo a um artigo cadastrado. Um arquivo idêntico é reconhecido mesmo quando muda de nome. PDFs diferentes do mesmo DOI ficam sob a mesma referência com seus próprios links de página.

O limite por PDF é 64 MiB, 500 páginas e 2 milhões de caracteres extraídos. O original e as páginas são guardados no SQLite, junto com o catálogo. Após importar, confira a quantidade de páginas pesquisáveis. Abra **Páginas sem texto extraível** na ficha da fonte para ver a numeração das páginas que requerem revisão. O acervo guarda essas páginas no PDF original e a indexação desta versão depende da camada de texto. [Extração de texto do pypdf](https://pypdf.readthedocs.io/en/latest/user/extract-text.html)

**Buscar trechos** mostra resultados com links **Abrir página N**. A numeração corresponde à posição da página no arquivo, a partir de 1. O dossiê exportado inclui um link para cada PDF das fontes vinculadas à biomolécula.

**Responder com RAG** usa o modelo local para selecionar referências entre as páginas recuperadas. O modelo recebe a consulta e os metadados bibliográficos das páginas. A aplicação monta a resposta com as referências selecionadas e exibe os trechos da busca logo abaixo. Se o serviço estiver indisponível, os trechos permanecem acessíveis. [API de chat do Ollama](https://docs.ollama.com/api/chat)

Para ativar o botão com Docker, configure `OLLAMA_URL` e `OLLAMA_CHAT_MODEL` no mesmo terminal antes de executar `docker compose up -d --wait`. Use o nome de um modelo de chat já instalado no Ollama. O serviço em execução no Windows precisa estar acessível ao contêiner em `http://host.docker.internal:11434`. Na execução direta pelo Python, use `http://127.0.0.1:11434`.

## Formatos aceitos

- **PDB** de até 800 kB. O visor usa os registros `ATOM` e `HETATM` do primeiro modelo. Desenha ligações quando encontra registros `CONECT` lidos para os átomos exibidos.
- **Sequência** em texto ou FASTA com um único registro. O cadastro guarda os símbolos em maiúsculas e aceita códigos de ambiguidade da classe correspondente.
- **Evidência** em texto colado, com identificador bibliográfico ou interno e URL opcional.
- **Artigo em PDF** com metadados bibliográficos, versões e referências por página.
- **Medição** com valor numérico, unidade, condição experimental, modalidade e fonte. Para RNA-seq e proteômica, esta versão recebe observações resumidas, como uma métrica individual.
- **Dossiê** em Markdown com os vínculos de proveniência. Baixe o PDB separadamente na ficha do registro.
