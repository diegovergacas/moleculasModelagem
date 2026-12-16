import json
from io import BytesIO
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.main import ROOT, create_app
from app.retrieval import Retriever


def sample_pdf(labels):
    writer = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    for label in labels:
        page = writer.add_blank_page(width=300, height=300)
        if label:
            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
            })
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 40 250 Td ({label}) Tj ET".encode("ascii"))
            page.replace_contents(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class CatalogAPI(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "catalog.sqlite"
        app = create_app(self.path, ollama_url="http://127.0.0.1:11434", chat_model="modelo-de-teste")
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.client = await self.enterAsyncContext(AsyncClient(
            transport=ASGITransport(app=app), base_url="http://127.0.0.1",
        ))

    async def create(self, collection, data):
        response = await self.client.post(f"/api/{collection}", json=data)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    async def test_fasta_pdb_and_analysis(self):
        example = json.loads((ROOT / "app/demo.json").read_text(encoding="utf-8"))
        record = await self.create("molecules", {
            "name": "RNA de teste", "kind": "RNA", "sequence": ">ficticio\nacgu\nNN",
            "pdb": example["molecule"]["pdb"],
        })
        self.assertEqual(record["sequence"], "ACGUNN")
        url = f"/api/molecules/{record['id']}"
        data = (await self.client.get(url + "/analysis")).json()
        self.assertEqual(data["sequence"]["gcPercent"], 50)
        self.assertEqual(data["sequence"]["ambiguousCount"], 2)
        self.assertEqual(data["structure"]["atoms"], 18)
        self.assertEqual(data["structure"]["extentAngstrom"], [8.4, 7.9, 4.6])
        self.assertEqual((await self.client.get(url + "/pdb")).text, record["pdb"])
        invalid = await self.client.post("/api/molecules", json={**record, "sequence": ">um\nACGU\n>dois\nACGU"})
        self.assertEqual(invalid.status_code, 400)

    async def test_contacts_between_chains(self):
        pdb = "\n".join([
            "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00  0.00           C",
            "ATOM      2  CB  ALA A   1       1.000   0.000   0.000  1.00  0.00           C",
            "ATOM      3  CA  GLY B   2       4.000   0.000   0.000  1.00  0.00           C",
            "ATOM      4  H   GLY B   2       1.500   0.000   0.000  1.00  0.00           H",
            "END",
        ])
        record = await self.create("molecules", {"name": "Teste", "kind": "Proteína", "pdb": pdb})
        url = f"/api/molecules/{record['id']}/contacts"
        result = await self.client.post(url, json={"chainA": "A", "chainB": "B", "cutoff": 4})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["atomPairs"], 2)
        self.assertEqual(result.json()["residuePairs"], 1)
        self.assertEqual(result.json()["contacts"][0]["distance"], 3)
        self.assertEqual((await self.client.post(url, json={"chainA": "A", "chainB": "A", "cutoff": 4})).status_code, 400)
        self.assertEqual((await self.client.post(url, json={"chainA": "A", "chainB": "B", "cutoff": 11})).status_code, 400)

    async def test_edit_search_provenance_and_reopen(self):
        record = await self.create("molecules", {"name": "Registro A", "kind": "RNA", "sequence": "ACGU"})
        other = await self.create("molecules", {"name": "Registro B", "kind": "Proteína"})
        source = await self.create("evidence", {
            "title": "Intensidade", "kind": "Relatório interno", "reference": "REF-001", "content": "Demonstração.",
        })
        other_source = await self.create("evidence", {**source, "reference": "REF-002", "moleculeId": other["id"]})
        data = {"moleculeId": record["id"], "evidenceId": source["id"], "modality": "Biofísica",
                "metric": "Intensidade", "value": 0, "unit": "u.a.", "condition": "Demonstração"}
        await self.create("measurements", data)
        invalid = await self.client.post("/api/measurements", json={**data, "evidenceId": other_source["id"]})
        self.assertEqual(invalid.status_code, 400)
        conflict = await self.client.put(f"/api/evidence/{source['id']}", json={**source, "moleculeId": other["id"]})
        self.assertEqual(conflict.status_code, 400)
        response = await self.client.post("/api/search", json={"query": "intensidade", "moleculeId": record["id"]})
        self.assertEqual([item["reference"] for item in response.json()["results"]], ["REF-001"])
        url = f"/api/molecules/{record['id']}"
        self.assertEqual((await self.client.put(url, json={**record, "name": "Registro revisado"})).status_code, 200)
        app = create_app(self.path)
        async with app.router.lifespan_context(app):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as reopened:
                report = await reopened.get(url + "/dossier")
                self.assertIn("Registro revisado", report.text)
                self.assertIn("REF-001", report.text)
                self.assertNotIn("REF-002", report.text)
                self.assertIn(".md", report.headers["content-disposition"])

    async def test_semantic_recovery_and_local_access(self):
        await self.client.post("/api/demo", json={})
        await self.client.post("/api/demo", json={})
        snapshot = (await self.client.get("/api/catalog")).json()
        self.assertEqual(len(snapshot["molecules"]), 1)
        query = {"query": "intensidade", "semantic": True}
        with patch.object(Retriever, "embed", side_effect=lambda batch, deadline: [[1, 0] for _ in batch]):
            response = await self.client.post("/api/search", json=query)
        self.assertEqual(response.json()["mode"], "semântica")
        self.assertEqual(response.json()["results"][0]["reference"], "DEMO-001")
        with patch.object(Retriever, "embed", side_effect=TimeoutError):
            response = await self.client.post("/api/search", json=query)
        self.assertEqual(response.json()["mode"], "palavras-chave")
        self.assertEqual(response.json()["results"][0]["reference"], "DEMO-001")
        bad_host = await self.client.get("/api/catalog", headers={"Host": "example.org"})
        self.assertEqual(bad_host.status_code, 403)
        too_large = await self.client.post("/api/search", json={"query": "a" * 1_600_000})
        self.assertEqual(too_large.status_code, 413)

    async def test_pdf_versions_page_links_and_opt_in_reference_answer(self):
        molecule = await self.create("molecules", {"name": "Amostra", "kind": "Proteína"})
        source = await self.create("evidence", {
            "title": "Estudo piloto", "kind": "Artigo", "reference": "DOI: 10.0000/piloto",
            "content": "Anotação preexistente.", "moleculeId": molecule["id"],
        })
        metadata = {"title": "Estudo piloto", "doi": "https://doi.org/10.0000/PILOTO", "authors": "Autora Teste", "year": "2026"}
        original = sample_pdf(["Introduction", "benchmark saturno", ""])
        response = await self.client.post("/api/evidence/pdf", data=metadata, files={
            "pdf": ("piloto.pdf", original, "application/pdf"),
        })
        self.assertEqual(response.status_code, 201, response.text)
        document = response.json()
        self.assertEqual(document["evidenceId"], source["id"])
        self.assertEqual((document["pageCount"], document["readablePages"]), (3, 2))
        measurement = await self.create("measurements", {
            "moleculeId": molecule["id"], "evidenceId": source["id"], "modality": "Biofísica",
            "metric": "Intensidade", "value": 1, "unit": "u.a.", "condition": "Teste de restauração",
        })
        duplicate = await self.client.post("/api/evidence/pdf", data=metadata, files={
            "pdf": ("outro-nome.pdf", original, "application/pdf"),
        })
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json()["id"], document["id"])
        revised = await self.client.post("/api/evidence/pdf", data=metadata, files={
            "pdf": ("piloto-revisado.pdf", sample_pdf(["benchmark saturno"]), "application/pdf"),
        })
        self.assertEqual(revised.status_code, 201, revised.text)
        self.assertEqual(revised.json()["evidenceId"], source["id"])
        self.assertNotEqual(revised.json()["id"], document["id"])
        saved = await self.client.get(f"/api/evidence/{source['id']}")
        self.assertEqual(saved.json()["content"], "Anotação preexistente.")

        query = {"query": "saturno", "moleculeId": molecule["id"], "kind": "Artigo"}
        with patch("app.retrieval.build_opener") as opener:
            missing = await self.client.post("/api/evidence/answer", json={**query, "query": "ornitorrinco"})
            self.assertEqual(missing.json()["answer"]["status"], "insufficient")
            self.assertEqual(missing.json()["results"], [])
            search_response = await self.client.post("/api/search", json=query)
            opener.assert_not_called()
            results = search_response.json()["results"]
            self.assertEqual({(item["documentId"], item["page"]) for item in results}, {
                (document["id"], 2), (revised.json()["id"], 1),
            })
            opener.return_value.open.return_value.__enter__.return_value = BytesIO(
                json.dumps({"message": {"content": json.dumps({"pages": [1]})}}).encode()
            )
            rag = await self.client.post("/api/evidence/answer", json=query)
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
            self.assertEqual(json.loads(request.data)["model"], "modelo-de-teste")
            self.assertNotIn("benchmark saturno", request.data.decode())
            self.assertEqual(rag.json()["answer"]["status"], "ok", rag.text)
            self.assertEqual(rag.json()["answer"]["citations"][0]["pageUrl"], results[0]["pageUrl"])
            opener.return_value.open.side_effect = TimeoutError
            unavailable = await self.client.post("/api/evidence/answer", json=query)
            self.assertEqual(unavailable.json()["answer"]["status"], "unavailable")
            self.assertEqual(unavailable.json()["results"], results)
        pdf = await self.client.get(f"/api/evidence/pdf/{document['id']}")
        self.assertEqual(pdf.content, original)
        self.assertIn("inline", pdf.headers["content-disposition"])
        report = await self.client.get(f"/api/molecules/{molecule['id']}/dossier")
        self.assertIn(document["id"], report.text)

        invalid = await self.client.post("/api/evidence/pdf", data={"title": "Inválido"}, files={
            "pdf": ("inválido.pdf", b"not a PDF", "application/pdf"),
        })
        self.assertEqual(invalid.status_code, 400)
        catalog = (await self.client.get("/api/catalog")).json()
        self.assertEqual(len(catalog["evidence"]), 1)
        self.assertEqual(len(catalog["documents"]), 2)
        self.assertEqual(next(item["unreadablePages"] for item in catalog["documents"] if item["id"] == document["id"]), "3")

        # Cada requisição já fechou sua conexão SQLite quando a cópia é feita.
        restored_path = copy2(self.path, self.path.with_name("restored.sqlite"))
        restored_app = create_app(restored_path)
        async with restored_app.router.lifespan_context(restored_app):
            async with AsyncClient(
                transport=ASGITransport(app=restored_app), base_url="http://127.0.0.1",
            ) as restored:
                restored_catalog = (await restored.get("/api/catalog")).json()
                self.assertEqual(restored_catalog["molecules"], catalog["molecules"])
                self.assertEqual(restored_catalog["documents"], catalog["documents"])
                restored_measurement = (await restored.get(f"/api/measurements/{measurement['id']}")).json()
                self.assertEqual(restored_measurement["evidenceId"], source["id"])
                restored_pdf = await restored.get(f"/api/evidence/pdf/{document['id']}")
                self.assertEqual(restored_pdf.content, original)
                restored_results = (await restored.post("/api/search", json=query)).json()["results"]
                self.assertEqual(restored_results, results)
