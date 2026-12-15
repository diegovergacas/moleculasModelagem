import { createViewer } from './viewer.mjs'
import { PDB_MAX_BYTES } from './formats.mjs'
import { api } from './api.mjs'

const $ = selector => document.querySelector(selector)
const editor = $('#editor')
const viewer = createViewer($('#structure-canvas'), $('#atom-detail'))
let ribbonViewer = null
const state = { catalog: null, molecule: null, view: 'overview', request: 0, searchRequest: 0, edit: null }
const views = {
  overview: ['Catálogo molecular', 'Estruturas, fontes e medições em um só catálogo.'],
  evidence: ['Evidências', 'Organize a base documental da pesquisa e consulte trechos rastreáveis.'],
  measurements: ['Medições', 'Registre observações e acompanhe sua origem experimental.'],
}

function node(tag, text, className) {
  const element = document.createElement(tag)
  if (text != null) element.textContent = text
  if (className) element.className = className
  return element
}

function button(text, action, className = 'secondary') {
  const element = node('button', text, className)
  element.type = 'button'
  element.addEventListener('click', action)
  return element
}

function status(message = '', isError = false) {
  const element = $('#status')
  element.textContent = message
  element.hidden = !message
  element.toggleAttribute('data-error', isError)
}

function setOptions(select, choices, value = '') {
  select.replaceChildren(...choices.map(choice => {
    const [id, label] = Array.isArray(choice) ? choice : [choice, choice]
    return new Option(label, id)
  }))
  select.value = choices.some(choice => (Array.isArray(choice) ? choice[0] : choice) === value) ? value : ''
}

function showView(name) {
  state.view = name
  for (const key of Object.keys(views)) {
    document.getElementById(key).hidden = key !== name
    const tab = document.querySelector(`[data-view="${key}"]`)
    if (key === name) tab.setAttribute('aria-current', 'page')
    else tab.removeAttribute('aria-current')
  }
  $('#page-title').textContent = views[name][0]
  $('#page-description').textContent = views[name][1]
  $('#new-molecule').hidden = name !== 'overview'
  if (name === 'overview' && state.molecule?.pdb && $('#representation').value === 'cartoon') {
    showRepresentation()
  }
}

function renderCatalog() {
  const { molecules, evidence, measurements, options, semanticAvailable, ragAvailable } = state.catalog
  $('#catalog-count').textContent = molecules.length
  const shortcuts = molecules.map(molecule => {
    const selected = molecule.id === state.molecule?.id
    const shortcut = button('', () => run(() => chooseMolecule(molecule.id, true)), 'catalog-item')
    shortcut.append(node('span', molecule.name), node('small', molecule.demo ? 'Demonstração' : molecule.kind))
    if (selected) shortcut.setAttribute('aria-current', 'true')
    return shortcut
  })
  $('#catalog').replaceChildren(...shortcuts)
  const stats = [
    ['◎', molecules.length, 'Biomoléculas'],
    ['◇', evidence.length, 'Fontes cadastradas'],
    ['≋', measurements.length, 'Medições registradas'],
  ]
  $('#stats').replaceChildren(...stats.map(([symbol, count, label]) => {
    const stat = node('div', null, 'stat')
    const icon = node('span', symbol, 'stat-icon')
    icon.setAttribute('aria-hidden', 'true')
    const copy = node('div')
    copy.append(node('strong', count.toLocaleString('pt-BR')), node('p', label))
    stat.append(icon, copy)
    return stat
  }))
  const sourceFilter = $('#search-molecule')
  setOptions(sourceFilter, [['', 'Todas'], ...moleculeOptions()], sourceFilter.value)
  const kindFilter = $('#search-kind')
  setOptions(kindFilter, [['', 'Todos'], ...options.sourceKinds], kindFilter.value)
  $('#semantic-option').hidden = !semanticAvailable
  $('#rag-setup').hidden = Boolean(ragAvailable)
  renderLists()
}

function entry(title, metadata, body, action, link, linkLabel = 'Abrir fonte') {
  const article = node('article', null, 'entry')
  const top = node('div', null, 'entry-top')
  const header = node('div')
  header.append(node('h3', title), node('p', metadata))
  top.append(header)
  if (action) top.append(button('Editar', action))
  article.append(top)
  if (body) article.append(node('blockquote', body))
  if (link) {
    const address = node('a', linkLabel)
    address.href = link
    address.target = '_blank'
    address.rel = 'noopener noreferrer'
    article.append(address)
  }
  return article
}

function renderLists() {
  const { evidence, measurements, molecules, documents = [] } = state.catalog
  const names = new Map(molecules.map(molecule => [molecule.id, molecule.name]))
  const sources = evidence.map(source => {
    const versions = documents.filter(document => document.evidenceId === source.id)
    const article = versions[0]
    const card = entry(source.title,
      [source.kind, article?.doi || source.reference, article?.authors, article?.year,
        names.get(source.moleculeId) || 'Acervo geral', source.demo && 'Demonstração'].filter(Boolean).join(' · '),
      source.content, () => openEditor('evidence', source), source.url)
    if (article) {
      const list = node('ul', null, 'pdf-versions')
      for (const document of versions) {
        const item = node('li')
        const link = node('a', document.filename)
        link.href = `/api/evidence/pdf/${document.id}#page=1`
        link.target = '_blank'
        link.rel = 'noopener noreferrer'
        item.append(link, document.readablePages
          ? ` · ${document.readablePages} de ${document.pageCount} páginas pesquisáveis`
          : ` · ${document.pageCount} páginas · Sem texto extraível`)
        if (document.unreadablePages) {
          const details = node('details')
          details.append(node('summary', 'Páginas sem texto extraível'),
            node('span', document.unreadablePages.replaceAll(',', ', ')))
          item.append(details)
        }
        list.append(item)
      }
      card.append(list)
    }
    return card
  })
  $('#source-list').replaceChildren(...(sources.length ? sources : [node('p', 'Cadastre a primeira fonte para iniciar as consultas.')]))
  const values = measurements.map(item => entry(
    `${item.metric} · ${item.value.toLocaleString('pt-BR', { maximumSignificantDigits: 15 })} ${item.unit}`,
    [item.modality, names.get(item.moleculeId), item.evidenceTitle, item.demo && 'Demonstração'].filter(Boolean).join(' · '),
    item.condition, () => openEditor('measurements', item)))
  $('#measurement-list').replaceChildren(...(values.length ? values : [node('p', 'Cadastre uma biomolécula e uma fonte para registrar medições.')]))
}

function analysisGroup(title, summary, rows) {
  const group = node('div', null, 'analysis-group')
  const metrics = node('dl')
  for (const [label, value] of rows) metrics.append(node('dt', label), node('dd', value))
  group.append(node('h4', title), node('p', summary), metrics)
  return group
}

function renderAnalysis(result, output) {
  const format = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })
  const groups = []
  if (result.sequence) {
    const sequence = result.sequence
    const rows = [
      ['Comprimento', format.format(sequence.length)],
      ['Composição', Object.entries(sequence.composition).map(([symbol, count]) =>
        `${symbol} ${format.format(count)}`).join(' · ')],
    ]
    if (Object.hasOwn(sequence, 'gcPercent')) {
      rows.push(['GC entre bases canônicas', sequence.gcPercent === null ? 'Indisponível'
        : `${format.format(sequence.gcPercent)}%`], ['Bases ambíguas', format.format(sequence.ambiguousCount)])
    }
    groups.push(analysisGroup('Sequência', `Biopython ${sequence.version}`, rows))
  }
  if (result.structure) {
    const structure = result.structure
    groups.push(analysisGroup('Estrutura PDB', `MDAnalysis ${structure.version}`, [
      ['Átomos', format.format(structure.atoms)],
      ['Resíduos', format.format(structure.residues)],
      ['Cadeias identificadas', structure.chains.join(', ') || 'Não informadas'],
      ['Modelos no arquivo', format.format(structure.models)],
      ['Extensão X × Y × Z (modelo 1)', structure.extentAngstrom.map(value => format.format(value)).join(' × ') + ' Å'],
    ]))
  }
  output.replaceChildren(...groups, ...result.notices.map(text => node('p', text)))
}

function analysisPanel(molecule) {
  const panel = node('section', null, 'analysis-panel')
  const heading = node('h4', 'Análise molecular')
  const output = node('div')
  output.setAttribute('aria-live', 'polite')
  const { biopython, mdanalysis } = state.catalog.analysisLibraries
  if ((molecule.sequence && biopython) || (molecule.pdb && mdanalysis)) {
    const trigger = button('Analisar registro', async () => {
      trigger.disabled = true
      output.replaceChildren(node('p', 'Analisando os dados importados…'))
      try {
        const result = await api(`molecules/${molecule.id}/analysis`)
        renderAnalysis(result, output)
        if (result.structure?.chains.length >= 2) output.append(contactPanel(molecule, result.structure.chains, result.structure.proteinChains))
        trigger.hidden = true
      } catch (error) {
        output.replaceChildren(node('p', error.message, 'analysis-error'))
      } finally {
        trigger.disabled = false
      }
    })
    panel.append(heading, trigger, output)
  } else {
    panel.append(heading, node('p', 'Configure o ambiente Python do projeto para analisar o registro.'))
  }
  return panel
}

function contactPanel(molecule, chains, proteinChains = []) {
  const section = node('section', null, 'analysis-group')
  section.append(node('h4', 'Proximidade entre cadeias'),
    node('p', 'Compara átomos pesados no primeiro modelo e mostra a menor distância para cada par de resíduos.'))
  const form = node('form', null, 'contact-form')
  const createSelect = (label, value) => {
    const wrapper = node('label', label)
    const select = node('select')
    setOptions(select, chains, value)
    wrapper.append(select)
    form.append(wrapper)
    return select
  }
  const defaults = proteinChains.length >= 2 ? proteinChains : chains
  const chainA = createSelect('Primeira cadeia', defaults[0])
  const chainB = createSelect('Segunda cadeia', defaults[1])
  const cutoffLabel = node('label', 'Distância máxima (Å)')
  const cutoff = node('input')
  cutoff.type = 'number'
  cutoff.min = '0.1'
  cutoff.max = '10'
  cutoff.step = '0.1'
  cutoff.value = '5'
  cutoff.required = true
  cutoffLabel.append(cutoff)
  const submit = node('button', 'Calcular proximidade', 'secondary')
  submit.type = 'submit'
  const output = node('div', null, 'contact-results')
  output.setAttribute('aria-live', 'polite')
  form.append(cutoffLabel, submit)
  section.append(form, output)
  form.addEventListener('submit', async event => {
    event.preventDefault()
    if (chainA.value === chainB.value) {
      output.replaceChildren(node('p', 'Selecione duas cadeias diferentes.', 'analysis-error'))
      return
    }
    submit.disabled = true
    output.replaceChildren(node('p', 'Calculando proximidades…'))
    try {
      const result = await api(`molecules/${molecule.id}/contacts`, 'POST', {
        chainA: chainA.value, chainB: chainB.value, cutoff: Number(cutoff.value),
      })
      const list = node('ol')
      const residue = (chain, item) => `${chain} · ${item.name} ${item.number}${item.insertion}`
      for (const item of result.contacts) {
        list.append(node('li', `${residue(result.chainA, item.residueA)} ↔ ${residue(result.chainB, item.residueB)} · ${item.distance.toLocaleString('pt-BR')} Å`))
      }
      output.replaceChildren(node('p', `${result.residuePairs} pares de resíduos · ${result.atomPairs} pares de átomos · até ${result.cutoff.toLocaleString('pt-BR')} Å`), list)
    } catch (error) {
      output.replaceChildren(node('p', error.message, 'analysis-error'))
    } finally {
      submit.disabled = false
    }
  })
  return section
}

function showRepresentation() {
  const molecule = state.molecule
  const isRibbon = $('#representation').value === 'cartoon'
  const canvas = $('#structure-canvas')
  const ribbon = $('#cartoon-viewer')
  canvas.hidden = !molecule?.pdb || isRibbon
  ribbon.hidden = !molecule?.pdb || !isRibbon
  $('#viewer-bar').hidden = !molecule?.pdb || isRibbon
  if (!molecule?.pdb) return
  if (!isRibbon) {
    viewer.setStructure(molecule.pdb)
    $('#viewer-caption').textContent = 'Arraste para girar, role para ampliar e selecione um átomo para inspecioná-lo.'
    return
  }
  try {
    if (!window.$3Dmol) throw new Error('Biblioteca de visualização indisponível.')
    ribbonViewer ??= window.$3Dmol.createViewer(ribbon, { backgroundColor: '#132b2b' })
    if (!ribbonViewer) throw new Error('O navegador não disponibilizou WebGL.')
    ribbonViewer.clear()
    ribbonViewer.addModel(molecule.pdb, 'pdb')
    ribbonViewer.setStyle({}, { cartoon: { colorscheme: 'chain' } })
    ribbonViewer.zoomTo()
    ribbonViewer.resize()
    ribbonViewer.render()
    $('#viewer-caption').textContent = 'Fitas coloridas por cadeia. Arraste para girar e role para ampliar.'
  } catch (error) {
    $('#representation').value = 'atoms'
    showRepresentation()
    status('Não foi possível abrir a representação em fitas. Confira o suporte a WebGL no navegador.', true)
  }
}

function renderMolecule() {
  const molecule = state.molecule
  const hasPdb = Boolean(molecule?.pdb)
  $('#empty-structure').hidden = hasPdb
  $('#empty-title').textContent = molecule ? 'Estrutura PDB pendente' : 'Nenhuma estrutura selecionada'
  $('#empty-text').textContent = molecule
    ? 'Edite o registro molecular para importar um arquivo com coordenadas.'
    : 'Cadastre uma biomolécula com arquivo PDB ou abra o exemplo para explorar o visor.'
  $('#load-demo').hidden = Boolean(molecule)
  $('#structure-canvas').hidden = !hasPdb
  $('#cartoon-viewer').hidden = true
  $('#representation-controls').hidden = !hasPdb
  $('#representation').value = 'atoms'
  $('#viewer-bar').hidden = !hasPdb
  const caption = $('#viewer-caption')
  caption.hidden = !hasPdb
  const metadata = viewer.setStructure(molecule?.pdb)
  if (hasPdb) {
    caption.textContent = metadata.bonds
      ? 'Arraste para girar, role para ampliar e selecione um átomo para inspecioná-lo.'
      : 'Arraste para girar. Este arquivo é exibido como pontos por não conter ligações CONECT.'
  }
  const record = $('#record')
  if (!molecule) {
    record.replaceChildren(node('p', 'Selecione uma biomolécula no catálogo para ver a ficha e exportar o dossiê.', 'empty-copy'))
    return
  }
  const content = node('div', null, 'record-content')
  content.append(node('h3', molecule.name), node('span', molecule.kind, 'pill'))
  if (molecule.demo) content.append(node('p', 'Demonstração com dados fictícios'))
  if (molecule.project) content.append(node('p', molecule.project))
  if (molecule.description) content.append(node('p', molecule.description))
  if (molecule.sequence) {
    const details = node('details')
    details.append(node('summary', `Sequência · ${molecule.sequence.length.toLocaleString('pt-BR')} símbolos`),
      node('pre', molecule.sequence.match(/.{1,60}/g).join('\n')))
    content.append(details)
  }
  const actions = node('div', null, 'record-actions')
  const dossier = node('a', 'Exportar dossiê')
  dossier.href = `/api/molecules/${molecule.id}/dossier`
  actions.append(button('Editar', () => openEditor('molecules', molecule)), dossier)
  if (hasPdb) {
    const file = node('a', 'Baixar PDB')
    file.href = `/api/molecules/${molecule.id}/pdb`
    actions.append(file)
  }
  content.append(actions)
  if (molecule.sequence || hasPdb) content.append(analysisPanel(molecule))
  record.replaceChildren(content)
}

async function chooseMolecule(id, goToOverview = false) {
  const token = ++state.request
  const molecule = id ? await api('molecules/' + id) : null
  if (token !== state.request) return
  state.molecule = molecule
  renderCatalog()
  renderMolecule()
  if (goToOverview) showView('overview')
}

async function reload(id = state.molecule?.id) {
  state.catalog = await api('catalog')
  await chooseMolecule(id ?? state.catalog.molecules.find(item => !item.demo)?.id ?? state.catalog.molecules[0]?.id)
}

function moleculeOptions() {
  return state.catalog.molecules.map(molecule => [molecule.id, molecule.name])
}

function control(name, label, { type = 'text', choices, value = '', max, required = false, hint } = {}) {
  const wrapper = node('label', label)
  const input = node(choices ? 'select' : type === 'textarea' ? 'textarea' : 'input')
  input.name = name
  input.required = required
  if (choices) setOptions(input, choices, value)
  else if (type === 'textarea') input.value = value
  else {
    input.type = type
    if (type !== 'file') input.value = value
  }
  if (max) input.maxLength = max
  if (type === 'number') input.step = 'any'
  if (type === 'file') input.accept = '.pdb,.ent'
  wrapper.append(input)
  if (hint) wrapper.append(node('small', hint))
  return { wrapper, input }
}

function openEditor(collection, record = {}) {
  if (!state.catalog) return
  const container = $('#fields')
  container.replaceChildren()
  const add = (...args) => {
    const field = control(...args)
    container.append(field.wrapper)
    return field.input
  }
  const current = state.molecule?.id ?? ''
  const options = state.catalog.options
  const labels = { molecules: 'biomolécula', evidence: 'fonte', measurements: 'medição', pdf: 'PDF' }
  state.edit = { collection, record }
  const action = { measurements: 'Registrar', pdf: 'Importar' }[collection] || 'Cadastrar'
  $('#editor-title').textContent = `${record.id ? 'Editar' : action} ${labels[collection]}`
  $('#save').textContent = collection === 'pdf' ? 'Importar' : 'Salvar'
  $('#editor-error').hidden = true
  if (collection === 'molecules') {
    add('name', 'Nome', { value: record.name, max: 120, required: true })
    add('kind', 'Classe molecular', { choices: [['', 'Selecione'], ...options.kinds], value: record.kind, required: true })
    add('project', 'Linha de pesquisa', { value: record.project, max: 150 })
    add('description', 'Observações', { type: 'textarea', value: record.description, max: 2400 })
    add('sequence', 'Sequência ou FASTA', { type: 'textarea', value: record.sequence, max: 50000,
      hint: 'Opcional para proteína, peptídeo, RNA e oligonucleotídeo.' })
    add('file', 'Arquivo PDB', { type: 'file',
      hint: record.pdb ? 'O PDB atual será mantido se nenhum arquivo for escolhido.' : 'Opcional. Até 800 kB.' })
    if (record.pdb) {
      const remove = add('removePdb', 'Remover PDB deste registro', { type: 'checkbox' })
      remove.value = 'yes'
    }
  } else if (collection === 'evidence') {
    const hasPdf = state.catalog.documents?.some(document => document.evidenceId === record.id)
    add('title', 'Título da fonte', { value: record.title, max: 220, required: true })
    add('kind', 'Tipo de fonte', { choices: hasPdf ? ['Artigo'] : [['', 'Selecione'], ...options.sourceKinds], value: record.kind, required: true })
    add('moleculeId', 'Biomolécula', { choices: [['', 'Acervo geral'], ...moleculeOptions()], value: record.id ? record.moleculeId ?? '' : current })
    add('reference', 'Referência', { value: record.reference, max: 260, required: true, hint: 'DOI, número de patente, ID de cadastro ou localização do registro interno.' })
    add('url', 'URL da fonte', { type: 'url', value: record.url, max: 1000 })
    add('content', 'Trecho da fonte', { type: 'textarea', value: record.content, max: 12000, required: !hasPdf })
  } else if (collection === 'pdf') {
    const articles = state.catalog.evidence.filter(source => source.kind === 'Artigo')
    const source = add('evidenceId', 'Fonte existente', {
      choices: [['', 'Cadastrar pelo título e DOI'], ...articles.map(article => [article.id, article.title])],
    })
    add('pdf', 'Arquivo PDF', { type: 'file', required: true, hint: 'Até 64 MiB e 500 páginas.' }).accept = '.pdf,application/pdf'
    const title = add('title', 'Título', { max: 220, required: true })
    const origin = add('url', 'URL de origem', { type: 'url', max: 1000 })
    const molecule = add('moleculeId', 'Biomolécula', { choices: [['', 'Acervo geral'], ...moleculeOptions()], value: current })
    add('authors', 'Autores', { max: 2000 })
    add('year', 'Ano', { max: 4 }).inputMode = 'numeric'
    add('doi', 'DOI', { max: 260 })
    source.addEventListener('change', () => {
      const existing = articles.find(article => article.id === source.value)
      title.disabled = origin.disabled = molecule.disabled = Boolean(existing)
    })
  } else {
    const molecule = add('moleculeId', 'Biomolécula', { choices: [['', 'Selecione'], ...moleculeOptions()],
      value: record.moleculeId ?? current, required: true })
    const source = add('evidenceId', 'Fonte da medição', { choices: [], required: true,
      hint: 'Cadastre a fonte em Evidências antes de registrar a medição.' })
    const update = value => {
      const matches = state.catalog.evidence.filter(item => !item.moleculeId || item.moleculeId === molecule.value)
      setOptions(source, [['', 'Selecione'], ...matches.map(item => [item.id, `${item.title} · ${item.reference}`])], value)
    }
    update(record.evidenceId)
    molecule.addEventListener('change', () => update(source.value))
    add('modality', 'Modalidade', { choices: [['', 'Selecione'], ...options.modalities], value: record.modality, required: true })
    add('metric', 'Nome da medida', { value: record.metric, max: 120, required: true })
    add('value', 'Valor', { type: 'number', value: record.value, required: true })
    add('unit', 'Unidade', { value: record.unit, max: 50, required: true })
    add('condition', 'Condição experimental', { type: 'textarea', value: record.condition, max: 1000, required: true })
  }
  editor.showModal()
}

async function run(work) {
  try {
    status()
    await work()
  } catch (error) {
    status(error.message, true)
  }
}

for (const tab of document.querySelectorAll('[data-view]')) {
  tab.addEventListener('click', () => showView(tab.dataset.view))
}
$('#new-molecule').addEventListener('click', () => openEditor('molecules'))
$('#new-evidence').addEventListener('click', () => openEditor('evidence'))
$('#import-pdf').addEventListener('click', () => openEditor('pdf'))
$('#new-measurement').addEventListener('click', () => {
  if (state.catalog && (!state.catalog.molecules.length || !state.catalog.evidence.length)) {
    status('Cadastre uma biomolécula e uma fonte antes de registrar uma medição.', true)
    return
  }
  openEditor('measurements')
})
$('#reset-view').addEventListener('click', viewer.reset)
$('#representation').addEventListener('change', showRepresentation)
for (const id of ['cancel', 'dismiss']) document.getElementById(id).addEventListener('click', () => editor.close())
editor.addEventListener('cancel', event => {
  if ($('#save').disabled) event.preventDefault()
})

$('#editor-form').addEventListener('submit', async event => {
  event.preventDefault()
  const { collection, record } = state.edit
  const errorNotice = $('#editor-error')
  const saveButton = $('#save')
  const dismiss = ['cancel', 'dismiss'].map(id => document.getElementById(id))
  saveButton.disabled = true
  dismiss.forEach(item => { item.disabled = true })
  errorNotice.hidden = true
  try {
    const form = new FormData(event.currentTarget)
    const data = Object.fromEntries(form)
    if (collection === 'molecules') {
      if (data.file.size > PDB_MAX_BYTES) throw new Error('O limite para PDB é 800 kB.')
      if (data.file.name && data.file.size === 0) throw new Error('O arquivo PDB está vazio.')
      data.pdb = data.file.size ? await data.file.text() : data.removePdb ? '' : record.pdb ?? ''
      delete data.file
      delete data.removePdb
    }
    if (collection === 'measurements') data.value = Number(data.value)
    if (collection === 'pdf' && data.pdf.size > 64 * 1024 * 1024) throw new Error('O PDF ultrapassa 64 MiB.')
    const result = collection === 'pdf' ? await api('evidence/pdf', 'POST', form)
      : await api(record.id ? `${collection}/${record.id}` : collection, record.id ? 'PUT' : 'POST', data)
    editor.close()
    await run(async () => {
      await reload(collection === 'molecules' ? result.id : undefined)
      if (collection === 'evidence' || collection === 'pdf') {
        state.searchRequest++
        $('#results').hidden = true
        for (const button of $('#search-form').querySelectorAll('button')) button.disabled = false
      }
      if (collection === 'pdf') {
        const action = result.duplicate ? 'PDF já cadastrado' : 'PDF importado'
        status(`${action}. ${result.readablePages} de ${result.pageCount} páginas pesquisáveis.`)
      } else status('Registro salvo.')
    })
  } catch (error) {
    errorNotice.textContent = error.message
    errorNotice.hidden = false
  } finally {
    saveButton.disabled = false
    dismiss.forEach(item => { item.disabled = false })
  }
})

$('#load-demo').addEventListener('click', async event => {
  const trigger = event.currentTarget
  trigger.disabled = true
  await run(async () => {
    const demo = await api('demo', 'POST', {})
    await reload(demo.id)
    status('Exemplo carregado com dados fictícios.')
  })
  trigger.disabled = false
})

$('#search-form').addEventListener('submit', async event => {
  event.preventDefault()
  const token = ++state.searchRequest
  const data = Object.fromEntries(new FormData(event.currentTarget))
  data.semantic = Boolean(data.semantic)
  const buttons = event.currentTarget.querySelectorAll('button')
  const endpoint = event.submitter?.value === 'answer' ? 'evidence/answer' : 'search'
  buttons.forEach(button => { button.disabled = true })
  $('#results').hidden = false
  $('#results').replaceChildren(node('p', endpoint === 'search' ? 'Buscando trechos…' : 'Consultando o acervo…'))
  await run(async () => {
    const response = await api(endpoint, 'POST', data)
    if (token !== state.searchRequest) return
    const results = $('#results')
    results.hidden = false
    const summary = response.results.length
      ? `${response.results.length} resultado(s) · Busca ${response.mode === 'semântica' ? 'semântica' : 'por palavras-chave'}`
      : 'Nenhum trecho encontrado com os filtros atuais.'
    results.replaceChildren(node('p', summary))
    if (response.notice) results.append(node('p', response.notice))
    if (response.answer) {
      const answer = node('section', null, 'rag-answer')
      answer.append(node('h3', 'Resposta bibliográfica'), node('p', response.answer.message))
      for (const citation of response.answer.citations ?? []) {
        answer.append(entry(citation.title, [citation.authors, citation.year, citation.reference, citation.filename]
          .filter(Boolean).join(' · '), null, null, citation.pageUrl, `Abrir página ${citation.page}`))
      }
      results.prepend(answer)
    }
    for (const item of response.results) {
      results.append(entry(item.title, [item.kind, item.reference, item.filename, item.demo && 'Demonstração'].filter(Boolean).join(' · '),
        item.excerpt, null, item.pageUrl || item.url, item.page ? `Abrir página ${item.page}` : undefined))
    }
  })
  if (token === state.searchRequest) {
    buttons.forEach(button => { button.disabled = false })
    if (!$('#status').hidden && $('#status').hasAttribute('data-error')) $('#results').hidden = true
  }
})

run(() => reload())
