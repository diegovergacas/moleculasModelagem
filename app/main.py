from contextlib import asynccontextmanager
import json
import math
import os
from pathlib import Path
import re
import time
from threading import BoundedSemaphore
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from .catalog import Catalog, InputError, KINDS, MissingRecord, MODALITIES, SOURCE_KINDS
from .export import dossier
from .documents import MAX_PDF_BYTES, evidence_sources, get_pdf, import_pdf
from .molecular import chain_contacts, inspect_record, versions
from .retrieval import Retriever
from .logging_setup import configure_logging

ROOT = Path(__file__).resolve().parent.parent
Collection = Literal["molecules", "evidence", "measurements"]
HOST = re.compile(r"(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?", re.IGNORECASE)
RECORD_ID = re.compile(r"[a-z\d-]+", re.ASCII)


async def read_object(request: Request) -> dict:
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Envie os dados em JSON.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 1_600_000:
            raise HTTPException(413, "O envio excede 1,6 MB.")
        body.extend(chunk)
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeError) as error:
        raise HTTPException(400, "Envie um objeto JSON válido.") from error
    if not isinstance(payload, dict):
        raise HTTPException(400, "Envie um objeto JSON válido.")
    return payload


def validate_id(record_id):
    if not RECORD_ID.fullmatch(record_id):
        raise MissingRecord("Registro não encontrado.")


def create_app(database_path=None, ollama_url=None, model=None, chat_model=None):
    path = database_path or os.getenv("MODELAGEM_DB", ROOT / "data" / "modelagem.sqlite")
    retriever = Retriever(ollama_url or os.getenv("OLLAMA_URL"), model or os.getenv("OLLAMA_EMBED_MODEL", "qwen3-embedding:0.6b"))
    chat_model = chat_model if chat_model is not None else os.getenv("OLLAMA_CHAT_MODEL", "")
    analysis_slots = BoundedSemaphore(2)
    pdf_slot = BoundedSemaphore(1)

    @asynccontextmanager
    async def lifespan(application):
        logger = configure_logging()
        try:
            application.state.catalog = Catalog(path)
            application.state.libraries = versions()
            logger.info("Sistema iniciado")
            yield
        except Exception:
            logger.exception("Falha no ciclo de vida do sistema")
            raise
        finally:
            logger.info("Sistema encerrado")

    application = FastAPI(title="Modelagem Molecular", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @application.middleware("http")
    async def local_access(request, call_next):
        logger = configure_logging()
        started = time.monotonic()
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if not HOST.fullmatch(host) or (origin and origin != f"http://{host}"):
            logger.warning("Requisição recusada por origem ou host incompatível")
            return JSONResponse({"error": "Use o endereço local da aplicação."}, 403)
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Falha não tratada em %s", request.method)
            raise
        route = request.scope.get("route")
        route_path = getattr(route, "path", "rota desconhecida")
        if route_path != "/":
            logger.info("Requisição método=%s rota=%s status=%s duração_ms=%.1f",
                        request.method, route_path, response.status_code, (time.monotonic() - started) * 1000)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(InputError)
    async def bad_input(request, error):
        return JSONResponse({"error": str(error)}, 400)

    @application.exception_handler(MissingRecord)
    async def missing_record(request, error):
        return JSONResponse({"error": str(error)}, 404)

    @application.exception_handler(HTTPException)
    async def http_error(request, error):
        return JSONResponse({"error": error.detail}, error.status_code)

    def catalog(request: Request) -> Catalog:
        return request.app.state.catalog

    @application.get("/api/catalog")
    def list_catalog(request: Request, store=Depends(catalog)):
        return {**store.snapshot(), "options": {"kinds": KINDS, "sourceKinds": SOURCE_KINDS, "modalities": MODALITIES},
                "semanticAvailable": bool(retriever.endpoint), "analysisLibraries": request.app.state.libraries,
                "ragAvailable": bool(retriever.endpoint and chat_model)}

    @application.post("/api/demo")
    def load_demo(data=Depends(read_object), store=Depends(catalog)):
        return {"id": store.seed_demo()}

    def search_evidence(data, store):
        query, molecule_id, kind = data.get("query"), data.get("moleculeId"), data.get("kind")
        if not isinstance(query, str) or not query.strip() or len(query) > 600:
            raise InputError("Informe uma consulta de até 600 caracteres.")
        if molecule_id:
            if not isinstance(molecule_id, str):
                raise InputError("Biomolécula não encontrada.")
            try:
                store.get("molecules", molecule_id)
            except MissingRecord as error:
                raise InputError("Biomolécula não encontrada.") from error
        if kind and kind not in SOURCE_KINDS:
            raise InputError("Tipo de fonte inválido.")
        return retriever.search(query, evidence_sources(store, molecule_id or None, kind or None),
                                data.get("semantic") is True)

    @application.post("/api/search")
    def search(data=Depends(read_object), store=Depends(catalog)):
        return search_evidence(data, store)

    @application.post("/api/evidence/answer")
    def answer(data=Depends(read_object), store=Depends(catalog)):
        result = search_evidence(data, store)
        return {**result, "answer": retriever.reference_answer(data["query"].strip(), result, chat_model)}

    @application.post("/api/evidence/pdf", status_code=201)
    async def upload_pdf(request: Request, store=Depends(catalog)):
        length = request.headers.get("content-length", "")
        if length.isdecimal() and int(length) > MAX_PDF_BYTES + 64_000:
            raise HTTPException(413, "O PDF ultrapassa 64 MiB.")
        if not pdf_slot.acquire(blocking=False):
            raise HTTPException(503, "Há uma importação de PDF em andamento. Tente novamente em instantes.")
        try:
            async with request.form(max_files=1, max_fields=10, max_part_size=16_384) as form:
                upload = form.get("pdf")
                if not isinstance(upload, UploadFile):
                    raise InputError("Selecione um arquivo PDF.")
                if upload.size is not None and upload.size > MAX_PDF_BYTES:
                    raise HTTPException(413, "O PDF ultrapassa 64 MiB.")
                original = await upload.read(MAX_PDF_BYTES + 1)
                if len(original) > MAX_PDF_BYTES:
                    raise HTTPException(413, "O PDF ultrapassa 64 MiB.")
                metadata = {key: form.get(key) for key in ("title", "authors", "year", "doi", "url", "moleculeId", "evidenceId")}
                result = await run_in_threadpool(import_pdf, store, original, upload.filename or "documento.pdf", metadata)
                return JSONResponse(result, status_code=200 if result["duplicate"] else 201)
        finally:
            pdf_slot.release()

    @application.get("/api/evidence/pdf/{pdf_id}")
    def read_pdf(pdf_id: str, store=Depends(catalog)):
        if not re.fullmatch(r"[a-f0-9]{64}", pdf_id):
            raise MissingRecord("PDF não encontrado.")
        return Response(get_pdf(store, pdf_id), media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{pdf_id}.pdf"'})

    @application.get("/api/molecules/{record_id}/analysis")
    def analyze(record_id: str, store=Depends(catalog)):
        validate_id(record_id)
        molecule = store.get("molecules", record_id)
        if not molecule["sequence"] and not molecule["pdb"]:
            raise InputError("Adicione uma sequência ou PDB ao registro.")
        if not analysis_slots.acquire(blocking=False):
            raise HTTPException(503, "Há análises em andamento. Tente novamente em instantes.")
        try:
            return inspect_record(molecule)
        finally:
            analysis_slots.release()

    @application.post("/api/molecules/{record_id}/contacts")
    def contacts(record_id: str, data=Depends(read_object), store=Depends(catalog)):
        validate_id(record_id)
        molecule = store.get("molecules", record_id)
        if not molecule["pdb"]:
            raise InputError("Adicione um PDB ao registro.")
        a, b, cutoff = data.get("chainA"), data.get("chainB"), data.get("cutoff")
        if not isinstance(a, str) or not isinstance(b, str) or not a or not b or len(a) > 1 or len(b) > 1:
            raise InputError("Selecione duas cadeias identificadas no arquivo.")
        if type(cutoff) not in (int, float) or not math.isfinite(cutoff) or not 0 < cutoff <= 10:
            raise InputError("Informe uma distância maior que zero e até 10 Å.")
        if not analysis_slots.acquire(blocking=False):
            raise HTTPException(503, "Há análises em andamento. Tente novamente em instantes.")
        try:
            try:
                return chain_contacts(molecule["pdb"], a, b, cutoff)
            except ValueError as error:
                raise InputError(str(error)) from error
        finally:
            analysis_slots.release()

    @application.get("/api/molecules/{record_id}/{artifact}")
    def export_record(request: Request, record_id: str, artifact: Literal["dossier", "pdb"], store=Depends(catalog)):
        validate_id(record_id)
        molecule = store.get("molecules", record_id)
        if artifact == "pdb":
            if not molecule["pdb"]:
                raise MissingRecord("PDB não registrado.")
            content, extension = molecule["pdb"], "pdb"
        else:
            content = dossier(molecule, store.snapshot(), str(request.base_url).rstrip("/"))
            extension = "md"
        return PlainTextResponse(content, headers={"Content-Disposition": f'attachment; filename="{record_id}.{extension}"'})

    @application.post("/api/{collection}", status_code=201)
    def add(collection: Collection, data=Depends(read_object), store=Depends(catalog)):
        return store.save(collection, data)

    @application.get("/api/{collection}/{record_id}")
    def get(collection: Collection, record_id: str, store=Depends(catalog)):
        validate_id(record_id)
        return store.get(collection, record_id)

    @application.put("/api/{collection}/{record_id}")
    def edit(collection: Collection, record_id: str, data=Depends(read_object), store=Depends(catalog)):
        validate_id(record_id)
        return store.save(collection, data, record_id)

    assets = {
        "": ("index.html", "text/html"),
        "style.css": ("style.css", "text/css"),
        "interface.mjs": ("interface.mjs", "text/javascript"),
        "api.mjs": ("api.mjs", "text/javascript"),
        "viewer.mjs": ("viewer.mjs", "text/javascript"),
        "formats.mjs": ("formats.mjs", "text/javascript"),
        "vendor/3Dmol-min.js": ("vendor/3Dmol-min.js", "text/javascript"),
    }

    @application.get("/favicon.ico")
    def favicon():
        return Response(status_code=204)

    @application.get("/{asset:path}")
    def static_asset(asset: str):
        if asset not in assets:
            raise HTTPException(404, "Página não encontrada.")
        name, media_type = assets[asset]
        return FileResponse(ROOT / "public" / name, media_type=media_type)

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8787")))
