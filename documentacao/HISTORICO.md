# Histórico de alterações

Registre novas alterações nesta página com data, horário e fuso, descrição, arquivos afetados e verificações executadas. Acrescente novas entradas sem apagar as anteriores. Os horários abaixo usam o fuso de Brasília quando informado.

## 16/12/2026

### 07:25 BRT — Verificações e documentação de engenharia

- Configurado o GitHub Actions para testar a API e verificar a tipagem, a sintaxe e o build do frontend.
- Documentados o contrato do acervo, a avaliação do RAG, a restauração do catálogo e a decisão de guardar PDFs no SQLite.
- Ampliado o teste do acervo para conferir consulta sem evidência e restauração de uma cópia temporária com PDF e vínculo de medição. A suíte Python e os checks locais do frontend passaram.

### 07:19 BRT — Guia de engenharia para agentes

- Ampliado o `AGENTS.md` com as fronteiras da aplicação, os comandos de verificação e as regras de engenharia, contratos e documentação.
- Verificados os links locais, o diff, a tipagem TypeScript e os cinco testes Python. O projeto ainda precisa de configuração de lint.

### 07:12 BRT — Orientações para manutenção do roteiro

- Criado `AGENTS.md` na raiz da aplicação com as regras de numeração, marcação de conclusão e registro no histórico.
- Verificado que não havia arquivo de instruções para agentes na raiz do projeto ou nas pastas superiores consultadas.

### 07:11 BRT — Organização das etapas futuras

- Numeradas as subetapas em ordem sugerida e marcadas como **OK** as funcionalidades já implementadas do acervo científico.
- A etapa 1 permanece no roteiro porque a avaliação de OCR continua pendente. A resposta com Ollama real depende de configuração e validação local.
- Conferidos o código, os testes existentes e os guias de arquitetura e operação para identificar os itens concluídos.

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
