# Histórico de alterações

Registre novas alterações nesta página com data, horário e fuso, descrição, arquivos afetados e verificações executadas. Acrescente novas entradas sem apagar as anteriores. Os horários abaixo usam o fuso de Brasília quando informado.

## 15/12/2026

### 13:27 BRT — Acervo científico com referências por página

- Adicionados importação de PDF, metadados bibliográficos, identificação de arquivos repetidos, versões por DOI e referências por página.
- Incluído **Responder com RAG** para selecionar referências bibliográficas sob demanda com o Ollama. A busca continua disponível quando o modelo de chat está indisponível.
- Atualizados os guias de arquitetura, operação, qualidade e etapas futuras. O PDF real do Ragas foi usado no teste da interface em um catálogo temporário, com modelo simulado.
- Às 13:30 BRT, confirmado o contêiner saudável, com os dois registros moleculares existentes e a busca por palavras-chave disponível. Os cinco testes automatizados e a verificação TypeScript passaram. A resposta com o Ollama real depende da configuração local.

### 13:13 BRT — Revisão da documentação

- Revisados os READMEs e os guias de arquitetura, operação, qualidade e etapas futuras conforme o código e a configuração Docker atuais.
- Atualizados os caminhos de execução, a descrição dos logs, o teste da estrutura 7KMB e as funcionalidades disponíveis de fitas e proximidade.
- Às 13:14 BRT, conferidos os links locais dos sete arquivos Markdown, a configuração do Compose e a resposta da API em execução.

### 13:05 BRT — Fitas e proximidade entre cadeias

- Integrado o 3Dmol.js local para representar estruturas em fitas, com alternativa de visualização por átomos.
- Acrescentado o cálculo de proximidade entre resíduos de duas cadeias pelo MDAnalysis, com seleção de distância.
- Verificado o PDB 7KMB local, de 667.683 bytes. As cadeias proteicas F e G são selecionadas inicialmente e produzem 62 pares de resíduos no limite de 5 Å.
- Testados o fluxo de importação, as fitas e a análise no navegador, além da suíte Python.
- Às 13:09 BRT, atualizado o contêiner e conferido o cálculo F–G no registro já cadastrado. Os quatro testes automatizados e a verificação de tipos passaram.

### 12:40 BRT — Histórico e registros do sistema

- Criado este histórico para acompanhamento dos desenvolvedores.
- Configurados registros persistentes de eventos, requisições e falhas, com rotação e montagem da pasta `logs` no Docker.
- Atualizados os guias de operação e o índice da documentação.
- Verificações concluídas às 12:41 BRT. Três testes passaram, o Docker foi reconstruído e a API respondeu com registro no arquivo de log.

### Horários anteriores não registrados — Construção inicial

- Criado o catálogo de biomoléculas, o visor PDB, o cadastro de evidências e medições e a exportação de dossiê.
- Integrados Biopython e MDAnalysis para inspeção de sequências e estruturas.
- Migrada a API para Python com FastAPI e iniciada a conversão do frontend para TypeScript.
- Configurado o Docker Compose na pasta base e criados os guias de operação e de etapas futuras.

Os horários individuais dessas alterações não estavam registrados. Esta entrada reúne o histórico disponível na conversa do projeto.
