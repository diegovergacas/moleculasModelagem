# Etapas futuras da Plataforma Translacional de Desenho Molecular

Este roteiro reúne propostas para evoluir o catálogo atual. A ordem é sugerida e pode mudar conforme a disponibilidade dos dados experimentais. A [arquitetura atual](ARQUITETURA.md) já oferece cadastro, inspeção de FASTA e PDB, visualização em fitas, cálculo de proximidade entre cadeias, busca de evidências, registro de medições e exportação de dossiês.

As subetapas seguem uma ordem sugerida de execução. **OK** identifica funcionalidades já implementadas. Etapas inteiramente concluídas serão registradas no [histórico](HISTORICO.md).

## 1. Acervo científico com referências por página

**1.1 — OK** — Importar PDFs com metadados, identificar publicações pelo DOI e arquivos idênticos pelo hash.

**1.2 — OK** — Extrair e pesquisar trechos por página, sinalizar páginas sem texto extraível e abrir o original na página indicada.

**1.3 — OK** — Disponibilizar o botão **Responder com RAG** para acionar o Ollama e selecionar referências bibliográficas entre as páginas encontradas. A verificação com o modelo real depende da configuração local. [Guia de operação](OPERACAO.md#acervo-científico)

**1.4** — Avaliar OCR para as páginas identificadas como sem texto extraível.

**Critério de aceite.** A importação repetida preserva um único registro bibliográfico. Cada trecho recuperado de um PDF abre na página de origem.

## 2. Amostras, ensaios e importação multiômica

**2.1** — Vincular cada medição a uma amostra, a um ensaio e à fonte de origem. Registrar lote, modalidade, método, unidade, condição e réplica quando disponíveis.

**2.2** — Começar com um CSV piloto de dados processados de RNA-seq ou proteômica. Validar o arquivo antes de gravar, indicar as linhas com erro e manter o original associado à importação.

**2.3** — Acrescentar a segunda modalidade após validar o vínculo entre amostras. Registrar a origem e a versão de cada transformação aplicada aos dados.

**Critério de aceite.** Reimportar o CSV mantém os mesmos registros. A validação distingue ausência de valor de um zero medido, e o usuário consegue rastrear uma medição até a linha de origem.

## 3. Avaliação da busca e síntese de evidências

**3.1** — Criar um conjunto revisado de perguntas com artigos e páginas esperadas. Incluir perguntas cujo acervo ainda não permite responder.

**3.2** — Comparar a busca por palavras-chave e a busca semântica pela presença da página esperada entre os primeiros resultados e pelo tempo de resposta.

**3.3** — Após validar a recuperação, avaliar uma síntese com referências por afirmação e indicação explícita de lacunas de evidência. Usar os critérios do Ragas como complemento à revisão humana.

**3.4** — Avaliar o BiomedBERT para sugerir marcações de genes, proteínas e doenças em textos. Medir a qualidade das sugestões antes de adotar o modelo.

**Critério de aceite.** A equipe consegue reproduzir a comparação entre os modos de busca. Quando houver síntese, o revisor consegue conferir cada afirmação na fonte citada.

## 4. Dossiê experimental e estudo de caso

**4.1** — Escolher um piloto entre o eixo Fator XII/calicreína-cininas e ABCB1/P-glicoproteína, conforme a completude dos dados e dos metadados.

**4.2** — Ampliar o dossiê para mostrar resultados observados de afinidade, estabilidade, entrega, atividade funcional e segurança, conforme as medições disponíveis.

**4.3** — Identificar o sistema experimental de cada resultado, como hepatócitos primários, organoides 3D ou outros modelos documentados. Exibir método, unidade, condição e fonte junto ao valor.

**Critério de aceite.** O dossiê piloto reúne as medições disponíveis e explicita as lacunas. Cada valor é rastreável até a amostra, o ensaio e a fonte.

## 5. Proveniência de estruturas importadas

**5.1** — Registrar a origem da estrutura, o identificador externo, o método e a versão ou data do arquivo quando disponíveis.

**5.2** — Vincular anotações computacionais já existentes à estrutura, à referência e ao método registrado.

**5.3** — Exibir a confiança por resíduo de estruturas proteicas preditas quando a origem do arquivo informar a métrica. Identificar o tipo da estrutura na ficha e na exportação.

**Critério de aceite.** O visor e o dossiê identificam a origem da estrutura. A interface exibe métricas de confiança somente para arquivos com interpretação documentada.

## 6. Avaliação de modelos e explicabilidade

**6.1** — Definir os desfechos e as métricas de avaliação para os quais existam dados experimentais suficientes e comparáveis.

**6.2** — Comparar um modelo inicial com uma referência simples. Separar os conjuntos de avaliação por grupos relevantes, como estudo ou lote, para reduzir vazamento de informação.

**6.3** — Usar SHAP para inspecionar contribuições das variáveis após a avaliação do modelo. Registrar a versão, os dados de avaliação e as limitações junto à explicação.

**Critério de aceite.** As métricas e explicações podem ser reproduzidas a partir de uma versão identificada dos dados e do modelo.

## Propostas a detalhar

Estas propostas podem ser incorporadas ao roteiro quando seu escopo e seus dados estiverem definidos.

| Proposta | Decisão pendente |
| --- | --- |
| Painel de completude dos dossiês | Definir os campos obrigatórios em cada linha de pesquisa. |
| Comparação de medições entre lotes | Definir quais métodos, unidades e condições são comparáveis. |
| Importação de estruturas mmCIF | Levantar os arquivos de uso real e os metadados que o visor precisará exibir. |
| Revisão de evidências por mais de uma pessoa | Definir os papéis, o registro de decisões e o histórico necessário. |

Para incluir uma proposta, registre **problema**, **funcionalidade esperada**, **dados necessários**, **dependências** e **critério de aceite**. Use os estados **Proposta**, **Planejada**, **Em implementação** e **Validada** para acompanhar o andamento.

## Referências de partida

- Integração multiômica e controle de qualidade. [Subramanian et al.](https://journals.sagepub.com/doi/full/10.1177/1177932219899051)
- Recuperação aumentada por geração e avaliação de evidências. [Lewis et al.](https://doi.org/10.1145/3495724.3496517) · [Es et al.](https://aclanthology.org/2024.eacl-demo.16/)
- Terminologia biomédica e explicabilidade. [Gu et al.](https://doi.org/10.1145/3458754) · [Lundberg e Lee](https://arxiv.org/abs/1705.07874)
- Contexto pré-clínico e sistemas experimentais. [Roberts et al.](https://pubmed.ncbi.nlm.nih.gov/32782413/) · [Crooke et al.](https://pubmed.ncbi.nlm.nih.gov/33762737/) · [Ingber](https://doi.org/10.1038/s41576-022-00466-9)
- Proveniência de estruturas preditas e resultados computacionais. [Lin et al.](https://doi.org/10.1101/2022.07.20.500902) · [Seif et al.](https://doi.org/10.1007/s40203-023-00149-1)
