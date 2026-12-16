# Guia de engenharia para agentes

Estas instruções se aplicam ao projeto e à sua documentação.

## Arquitetura

- Mantenha rotas, leitura de requisições e respostas HTTP em `app/main.py`.
- Use `app/catalog.py` para conexões, schema e operações de catálogo. Mantenha a ingestão de PDFs e a extração por página em `app/documents.py`. O fluxo atual começa na API.
- Mantenha análise molecular em `app/molecular.py`, exportação em `app/export.py` e chunking, busca, embeddings e integração com Ollama em `app/retrieval.py`.
- Edite os módulos TypeScript em `frontend/` e recompile para `public/`. Edite diretamente o HTML, o CSS e `public/interface.mjs`. A interface acessa o backend pelo cliente HTTP de `frontend/api.mts`.
- Use `tests/` para verificações da API com banco temporário e `documentacao/` para os guias. O SQLite local fica em `data/`. Na estação atual, o Dockerfile e o Compose ficam na pasta acima da raiz Git.

## Verificações obrigatórias

- Execute lint, verificação de tipos e testes antes de concluir cada tarefa. Rode todos os checks configurados e registre os resultados. Quando uma categoria não tiver ferramenta configurada, registre a lacuna no fechamento da tarefa.
- Mantenha o [CI](.github/workflows/ci.yml) alinhado aos comandos locais. Use banco temporário e simule o Ollama nos testes de CI. Recompile e atualize os módulos gerados em `public/` junto com suas fontes TypeScript.
- Na raiz Git, inicie o ambiente local com `.\.venv\Scripts\python.exe -m app.main`.
- Instale as dependências de teste com `uv pip install --python .venv/Scripts/python.exe -r requirements-test.txt`. Execute `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
- Instale as dependências do frontend com `npm ci`. Execute `npm run typecheck` e use `npm run build` ao alterar fontes compiladas. Com as dependências instaladas e `npm` indisponível, o equivalente da checagem é `node node_modules/typescript/bin/tsc -p tsconfig.json --noEmit`.
- Na pasta que contém `compose.yaml`, inicie pelo Docker com `docker compose up --build -d --wait`.

## LLM, RAG e SQLite

- Ao criar ou alterar um prompt, extraia-o para uma constante nomeada ou arquivo dedicado junto à recuperação. Versione o prompt com o código. Registre os modelos de chat e embeddings configurados e fixe temperatura baixa, preferencialmente zero para seleção bibliográfica. Registre os demais parâmetros que afetem a reprodução.
- Preserve os vínculos entre trecho, versão do PDF e página. O chunking atual usa até 150 palavras, com avanço de 120. Valide mudanças de chunking, filtro, ranking ou limites com casos que tenham páginas esperadas.
- Preserve o acionamento explícito do chat e a validação das referências contra as páginas recuperadas. Em timeout, HTTP 429 ou indisponibilidade, mantenha o fallback por palavras-chave ou a exibição dos trechos. Se introduzir retentativas, limite a quantidade e respeite `Retry-After` quando fornecido.
- Preserve WAL e chaves estrangeiras. Use `Catalog.connection(write=True)` para escritas, mantenha `BEGIN IMMEDIATE` curto e faça leitura de PDFs ou chamadas ao modelo fora da transação. Use parâmetros SQL para valores.
- Para mudanças de schema, preserve a abertura de bancos existentes. Valide mudanças com uma cópia de teste e adote migração versionada quando a alteração exigir transformar dados. Os embeddings atuais usam cache em memória e similaridade de cosseno.
- Ao alterar a persistência, confira em uma cópia de teste a abertura do catálogo e a preservação dos PDFs e vínculos de medição. Siga o [procedimento de backup e restauração](documentacao/OPERACAO.md#backup-e-restauração).
- Peça autorização explícita para alterar, apagar ou migrar arquivos `.db`, `.sqlite` ou seus auxiliares com dados reais, arquivos `.env` ou caches de embeddings persistidos. Use bancos temporários durante testes.

## Código, contratos e documentação

- Em Python, adicione type hints nas interfaces novas ou alteradas e use modelos Pydantic para validar novos contratos JSON da API. Preserve compatibilidade com os clientes existentes.
- Em TypeScript, mantenha `strict`, evite `any` e valide dados externos a partir de `unknown`. Uma conversão de tipo sozinha não valida a resposta.
- Ao mudar um contrato, atualize juntos a rota Python, os tipos e a validação do cliente, os consumidores da interface e os testes de API pertinentes. Confira nomes, tipos, campos opcionais e erros.
- Atualize o [contrato de PDFs e busca](documentacao/API_ACERVO.md) quando mudar o fluxo. Registre decisões que afetam vários módulos em [decisões de arquitetura](documentacao/decisoes/README.md).
- Atualize o README quando mudar a entrada do usuário ou os comandos. Atualize os guias de arquitetura, operação e qualidade quando mudarem as fronteiras, os fluxos de ingestão e recuperação ou a verificação. Use docstrings para explicar contratos e efeitos relevantes.
- Ao criar commits, use mensagens curtas em português que descrevam a mudança e mantenha cada commit focado. O histórico atual usa mensagens descritivas.

## Etapas futuras e histórico

- Ao implementar, concluir ou replanejar trabalho relacionado ao [roteiro de etapas futuras](documentacao/ETAPAS_FUTURAS.md), revise os itens afetados com base no código, nas verificações executadas e nas orientações do usuário.
- Mantenha as subetapas numeradas em ordem de execução sugerida, como 1.1, 1.2 e 2.1. Ao acrescentar ou reordenar itens, ajuste a numeração necessária e preserve o conteúdo e as referências relevantes.
- Marque **OK** ao lado de uma subetapa concluída. Informe limitações ou validações ainda pendentes, distinguindo o que foi implementado do que já foi verificado.
- Quando todas as subetapas de uma etapa estiverem concluídas, registre a etapa e seus resultados no [histórico](documentacao/HISTORICO.md), retire-a do roteiro de etapas futuras e ajuste a numeração das etapas restantes.
- Em cada alteração relevante do projeto, acrescente uma entrada ao histórico com data, horário e fuso, descrição, arquivos ou áreas afetadas e verificações realizadas. Preserve as entradas anteriores. Use o horário local de Brasília e indique quando um horário anterior não estiver disponível.
- Revise o roteiro e o histórico durante o trabalho ao qual se referem. Mantenha critérios de aceite, links e demais guias coerentes com o resultado entregue.
