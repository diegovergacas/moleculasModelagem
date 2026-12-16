# Modelagem Molecular

Para construir e subir a aplicação a partir de `D:\pos-doc\modelagem`, veja os [comandos do Docker Compose](../README.md).

Aplicação local para registrar biomoléculas, visualizar estruturas PDB, organizar evidências e medições e exportar um dossiê de pesquisa. O catálogo aceita proteínas, RNA, oligonucleotídeos, peptídeos e pequenas moléculas.

## Iniciar no Windows

Com o ambiente virtual Python do projeto preparado, execute no PowerShell.

```powershell
Set-Location 'D:\pos-doc\modelagem\modelagem'
.\.venv\Scripts\python.exe -m app.main
```

Abra o [catálogo molecular](http://127.0.0.1:8787). Use **Abrir exemplo** para experimentar o visor, a busca por “intensidade relativa” e a exportação com dados fictícios.

1. Em **Nova biomolécula**, informe a classe e os dados do registro. Importe um PDB para visualizar as coordenadas e cole uma sequência ou um registro FASTA quando aplicável.
2. Em **Evidências**, cadastre uma fonte ou importe um PDF. Use **Buscar trechos** para localizar a página de origem ou **Responder com RAG** para selecionar referências com o Ollama. [Acervo científico](documentacao/OPERACAO.md#acervo-científico)
3. Em **Medições**, associe um valor, unidade e condição à biomolécula e à sua fonte.
4. Em **Visão geral**, selecione a biomolécula e use **Analisar registro** para inspecionar a sequência e o PDB importados. Para estruturas com duas cadeias, calcule a proximidade entre resíduos. O projeto usa Biopython e MDAnalysis no [ambiente Python local](documentacao/OPERACAO.md#biopython-e-mdanalysis).
5. Selecione **Fitas** em **Representação** para visualizar cadeias proteicas em cores diferentes.
6. Na ficha do registro, clique em **Exportar dossiê**.

## Guias

- [Operação](documentacao/OPERACAO.md) — configuração local, Ollama e backup.
- [Arquitetura](documentacao/ARQUITETURA.md) — organização do código, dados e escopo da versão.
- [API do acervo](documentacao/API_ACERVO.md) — contratos de importação de PDF, busca e resposta bibliográfica.
- [Etapas futuras](documentacao/ETAPAS_FUTURAS.md) — prioridades, critérios de aceite e propostas a detalhar.
- [Histórico](documentacao/HISTORICO.md) — registro das alterações para desenvolvedores.
- [Qualidade](documentacao/QUALIDADE.md) — execução dos testes e verificações manuais.

A API FastAPI, o catálogo SQLite e as bibliotecas científicas rodam em Python. Os módulos TypeScript do navegador são compilados para `public/`. O código compilado acompanha o projeto, então iniciar a aplicação exige apenas o ambiente Python. [Preparação e compilação](documentacao/OPERACAO.md)
