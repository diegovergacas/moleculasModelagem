# 001 — Guardar PDFs e catálogo no SQLite

**Situação.** Em uso.

**Contexto.** Uma evidência pode ter várias versões em PDF. A busca precisa apontar para a página da versão usada na extração.

**Decisão.** Guardar os bytes do PDF, os metadados e o texto por página no mesmo SQLite. Usar SHA-256 para identificar o arquivo e DOI normalizado para vincular versões à mesma fonte.

**Consequências.** A importação grava os dados em uma transação. O backup do catálogo inclui os PDFs e seus vínculos. O volume do banco cresce com o acervo e deve ser considerado ao medir tempo de backup e restauração.
