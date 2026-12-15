from collections import OrderedDict
import json
import logging
import math
import re
from threading import Lock
from time import monotonic
import unicodedata
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

STOP_WORDS = set("a e i o u de da do em um uma os as dos das no na nos nas por para com foi foram "
                 "qual quais como que se ao aos ser esta sao".split())


def tokens(text):
    normalized = "".join(c for c in unicodedata.normalize("NFD", text.lower())
                         if not unicodedata.category(c).startswith("M"))
    return set(re.findall(r"[^\W_]+", normalized)) - STOP_WORDS


def passages(sources):
    for source in sources:
        words = source["content"].split()
        for offset in range(0, len(words), 120):
            yield source, " ".join(words[offset:offset + 150])
            if offset + 150 >= len(words):
                break


def cosine(a, b):
    denominator = math.hypot(*a) * math.hypot(*b)
    return math.sumprod(a, b) / denominator if denominator else 0


class LocalOnlyRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class Retriever:
    def __init__(self, url=None, model="qwen3-embedding:0.6b"):
        self.endpoint = None
        if url:
            parsed = urlsplit(url)
            if (parsed.scheme not in ("http", "https") or parsed.username is not None
                    or parsed.hostname not in ("127.0.0.1", "localhost", "::1", "host.docker.internal")):
                raise ValueError("OLLAMA_URL deve apontar para o Ollama local ou para host.docker.internal.")
            self.endpoint = f"{parsed.scheme}://{parsed.netloc}/api/embed"
        self.model = model
        self.cache = OrderedDict()
        self.lock = Lock()

    def embed(self, inputs, deadline):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError()
        request = Request(self.endpoint, data=json.dumps({
            "model": self.model, "input": inputs, "truncate": False,
        }).encode(), headers={"Content-Type": "application/json"})
        with build_opener(ProxyHandler({}), LocalOnlyRedirect()).open(request, timeout=remaining) as response:
            vectors = json.loads(response.read(8_000_000))["embeddings"]
        if (not isinstance(vectors, list) or len(vectors) != len(inputs)
                or not all(isinstance(row, list) and row and
                           all(type(value) in (float, int) and math.isfinite(value) for value in row)
                           for row in vectors)):
            raise ValueError("Resposta de embeddings inválida.")
        return vectors

    def semantic(self, query, candidates):
        deadline = monotonic() + 20
        vector, = self.embed([f"Instruct: Retrieve passages that answer the question\nQuery: {query}"], deadline)
        texts = [f"{source['title']}\n{source['reference']}\n{excerpt}" for source, excerpt in candidates]
        with self.lock:
            vectors = {text: self.cache.get(text, []) for text in texts}
        pending = [text for text, cached in vectors.items() if len(cached) != len(vector)]
        for offset in range(0, len(pending), 16):
            batch = pending[offset:offset + 16]
            rows = self.embed(batch, deadline)
            if not all(len(row) == len(vector) for row in rows):
                raise ValueError("Dimensões incompatíveis.")
            vectors.update(zip(batch, rows))
        with self.lock:
            self.cache.update(vectors)
            while len(self.cache) > 240:
                self.cache.popitem(last=False)
        return [cosine(vector, vectors[text]) for text in texts]

    def search(self, query, sources, semantic):
        candidates = list(passages(sources))
        mode, notice = "palavras-chave", ""
        scores = None
        if semantic and candidates:
            if not self.endpoint:
                notice = "Configure o Ollama para ativar a busca semântica."
            elif len(candidates) > 160:
                notice = "A busca semântica aceita até 160 trechos por consulta. Aplique um filtro."
            else:
                try:
                    scores = self.semantic(query, candidates)
                    mode = "semântica"
                except (OSError, ValueError, KeyError, TypeError, OverflowError):
                    logging.getLogger("modelagem").warning("Busca semântica indisponível; consulta por palavras-chave utilizada")
                    notice = "Não foi possível consultar o Ollama. Resultados por palavras-chave."
        if scores is None:
            terms = tokens(query)
            scores = [len(terms & tokens(excerpt)) + 2 * len(terms & tokens(source["title"] + " " + source["reference"]))
                      for source, excerpt in candidates]
        seen, results = set(), []
        ranked = sorted(zip(scores, candidates), key=lambda row: row[0], reverse=True)
        for score, (source, excerpt) in ranked:
            document_id, page = source.get("documentId"), source.get("page")
            key = (source["id"], document_id, page)
            if key in seen or (mode == "palavras-chave" and score <= 0):
                continue
            seen.add(key)
            result = {key: source[key] for key in ("id", "title", "kind", "reference", "url", "demo")}
            if document_id is not None:
                result.update(documentId=document_id, page=page, filename=source["filename"],
                              authors=source["authors"], year=source["year"],
                              pageUrl=f"/api/evidence/pdf/{document_id}#page={page}")
            results.append({**result, "excerpt": excerpt})
            if len(results) == 8:
                break
        return {"mode": mode, "notice": notice, "results": results}

    def reference_answer(self, query, search_result, model):
        pages = [result for result in search_result["results"] if "pageUrl" in result]
        if not self.endpoint or not model:
            return {"status": "unavailable", "message": "Configure o Ollama e o modelo de resposta bibliográfica."}
        if not pages:
            return {"status": "insufficient", "message": "A busca não encontrou páginas para referenciar."}

        bibliography = [
            {"index": index, **{key: page[key] for key in ("title", "authors", "year", "reference", "page")}}
            for index, page in enumerate(pages, 1)
        ]
        request = Request(self.endpoint.removesuffix("/embed") + "/chat", data=json.dumps({
            "model": model,
            "stream": False,
            "format": {
                "type": "object",
                "properties": {"pages": {"type": "array", "items": {
                    "type": "integer", "minimum": 1, "maximum": len(pages),
                }, "maxItems": 4, "uniqueItems": True}},
                "required": ["pages"],
                "additionalProperties": False,
            },
            "messages": [
                {"role": "system", "content": (
                    "Selecione referências bibliográficas relacionadas à consulta. "
                    "Responda somente com os índices das páginas mais úteis no campo pages. "
                    "Devolva uma lista vazia se a bibliografia não for suficiente."
                )},
                {"role": "user", "content": json.dumps({"consulta": query, "bibliografia": bibliography}, ensure_ascii=False)},
            ],
        }).encode(), headers={"Content-Type": "application/json"})
        try:
            with build_opener(ProxyHandler({}), LocalOnlyRedirect()).open(request, timeout=45) as response:
                content = json.loads(response.read(64_000))["message"]["content"]
            indices = json.loads(content)["pages"]
            if (not isinstance(indices, list) or len(indices) > 4 or
                    not all(type(index) is int and 1 <= index <= len(pages) for index in indices)):
                raise ValueError("Seleção de páginas inválida.")
        except (OSError, ValueError, TypeError, KeyError):
            logging.getLogger("modelagem").warning("Resposta bibliográfica do Ollama indisponível")
            return {"status": "unavailable", "message": "O Ollama não respondeu. Os trechos da busca seguem abaixo."}
        if not indices:
            return {"status": "insufficient", "message": "As páginas encontradas não sustentam uma resposta bibliográfica."}
        citations = [{key: value for key, value in pages[index - 1].items() if key != "excerpt"}
                     for index in dict.fromkeys(indices)]
        return {"status": "ok", "message": "Páginas selecionadas para a consulta.", "citations": citations}
