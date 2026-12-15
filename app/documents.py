from hashlib import sha256
from io import BytesIO
import logging
import re
from uuid import uuid4

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .catalog import InputError, MissingRecord, evidence_fields, field, lookup, persist, timestamp

MAX_PDF_BYTES = 64 * 1024 * 1024
MAX_PDF_PAGES = 500
MAX_EXTRACTED_CHARACTERS = 2_000_000


def normalize_doi(value):
    if not value:
        return None
    value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.strip(), flags=re.I).lower()
    return value if re.fullmatch(r"10\.\d{4,9}/[^\s]+", value) else None


def extract_pages(original):
    if not original.startswith(b"%PDF-"):
        raise InputError("Envie um arquivo PDF válido.")
    try:
        reader = PdfReader(BytesIO(original))
        if reader.is_encrypted:
            raise InputError("Envie uma versão do PDF sem senha.")
        if not 1 <= len(reader.pages) <= MAX_PDF_PAGES:
            raise InputError(f"O PDF precisa ter de 1 a {MAX_PDF_PAGES} páginas.")
        pages = []
        characters = 0
        for page in reader.pages:
            content = " ".join((page.extract_text() or "").split())
            characters += len(content)
            if characters > MAX_EXTRACTED_CHARACTERS:
                raise InputError("O texto extraído ultrapassou 2 milhões de caracteres.")
            pages.append(content)
        return pages
    except InputError:
        raise
    except (PyPdfError, ValueError, TypeError, KeyError, OSError, RecursionError) as error:
        raise InputError("Não foi possível ler o PDF. Confira se o arquivo abre normalmente.") from error


def imported_pdf(db, pdf_id):
    return db.execute("""
        SELECT p.id, p.evidenceId, p.filename, p.pageCount, p.readablePages, e.title
        FROM evidence_pdfs p JOIN evidence e ON e.id = p.evidenceId WHERE p.id = ?
    """, (pdf_id,)).fetchone()


def find_publication(db, doi, selected):
    article = db.execute("SELECT evidenceId FROM evidence_articles WHERE doi = ?", (doi,)).fetchone() if doi else None
    if selected:
        source = lookup(db, "evidence", selected)
        if not source or source["kind"] != "Artigo":
            raise InputError("Selecione uma fonte existente do tipo Artigo.")
        if article and article["evidenceId"] != selected:
            raise InputError("Este DOI já está cadastrado em outra fonte.")
        return source
    if article:
        return lookup(db, "evidence", article["evidenceId"])
    if doi:
        matches = [dict(source) for source in db.execute("SELECT * FROM evidence WHERE kind = 'Artigo'")
                   if doi in (normalize_doi(source["reference"]), normalize_doi(source["url"]))]
        if len(matches) > 1:
            raise InputError("Há mais de uma fonte cadastrada com esse DOI. Escolha a fonte existente.")
        if matches:
            return matches[0]
    return None


def import_pdf(store, original, filename, data):
    pdf_id = sha256(original).hexdigest()
    with store.connection() as db:
        duplicate = imported_pdf(db, pdf_id)
        if duplicate:
            return {**dict(duplicate), "duplicate": True}

    doi_text = field(data, "doi", "DOI", 260, False)
    doi = normalize_doi(doi_text)
    if doi_text and not doi:
        raise InputError("Informe um DOI válido, como 10.0000/exemplo.")
    authors = field(data, "authors", "autores", 2000, False)
    year_text = field(data, "year", "ano", 4, False)
    if year_text and not re.fullmatch(r"[1-9][0-9]{3}", year_text):
        raise InputError("Informe o ano com quatro dígitos.")
    year = int(year_text) if year_text else None
    selected = field(data, "evidenceId", "fonte existente", 100, False)
    pages = extract_pages(original)
    filename = filename.replace("\\", "/").rsplit("/", 1)[-1][:180] or "documento.pdf"

    with store.connection(write=True) as db:
        duplicate = imported_pdf(db, pdf_id)
        if duplicate:
            return {**dict(duplicate), "duplicate": True}
        source = find_publication(db, doi, selected)
        if source is None:
            source_data = {**data, "kind": "Artigo", "reference": doi or filename,
                           "url": data.get("url") or (f"https://doi.org/{doi}" if doi else "")}
            source = persist(db, "evidence", str(uuid4()), evidence_fields(
                source_data, db, None, require_content=False,
            ))
        article = db.execute("SELECT doi FROM evidence_articles WHERE evidenceId = ?", (source["id"],)).fetchone()
        existing_doi = (article["doi"] if article else None) or normalize_doi(source["reference"]) or normalize_doi(source["url"])
        if doi and existing_doi and doi != existing_doi:
            raise InputError("O DOI informado difere do DOI da fonte selecionada.")
        canonical_doi = doi or existing_doi
        if canonical_doi and db.execute(
            "SELECT 1 FROM evidence_articles WHERE doi = ? AND evidenceId <> ?", (canonical_doi, source["id"]),
        ).fetchone():
            raise InputError("Este DOI já está cadastrado em outra fonte.")
        db.execute("""
            INSERT INTO evidence_articles (evidenceId, doi, authors, year) VALUES (?, ?, ?, ?)
            ON CONFLICT(evidenceId) DO UPDATE SET doi = COALESCE(evidence_articles.doi, excluded.doi),
                authors = COALESCE(NULLIF(evidence_articles.authors, ''), excluded.authors),
                year = COALESCE(evidence_articles.year, excluded.year)
        """, (source["id"], canonical_doi, authors, year))
        db.execute("""
            INSERT INTO evidence_pdfs (id, evidenceId, filename, original, pageCount, readablePages, created)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (pdf_id, source["id"], filename, original, len(pages), sum(map(bool, pages)), timestamp()))
        db.executemany("INSERT INTO evidence_pages (pdfId, page, content) VALUES (?, ?, ?)",
                       ((pdf_id, index, content) for index, content in enumerate(pages, 1)))
        result = dict(imported_pdf(db, pdf_id))

    logging.getLogger("modelagem").info("PDF importado id=%s páginas=%d pesquisáveis=%d",
                                        pdf_id, result["pageCount"], result["readablePages"])
    return {**result, "duplicate": False}


def get_pdf(store, pdf_id):
    with store.connection() as db:
        row = db.execute("SELECT original FROM evidence_pdfs WHERE id = ?", (pdf_id,)).fetchone()
        if row is None:
            raise MissingRecord("PDF não encontrado.")
        return row["original"]


def evidence_sources(store, molecule_id, kind):
    params = (molecule_id, molecule_id, kind, kind)
    condition = "WHERE (? IS NULL OR e.moleculeId IS NULL OR e.moleculeId = ?) AND (? IS NULL OR e.kind = ?)"
    with store.connection() as db:
        db.execute("BEGIN")
        manual = db.execute(f"""
            SELECT e.* FROM evidence e {condition} AND e.content <> '' ORDER BY e.created DESC, e.rowid
        """, params)
        pages = db.execute(f"""
            SELECT e.id, e.title, e.kind, COALESCE(a.doi, e.reference) AS reference, e.url, e.demo,
                a.authors, a.year, p.id AS documentId, p.filename, ep.page, ep.content
            FROM evidence e JOIN evidence_articles a ON a.evidenceId = e.id
            JOIN evidence_pdfs p ON p.evidenceId = e.id
            JOIN evidence_pages ep ON ep.pdfId = p.id
            {condition} AND ep.content <> ''
            ORDER BY p.created DESC, p.rowid DESC, ep.page
        """, params)
        return [dict(row) for row in manual] + [dict(row) for row in pages]
