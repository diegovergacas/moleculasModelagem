# Arquitetura e escopo

O navegador apresenta o catálogo e desenha a estrutura a partir das coordenadas importadas. O servidor local valida e persiste os dados, consulta o acervo e exporta o dossiê.

| Caminho | Responsabilidade |
| --- | --- |
| `app/main.py` | API FastAPI, configuração local e entrega da interface. |
| `app/logging_setup.py` | Configuração dos registros persistentes e rotação por tamanho. |
| `app/catalog.py` | Validação, SQLite e vínculos entre registros. |
| `app/molecular.py` | Leitura de FASTA e resumos de sequência com Biopython. Inspeção de PDB com MDAnalysis. |
| `app/retrieval.py` | Busca textual, embeddings opcionais e recuperação dos trechos. |
| `app/documents.py` | Importação de PDF, normalização do DOI e extração de texto por página. |
| `app/export.py` | Composição do dossiê com as fontes referenciadas. |
| `app/demo.json` | Exemplo fictício acionado pela interface. |
| `frontend/` | Fontes TypeScript do visor 3D, leitor de PDB e cliente HTTP. |
| `public/` | Interface e módulos compilados servidos pelo FastAPI. |
| `public/vendor/` | 3Dmol.js para a representação em fitas, acompanhado de sua licença. |
| `tests/` | Verificações do fluxo e da integração de busca. |

## Dados

Consulte o [contrato da API do acervo](API_ACERVO.md) e o [registro de decisões de arquitetura](decisoes/README.md).

Uma biomolécula pode ter uma sequência e um arquivo de coordenadas. A fonte pode ser geral ou associada a uma biomolécula. Cada medição aponta para uma biomolécula e para uma fonte compatível. O dossiê reúne as fontes vinculadas ao registro e as fontes gerais usadas nas suas medições. Valores com unidades, métodos ou condições diferentes ficam registrados individualmente.

Os dados já cadastrados podem ser analisados sem recadastro. A inspeção usa a sequência armazenada e o conteúdo do PDB que alimenta o visor. O navegador mantém seu leitor de coordenadas para o desenho interativo.

A análise de proximidade usa o MDAnalysis para encontrar pares de átomos pesados entre duas cadeias, no primeiro modelo, e agrupa as distâncias mínimas por par de resíduos. A representação em fitas usa o PDB armazenado e a biblioteca 3Dmol.js no navegador.

As análises são calculadas quando solicitadas. A rota `GET /api/molecules/{id}/analysis` retorna o resumo da sequência e da estrutura. A rota `POST /api/molecules/{id}/contacts` recebe `chainA`, `chainB` e `cutoff` em ångströms e retorna os pares de resíduos, suas distâncias mínimas e as contagens. As cadeias são identificadas conforme o PDB importado.

O servidor Python usa o mesmo esquema SQLite da versão inicial. O catálogo existente pode ser aberto pelo mesmo caminho, preservando IDs e proveniência.

O motor textual divide o acervo em trechos sobrepostos e retorna até oito resultados. A consulta semântica usa os embeddings dos trechos e a similaridade do cosseno. Para PDFs, o trecho fica restrito à página, e o resultado identifica o arquivo e a posição da página no original.

O PDF original, os metadados e o texto extraído são gravados juntos no SQLite. A identificação da versão usa o SHA-256 do arquivo. O DOI normalizado vincula versões à fonte usada no catálogo e nas medições. A rota `POST /api/evidence/answer` habilita a chamada ao modelo de chat para selecionar referências bibliográficas. A API confere a seleção contra os resultados da busca antes de devolver os links.

No Docker, a pasta base contém `compose.yaml`, `Dockerfile` e `logs/`. A aplicação em `modelagem/` e seu banco em `modelagem/data/` são acessados conforme o [guia de operação](OPERACAO.md).

## Evolução prevista no resumo do projeto

- Ingestão e padronização de dados multiômicos com rastreabilidade de amostras, lotes e condições.
- Recuperação documental com validação da qualidade das fontes e avaliação das consultas.
- Modelos para margem terapêutica e segurança hepatocelular, com explicabilidade e validação em dados experimentais apropriados.
- Estudos de caso do eixo Fator XII/calicreína-cininas e de ABCB1/P-glicoproteína. O cadastro tem o campo **Linha de pesquisa** para identificar os registros associados.

A versão atual entrega visualização, catalogação e recuperação documental. A predição estrutural, o desenho de variantes, os modelos de margem terapêutica e a ingestão de matrizes ômicas são itens fora da versão executável.
