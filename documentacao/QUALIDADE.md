# Verificação

Na pasta interna do projeto, instale as dependências de teste e execute a suíte Python.

```powershell
Set-Location 'D:\pos-doc\modelagem\modelagem'
uv pip install --python .venv/Scripts/python.exe -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Os testes exercitam a API em um catálogo temporário, verificam a proveniência dos registros e simulam a resposta de embeddings e a indisponibilidade do Ollama. A verificação com um modelo instalado pode ser repetida pelo guia de operação.

A suíte usa Biopython e MDAnalysis reais para verificar a importação FASTA, a análise do PDB e o cálculo de proximidade com uma estrutura sintética. Para verificar os tipos do frontend, rode `npm run typecheck` após instalar o compilador com `npm ci`.

O teste do acervo importa PDFs, confere a deduplicação e a paginação por versão e verifica uma página sem texto. O Ollama é simulado para confirmar que a busca por trechos dispensa o modelo de chat e que o botão de RAG referencia uma página realmente recuperada.

## Conferência no navegador

1. Em **Visão geral**, clique em **Abrir exemplo** e gire a estrutura. Selecione um átomo, use **Redefinir vista** e verifique em **Analisar registro** se o MDAnalysis informa 18 átomos.
2. Em **Evidências**, busque por `intensidade relativa`. Confira o trecho da fonte `DEMO-001`.
3. Em **Medições**, confira o valor `0,72 u.a.` e o vínculo com **Caderno de demonstração**.
4. Volte à ficha da biomolécula e use **Exportar dossiê**. Confira o Markdown e sua referência à fonte.
5. Reabra a aplicação com o mesmo banco e confira se os registros continuam no catálogo.
6. Com um PDB de proteína com duas cadeias, selecione **Fitas** em **Representação**. Confirme a rotação e o zoom.
7. Clique em **Analisar registro**, selecione duas cadeias e calcule a proximidade. Com o PDB legado 7KMB e as cadeias F e G, o teste feito em 15/12/2026 retornou 62 pares de resíduos e 447 pares de átomos pesados a até 5 Å.
8. Em **Evidências**, importe um PDF com texto e busque uma palavra presente em uma página conhecida. Confira o link **Abrir página N**. Com o Ollama configurado, use **Responder com RAG** e confira as referências da resposta.
