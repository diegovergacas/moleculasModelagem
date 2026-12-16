# Contrato da API do acervo

As rotas ficam em `app/main.py`. A interface chama a API pelo cliente em `frontend/api.mts`. O servidor responde a partir do catálogo local.

| Operação | Entrada | Resposta |
| --- | --- | --- |
| `POST /api/evidence/pdf` | `multipart/form-data` com o arquivo `pdf`. Campos bibliográficos `title`, `authors`, `year`, `doi` e `url`. Os campos `moleculeId` e `evidenceId` permitem associar o PDF ao catálogo. | `201` na importação ou `200` para o arquivo idêntico. Retorna `id`, `evidenceId`, `filename`, `title`, `pageCount`, `readablePages` e `duplicate`. |
| `GET /api/evidence/pdf/{id}` | Identificador SHA-256 da versão. | `200` com o PDF original para abrir no navegador ou `404` se estiver ausente. |
| `POST /api/search` | JSON com `query` de até 600 caracteres. Filtros opcionais `moleculeId` e `kind`. `semantic: true` solicita embeddings. | `200` com `mode`, `notice` e `results`. |
| `POST /api/evidence/answer` | Mesmo JSON da busca. A interface envia a requisição ao clicar em **Responder com RAG**. | `200` com os mesmos campos da busca e o objeto `answer`. |

Para criar uma fonte, informe o título. Se houver uma fonte compatível com o DOI ou se `evidenceId` indicar uma fonte do tipo **Artigo**, a importação reutiliza o vínculo existente. O limite do PDF é 64 MiB, 500 páginas e 2 milhões de caracteres extraídos. Um arquivo com páginas sem texto ainda pode ser cadastrado.

Uma busca por palavra-chave pode enviar o seguinte JSON.

```json
{"query": "saturno", "kind": "Artigo", "semantic": false}
```

Cada resultado contém `id` da fonte, `title`, `kind`, `reference`, `url`, `demo` e `excerpt`. Um resultado de PDF acrescenta `documentId`, `filename`, `authors`, `year`, `page` e `pageUrl`. O fragmento `#page=2`, por exemplo, aponta para a segunda página do arquivo identificado por `documentId`.

`answer` contém `status` e `message`. O estado `ok` acrescenta `citations` com referências às páginas selecionadas. Os estados `insufficient` e `unavailable` indicam evidência insuficiente ou modelo indisponível. Os resultados da busca continuam no campo `results`.

As falhas de aplicação retornam uma mensagem em `error`. Entre os códigos estão `400` para dados ou PDF inválidos, `413` para excesso de tamanho e `503` para importação concorrente. Consulte os [casos de verificação](QUALIDADE.md#avaliação-da-recuperação-e-do-rag).
