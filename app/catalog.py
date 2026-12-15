from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit
from uuid import uuid4

from .molecular import read_fasta

KINDS = ("Proteína", "RNA", "Oligonucleotídeo", "Peptídeo", "Pequena molécula")
SOURCE_KINDS = ("Artigo", "Patente", "Banco molecular", "Relatório interno", "Outro")
MODALITIES = ("Biofísica", "Hepatócitos", "Organoides 3D", "RNA-seq", "Proteômica", "Outro")
AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWYBXZJUO"
ALPHABETS = {"Proteína": AMINO_ACIDS, "Peptídeo": AMINO_ACIDS,
             "RNA": "ACGURYSWKMBDHVN", "Oligonucleotídeo": "ACGTURYSWKMBDHVN"}
SCHEMA = """
PRAGMA journal_mode = WAL;
CREATE TABLE IF NOT EXISTS molecules (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, project TEXT NOT NULL,
  description TEXT NOT NULL, sequence TEXT NOT NULL, pdb TEXT NOT NULL,
  created TEXT NOT NULL, demo INTEGER NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS evidence (
  id TEXT PRIMARY KEY, moleculeId TEXT REFERENCES molecules(id), title TEXT NOT NULL,
  kind TEXT NOT NULL, reference TEXT NOT NULL, url TEXT NOT NULL, content TEXT NOT NULL,
  created TEXT NOT NULL, demo INTEGER NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS measurements (
  id TEXT PRIMARY KEY, moleculeId TEXT NOT NULL REFERENCES molecules(id),
  evidenceId TEXT NOT NULL REFERENCES evidence(id), modality TEXT NOT NULL,
  metric TEXT NOT NULL, value REAL NOT NULL, unit TEXT NOT NULL, condition TEXT NOT NULL,
  created TEXT NOT NULL, demo INTEGER NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS evidence_molecule ON evidence(moleculeId);
CREATE INDEX IF NOT EXISTS measurements_molecule ON measurements(moleculeId);
CREATE TABLE IF NOT EXISTS evidence_articles (
  evidenceId TEXT PRIMARY KEY REFERENCES evidence(id),
  doi TEXT UNIQUE, authors TEXT NOT NULL, year INTEGER
) STRICT;
CREATE TABLE IF NOT EXISTS evidence_pdfs (
  id TEXT PRIMARY KEY, evidenceId TEXT NOT NULL REFERENCES evidence_articles(evidenceId),
  filename TEXT NOT NULL, original BLOB NOT NULL, pageCount INTEGER NOT NULL,
  readablePages INTEGER NOT NULL, created TEXT NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS evidence_pdfs_source ON evidence_pdfs(evidenceId);
CREATE TABLE IF NOT EXISTS evidence_pages (
  pdfId TEXT NOT NULL REFERENCES evidence_pdfs(id), page INTEGER NOT NULL,
  content TEXT NOT NULL, PRIMARY KEY (pdfId, page)
) STRICT;
"""


class InputError(ValueError):
    pass


class MissingRecord(LookupError):
    pass


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def field(data, key, label, limit, required=True):
    value = data.get(key)
    if value is not None and not isinstance(value, str):
        raise InputError(f"{label}: use texto.")
    clean = (value or "").strip()
    if required and not clean:
        raise InputError(f"Preencha {label}.")
    if len(clean) > limit:
        raise InputError(f"{label}: limite de {limit} caracteres.")
    return clean


def option(data, key, choices, label):
    value = data.get(key)
    if value not in choices:
        raise InputError(f"Selecione {label}.")
    return value


def validate_pdb(pdb):
    count = 0
    for line in pdb.splitlines():
        record = line[:6].strip()
        if record == "ENDMDL" or (record == "MODEL" and count):
            break
        if record not in ("ATOM", "HETATM"):
            continue
        if len(line) < 54:
            raise InputError("Há uma linha ATOM ou HETATM incompleta no PDB.")
        if any(not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", line[start:start + 8].strip(), re.ASCII)
               for start in (30, 38, 46)):
            raise InputError("O arquivo PDB contém coordenadas inválidas.")
        count += 1
    if not count:
        raise InputError("O arquivo PDB precisa ter registros ATOM ou HETATM.")


def molecule_fields(data):
    kind = option(data, "kind", KINDS, "a classe molecular")
    sequence_text = field(data, "sequence", "sequência", 50_000, False)
    sequence = ""
    if sequence_text.startswith(">"):
        parsed = read_fasta(sequence_text)
        sequence = parsed.get("sequence", "")
        if not sequence:
            raise InputError(parsed.get("error", "Preencha a sequência do registro FASTA."))
    elif sequence_text:
        sequence = "".join(sequence_text.split()).upper()
    if sequence and not set(sequence) <= set(ALPHABETS.get(kind, "")):
        raise InputError("A sequência contém símbolos incompatíveis com a classe selecionada.")
    pdb = data["pdb"] if field(data, "pdb", "PDB", 800_000, False) else ""
    if pdb:
        if len(pdb.encode("utf-8")) > 800_000:
            raise InputError("O limite para PDB é 800 kB.")
        validate_pdb(pdb)
    return {"name": field(data, "name", "nome", 120), "kind": kind,
            "project": field(data, "project", "linha de pesquisa", 150, False),
            "description": field(data, "description", "observações", 2400, False),
            "sequence": sequence, "pdb": pdb}


def evidence_fields(data, db, record_id, *, require_content=True):
    molecule = field(data, "moleculeId", "biomolécula", 100, False) or None
    if molecule and not lookup(db, "molecules", molecule):
        raise InputError("Biomolécula não encontrada.")
    if molecule and db.execute(
        "SELECT 1 FROM measurements WHERE evidenceId = ? AND moleculeId <> ? LIMIT 1", (record_id, molecule)
    ).fetchone():
        raise InputError("A fonte está vinculada a medições de outra biomolécula.")
    url = field(data, "url", "URL", 1000, False)
    if url:
        try:
            parsed = urlsplit(url)
            valid = (parsed.scheme in ("http", "https") and parsed.hostname
                     and parsed.username is None and not re.search(r"[\s\\]", parsed.netloc))
        except ValueError:
            valid = False
        if not valid:
            raise InputError("Informe uma URL HTTP ou HTTPS válida.")
    return {"moleculeId": molecule, "url": url, "title": field(data, "title", "título", 220),
            "kind": option(data, "kind", SOURCE_KINDS, "o tipo de fonte"),
            "reference": field(data, "reference", "referência", 260),
            "content": field(data, "content", "trecho da fonte", 12_000, require_content)}


def measurement_fields(data, db):
    molecule = field(data, "moleculeId", "biomolécula", 100)
    if not lookup(db, "molecules", molecule):
        raise InputError("Biomolécula não encontrada.")
    evidence_id = field(data, "evidenceId", "fonte da medição", 100)
    evidence = lookup(db, "evidence", evidence_id)
    if not evidence or evidence["moleculeId"] not in (None, molecule):
        raise InputError("Selecione uma fonte geral ou vinculada à biomolécula selecionada.")
    value = data.get("value")
    try:
        finite = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise InputError("Informe um valor numérico finito.")
    return {"moleculeId": molecule, "evidenceId": evidence_id, "value": float(value),
            "modality": option(data, "modality", MODALITIES, "a modalidade"),
            "metric": field(data, "metric", "nome da medida", 120),
            "unit": field(data, "unit", "unidade", 50),
            "condition": field(data, "condition", "condição experimental", 1000)}


def lookup(db, table, record_id):
    row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
    return dict(row) if row else None


def persist(db, table, record_id, fields, *, update=False, demo=0):
    if update:
        assignments = ", ".join(f"{key} = ?" for key in fields)
        db.execute(f"UPDATE {table} SET {assignments} WHERE id = ?", (*fields.values(), record_id))
    else:
        row = {"id": record_id, **fields, "created": timestamp(), "demo": demo}
        marks = ", ".join("?" for _ in row)
        db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({marks})", tuple(row.values()))
    return lookup(db, table, record_id)


class Catalog:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connection(self, *, write=False):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db

    def snapshot(self):
        with self.connection() as db:
            db.execute("BEGIN")
            return {
                "molecules": [dict(row) for row in db.execute("""
                    SELECT id, name, kind, project, demo, created, length(sequence) AS sequenceLength,
                        pdb <> '' AS hasStructure FROM molecules ORDER BY created DESC, rowid
                """)],
                "evidence": [dict(row) for row in db.execute("SELECT * FROM evidence ORDER BY created DESC, rowid")],
                "documents": [dict(row) for row in db.execute("""
                    SELECT p.id, p.evidenceId, p.filename, p.pageCount, p.readablePages,
                        a.doi, a.authors, a.year, (
                            SELECT group_concat(page) FROM (
                                SELECT page FROM evidence_pages
                                WHERE pdfId = p.id AND content = '' ORDER BY page
                            )
                        ) AS unreadablePages
                    FROM evidence_pdfs p JOIN evidence_articles a ON a.evidenceId = p.evidenceId
                    ORDER BY p.created DESC, p.rowid DESC
                """)],
                "measurements": [dict(row) for row in db.execute("""
                    SELECT m.*, e.title AS evidenceTitle FROM measurements m
                    JOIN evidence e ON e.id = m.evidenceId ORDER BY m.created DESC, m.rowid
                """)],
            }

    def get(self, table, record_id):
        with self.connection() as db:
            record = lookup(db, table, record_id)
        if not record:
            raise MissingRecord("Registro não encontrado.")
        return record

    def save(self, table, data, record_id=None):
        fields = molecule_fields(data) if table == "molecules" else None
        with self.connection(write=True) as db:
            update = record_id is not None
            if update and not lookup(db, table, record_id):
                raise MissingRecord("Registro não encontrado.")
            if table == "evidence":
                article = db.execute("SELECT 1 FROM evidence_articles WHERE evidenceId = ?", (record_id,)).fetchone()
                fields = evidence_fields(data, db, record_id, require_content=not article)
                if article and fields["kind"] != "Artigo":
                    raise InputError("Mantenha o tipo Artigo para esta fonte com PDF.")
            elif table == "measurements":
                fields = measurement_fields(data, db)
            return persist(db, table, record_id or str(uuid4()), fields, update=update)

    def seed_demo(self):
        demo = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8"))
        with self.connection(write=True) as db:
            if not lookup(db, "molecules", demo["id"]):
                persist(db, "molecules", demo["id"], molecule_fields(demo["molecule"]), demo=1)
                for source in demo["evidence"]:
                    persist(db, "evidence", source["id"], evidence_fields(source, db, source["id"]), demo=1)
                for measurement in demo["measurements"]:
                    persist(db, "measurements", measurement["id"], measurement_fields(measurement, db), demo=1)
        return demo["id"]
