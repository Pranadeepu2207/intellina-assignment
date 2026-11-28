import os
import re
import json
import hashlib
import math
from typing import List, Dict, Any, Optional

from pypdf import PdfReader

from backend.database import CHROMA_DIR

try:
    import chromadb
    from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

    HAS_CHROMADB = True
except ImportError:
    chromadb = None
    Documents = List[str]
    Embeddings = List[List[float]]
    EmbeddingFunction = object
    HAS_CHROMADB = False


class LocalHashEmbeddingFunction(EmbeddingFunction):
    """Deterministic 384-dimensional local embedding using word and char-trigram hashing.
    Ensures ChromaDB vector search works reliably offline without external model downloads.
    """

    def __init__(self, dim: int = 384):
        self.dim = dim

    def _embed_text(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
        tokens = [t for t in cleaned.split() if len(t) > 1]

        for tok in tokens:
            idx = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16) % self.dim
            vec[idx] += 2.0
            # Character trigrams for partial/morphological matching
            if len(tok) >= 3:
                for i in range(len(tok) - 2):
                    tri = tok[i : i + 3]
                    t_idx = int(hashlib.md5(tri.encode("utf-8")).hexdigest(), 16) % self.dim
                    vec[t_idx] += 0.5

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def __call__(self, input: Documents) -> Embeddings:
        return [self._embed_text(doc) for doc in input]


class LocalCollectionFallback:
    """Persistent JSON-backed vector collection with ChromaDB-compatible query/upsert/get/delete API."""

    def __init__(self, path: str, embedding_function: LocalHashEmbeddingFunction):
        self.store_path = os.path.join(path, "vectors.json")
        self._embedding_function = embedding_function
        self._records: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.store_path):
            try:
                with open(self.store_path, "r", encoding="utf-8") as f:
                    self._records = json.load(f)
            except Exception:
                self._records = {}

    def _save(self):
        os.makedirs(os.path.dirname(self.store_path), exist_ok=True)
        with open(self.store_path, "w", encoding="utf-8") as f:
            json.dump(self._records, f)

    def _matches_where(self, meta: Dict[str, Any], where: Optional[Dict[str, Any]]) -> bool:
        if not where:
            return True
        if "$and" in where:
            return all(self._matches_where(meta, cond) for cond in where["$and"])
        return all(meta.get(k) == v for k, v in where.items())

    def upsert(self, ids: List[str], documents: List[str], metadatas: List[Dict[str, Any]]):
        vecs = self._embedding_function(documents)
        for doc_id, doc, meta, vec in zip(ids, documents, metadatas, vecs):
            self._records[doc_id] = {"document": doc, "metadata": meta, "embedding": vec}
        self._save()

    def get(self, where: Optional[Dict[str, Any]] = None, limit: int = 100) -> Dict[str, Any]:
        ids, docs, metas = [], [], []
        for doc_id, rec in self._records.items():
            if self._matches_where(rec["metadata"], where):
                ids.append(doc_id)
                docs.append(rec["document"])
                metas.append(rec["metadata"])
                if len(ids) >= limit:
                    break
        return {"ids": ids, "documents": docs, "metadatas": metas}

    def query(
        self, query_texts: List[str], n_results: int = 4, where: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        q_vec = self._embedding_function(query_texts)[0]
        scored = []
        for rec in self._records.values():
            if not self._matches_where(rec["metadata"], where):
                continue
            sim = sum(a * b for a, b in zip(q_vec, rec["embedding"]))
            scored.append((sim, rec["document"], rec["metadata"]))
        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:n_results]
        return {
            "documents": [[item[1] for item in top]],
            "metadatas": [[item[2] for item in top]],
        }

    def delete(self, ids: List[str]):
        for doc_id in ids:
            self._records.pop(doc_id, None)
        self._save()


_embedding_fn = LocalHashEmbeddingFunction()
_chroma_client = chromadb.PersistentClient(path=CHROMA_DIR) if HAS_CHROMADB else None
_fallback_collection = None


def get_materials_collection():
    global _fallback_collection
    if HAS_CHROMADB and _chroma_client is not None:
        return _chroma_client.get_or_create_collection(
            name="student_materials",
            embedding_function=_embedding_fn,
        )
    if _fallback_collection is None:
        _fallback_collection = LocalCollectionFallback(CHROMA_DIR, _embedding_fn)
    return _fallback_collection


def normalize_doc_type(doc_type: str) -> str:
    mapping = {
        "syllabus": "syllabus",
        "study material": "notes",
        "study_material": "notes",
        "notes": "notes",
        "textbook": "notes",
        "past papers": "past_paper",
        "past_papers": "past_paper",
        "past_paper": "past_paper",
        "past paper": "past_paper",
    }
    return mapping.get(doc_type.strip().lower(), "notes")


def _detect_section_heading(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if len(stripped) <= 80 and (
            stripped.istitle()
            or stripped.isupper()
            or re.match(r"^(Chapter|Section|Unit|Module|Topic)\s+[\dA-Za-z.]+", stripped, re.I)
        ):
            return stripped
    return "General"


def extract_chunks_with_metadata(
    file_path: str, filename: str, doc_type: str, user_id: int
) -> List[Dict[str, Any]]:
    norm_type = normalize_doc_type(doc_type)
    ext = os.path.splitext(filename)[1].lower()
    chunks: List[Dict[str, Any]] = []

    if ext == ".pdf":
        reader = PdfReader(file_path)
        for page_num, page in enumerate(reader.pages):
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            section_heading = _detect_section_heading(text)
            step = 500
            for i in range(0, len(text), step):
                chunk_text = text[i : i + 600].strip()
                if not chunk_text:
                    continue
                chunks.append(
                    {
                        "text": chunk_text,
                        "metadata": {
                            "user_id": int(user_id),
                            "filename": filename,
                            "doc_type": norm_type,
                            "page": page_num + 1,
                            "section_heading": section_heading,
                        },
                    }
                )
    else:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            full_text = f.read()

        # Split into pseudo-pages of ~2000 chars for clear page citations
        page_size = 2000
        pages = [
            full_text[p : p + page_size].strip()
            for p in range(0, len(full_text), page_size)
            if full_text[p : p + page_size].strip()
        ]
        for page_num, page_text in enumerate(pages):
            section_heading = _detect_section_heading(page_text)
            step = 500
            for i in range(0, len(page_text), step):
                chunk_text = page_text[i : i + 600].strip()
                if not chunk_text:
                    continue
                chunks.append(
                    {
                        "text": chunk_text,
                        "metadata": {
                            "user_id": int(user_id),
                            "filename": filename,
                            "doc_type": norm_type,
                            "page": page_num + 1,
                            "section_heading": section_heading,
                        },
                    }
                )

    return chunks


def ingest_document(
    file_path: str, filename: str, doc_type: str, user_id: int, doc_id: int
) -> int:
    chunks = extract_chunks_with_metadata(file_path, filename, doc_type, user_id)
    if not chunks:
        return 0

    collection = get_materials_collection()
    ids = [f"u{user_id}_d{doc_id}_c{idx}" for idx in range(len(chunks))]
    documents = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(chunks)
