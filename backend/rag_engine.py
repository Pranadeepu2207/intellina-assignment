import os
import json
import re
from typing import List, Dict, Any, Optional

from dotenv import load_dotenv
from backend.ingestion import get_materials_collection

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

_genai_client = None
if GEMINI_API_KEY:
    try:
        from google import genai

        _genai_client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception:
        _genai_client = None


def is_llm_configured() -> bool:
    return _genai_client is not None


def _call_gemini(prompt: str, json_mode: bool = False) -> Optional[str]:
    if not GEMINI_API_KEY:
        return None
    if _genai_client is not None:
        try:
            from google.genai import types

            config = types.GenerateContentConfig(temperature=0.2)
            if json_mode:
                config = types.GenerateContentConfig(
                    temperature=0.2, response_mime_type="application/json"
                )
            response = _genai_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=config,
            )
            return response.text
        except Exception:
            pass

    # Standard-library REST fallback for environments without google-genai
    try:
        import urllib.request

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"

        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None


# ==============================================================================
# STAGE 1: RETRIEVAL ONLY (Deterministic Search - No LLM generation here)
# ==============================================================================
def retrieve_chunks_by_type(
    user_id: int, doc_type: str, query_text: Optional[str] = None, top_k: int = 20
) -> List[Dict[str, Any]]:
    collection = get_materials_collection()
    where_filter = {"$and": [{"user_id": int(user_id)}, {"doc_type": doc_type}]}

    if query_text:
        results = collection.query(
            query_texts=[query_text],
            n_results=top_k,
            where=where_filter,
        )
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
    else:
        results = collection.get(where=where_filter, limit=top_k)
        docs = results.get("documents", [])
        metas = results.get("metadatas", [])

    blocks = []
    for doc, meta in zip(docs, metas):
        blocks.append(
            {
                "content": doc,
                "filename": meta.get("filename", "Unknown"),
                "page": meta.get("page", 1),
                "section_heading": meta.get("section_heading", "General"),
                "citation": f"{meta.get('filename', 'Unknown')}, Page {meta.get('page', 1)}",
            }
        )
    return blocks


def retrieve_topic_context(
    topic_name: str, user_id: int, top_k: int = 4
) -> List[Dict[str, Any]]:
    """Stage A — Retrieval: Strictly filters by user_id and doc_type='notes'."""
    return retrieve_chunks_by_type(
        user_id=user_id, doc_type="notes", query_text=topic_name, top_k=top_k
    )


# ==============================================================================
# STAGE 2: GROUNDED GENERATION (Uses strictly the output of Stage 1)
# ==============================================================================
def build_grounded_quiz_prompt(topic_name: str, retrieved_blocks: List[Dict[str, Any]], count: int = 2) -> str:
    context_str = "\n\n".join(
        [f"[Source: {b['citation']}]\n{b['content']}" for b in retrieved_blocks]
    )
    return f"""You are a diagnostic exam generator. Create {count} multiple-choice questions on "{topic_name}".

STRICT RULES:
1. Base your questions ONLY on the Context provided below. Do not use outside knowledge.
2. Include the exact citation string (e.g., "{retrieved_blocks[0]['citation']}") for every question.
3. Return valid JSON as an array of objects with keys:
   "question", "options" (array of 4 strings), "correct_answer" (exact string matching one option), "explanation", "citation".

Context:
{context_str}
"""


def build_grounded_chat_prompt(
    topic_name: str, user_question: str, retrieved_blocks: List[Dict[str, Any]]
) -> str:
    context_str = "\n\n".join(
        [f"[Source: {b['citation']}]\n{b['content']}" for b in retrieved_blocks]
    )
    return f"""You are a strictly grounded study tutor explaining the topic "{topic_name}".

STRICT RULES:
1. Use ONLY the provided Context below. Do not use outside internet knowledge or memory.
2. If the answer is not in the provided Context, state clearly: "The uploaded study material does not cover this question."
3. Cite the exact filename and page number (e.g., [filename, Page X]) for every claim you make.

Context:
{context_str}

Student Question: {user_question}
"""


def generate_topic_explanation(
    topic_name: str, user_question: str, user_id: int
) -> Dict[str, Any]:
    # Stage 1: Retrieval
    retrieved_blocks = retrieve_topic_context(topic_name, user_id=user_id, top_k=4)
    if not retrieved_blocks:
        return {
            "answer": "No study material has been uploaded for this topic yet. Please upload notes or textbook chapters first.",
            "citations": [],
            "retrieved_excerpts": [],
        }

    # Stage 2: Grounded Generation
    prompt = build_grounded_chat_prompt(topic_name, user_question, retrieved_blocks)
    llm_answer = _call_gemini(prompt, json_mode=False)

    citations = list(dict.fromkeys([b["citation"] for b in retrieved_blocks]))

    if llm_answer:
        return {
            "answer": llm_answer.strip(),
            "citations": citations,
            "retrieved_excerpts": [
                {"citation": b["citation"], "content": b["content"]}
                for b in retrieved_blocks
            ],
        }

    # Deterministic grounded fallback when GEMINI_API_KEY is not configured
    q_words = set(re.findall(r"[a-z0-9]{3,}", user_question.lower()))
    scored_sentences = []
    for b in retrieved_blocks:
        sentences = re.split(r"(?<=[.!?])\s+", b["content"])
        for s in sentences:
            s_clean = s.strip()
            if len(s_clean) < 15:
                continue
            s_words = set(re.findall(r"[a-z0-9]{3,}", s_clean.lower()))
            overlap = len(q_words & s_words)
            scored_sentences.append((overlap, s_clean, b["citation"]))

    scored_sentences.sort(key=lambda x: x[0], reverse=True)
    top_sentences = scored_sentences[:3]

    if not top_sentences or (q_words and top_sentences[0][0] == 0):
        # Still check if topic_name is mentioned
        answer_lines = [
            f"Based strictly on your uploaded study material for {topic_name}:",
            "",
        ]
        for b in retrieved_blocks[:2]:
            snippet = b["content"][:280].strip()
            answer_lines.append(f"- {snippet} [Source: {b['citation']}]")
        answer_text = "\n".join(answer_lines)
    else:
        answer_lines = [f"From your uploaded material on {topic_name}:", ""]
        for _, sent, cit in top_sentences:
            answer_lines.append(f"- {sent} [Source: {cit}]")
        answer_text = "\n".join(answer_lines)

    return {
        "answer": answer_text,
        "citations": citations,
        "retrieved_excerpts": [
            {"citation": b["citation"], "content": b["content"]}
            for b in retrieved_blocks
        ],
    }


def extract_syllabus_topics_llm(syllabus_chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extracts hierarchical Topics and Subtopics from syllabus chunks."""
    if not syllabus_chunks:
        return []

    combined_text = "\n\n".join(
        [f"[{c['citation']}]\n{c['content']}" for c in syllabus_chunks[:15]]
    )
    prompt = f"""Extract a structured list of syllabus topics and their subtopics from the syllabus text below.
Return valid JSON as an array of objects, each with:
- "name": string (main topic name)
- "subtopics": array of strings (subtopics under this topic)

Syllabus Text:
{combined_text}
"""
    raw = _call_gemini(prompt, json_mode=True)
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and "topics" in parsed:
                parsed = parsed["topics"]
            if isinstance(parsed, list) and len(parsed) > 0:
                return [
                    {
                        "name": str(item.get("name", "Untitled Topic")).strip(),
                        "subtopics": [str(s).strip() for s in item.get("subtopics", []) if str(s).strip()],
                    }
                    for item in parsed
                    if item.get("name")
                ]
        except Exception:
            pass

    # Deterministic structured syllabus parser fallback
    topics: List[Dict[str, Any]] = []
    current_topic: Optional[Dict[str, Any]] = None
    seen_names = set()

    for chunk in syllabus_chunks:
        for line in chunk["content"].splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            # Match main topic headers like "1. Thermodynamics", "Unit 1: Cell Biology", "Topic 2 - ..."
            m_topic = re.match(
                r"^(?:(?:Unit|Module|Chapter|Topic)\s*\d+[:.\-\s]+|\d+\.\s+)(.+)$",
                stripped,
                re.I,
            )
            m_sub = re.match(r"^(?:[-*•]|\d+\.\d+|[a-z]\))\s+(.+)$", stripped)

            if m_topic and not re.match(r"^\d+\.\d+", stripped):
                name = m_topic.group(1).strip().rstrip(":")
                if name.lower() not in seen_names:
                    seen_names.add(name.lower())
                    current_topic = {"name": name, "subtopics": []}
                    topics.append(current_topic)
            elif m_sub and current_topic is not None:
                sub = m_sub.group(1).strip()
                if sub not in current_topic["subtopics"]:
                    current_topic["subtopics"].append(sub)
            elif ":" in stripped and len(stripped) < 90 and current_topic is None:
                name = stripped.split(":", 1)[0].strip()
                rest = stripped.split(":", 1)[1].strip()
                if name and name.lower() not in seen_names:
                    seen_names.add(name.lower())
                    subs = [s.strip() for s in rest.split(",") if s.strip()]
                    current_topic = {"name": name, "subtopics": subs}
                    topics.append(current_topic)

    return topics
