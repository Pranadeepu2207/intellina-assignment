import os
import re
import json
import uuid
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.database import (
    init_db,
    get_db,
    UPLOAD_DIR,
    User,
    UserSession,
    Document,
    Topic,
    QuizAttempt,
    RevisionPlan,
)
from backend.models import (
    LoginRequest,
    RegisterRequest,
    LoginResponse,
    UserResponse,
    DocumentResponse,
    TopicItem,
    GenerateQuizRequest,
    SubmitQuizRequest,
    RevisionPlanRequest,
    TopicChatRequest,
)
from backend.ingestion import ingest_document, normalize_doc_type, get_materials_collection
from backend.rag_engine import (
    retrieve_chunks_by_type,
    extract_syllabus_topics_llm,
    generate_topic_explanation,
    is_llm_configured,
)
from backend.diagnostic import (
    generate_quiz_for_topics,
    evaluate_quiz_answers,
    compute_gap_report,
    build_revision_plan,
)
from backend.seed_demo import seed_demo_data, hash_password

app = FastAPI(title="GapFinder AI - Diagnostic Study Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()
    seed_demo_data()


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization token")
    token = authorization.split(" ", 1)[1].strip()
    session = db.query(UserSession).filter(UserSession.token == token).first()
    if not session:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    user = db.query(User).filter(User.id == session.user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


# ==============================================================================
# AUTHENTICATION
# ==============================================================================
@app.post("/api/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or user.password_hash != hash_password(payload.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = str(uuid.uuid4())
    db.add(UserSession(user_id=user.id, token=token))
    db.commit()

    return LoginResponse(
        token=token,
        user=UserResponse(id=user.id, email=user.email, name=user.name),
    )


@app.post("/api/auth/register", response_model=LoginResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=email,
        name=payload.name.strip() or "Student",
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = str(uuid.uuid4())
    db.add(UserSession(user_id=user.id, token=token))
    db.commit()

    return LoginResponse(
        token=token,
        user=UserResponse(id=user.id, email=user.email, name=user.name),
    )


@app.get("/api/auth/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return UserResponse(id=user.id, email=user.email, name=user.name)


# ==============================================================================
# DOCUMENT UPLOAD & INGESTION
# ==============================================================================
@app.post("/api/documents/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    doc_type: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in [".pdf", ".txt"]:
        raise HTTPException(status_code=400, detail="Only PDF and TXT files are supported")

    norm_type = normalize_doc_type(doc_type)
    safe_name = os.path.basename(file.filename or "upload.txt")
    dest_path = os.path.join(UPLOAD_DIR, f"u{user.id}_{uuid.uuid4().hex[:6]}_{safe_name}")

    content = await file.read()
    with open(dest_path, "wb") as f:
        f.write(content)

    doc_row = Document(
        user_id=user.id,
        filename=safe_name,
        doc_type=norm_type,
        file_path=dest_path,
        chunk_count=0,
    )
    db.add(doc_row)
    db.commit()
    db.refresh(doc_row)

    chunk_count = ingest_document(dest_path, safe_name, norm_type, user.id, doc_row.id)
    doc_row.chunk_count = chunk_count
    db.commit()
    db.refresh(doc_row)

    return DocumentResponse(
        id=doc_row.id,
        filename=doc_row.filename,
        doc_type=doc_row.doc_type,
        chunk_count=doc_row.chunk_count,
        uploaded_at=doc_row.uploaded_at.isoformat(),
    )


@app.get("/api/documents", response_model=List[DocumentResponse])
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    docs = (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.uploaded_at.desc())
        .all()
    )
    return [
        DocumentResponse(
            id=d.id,
            filename=d.filename,
            doc_type=d.doc_type,
            chunk_count=d.chunk_count,
            uploaded_at=d.uploaded_at.isoformat(),
        )
        for d in docs
    ]


@app.delete("/api/documents/{doc_id}")
def delete_document(
    doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    doc = (
        db.query(Document)
        .filter(Document.id == doc_id, Document.user_id == user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except OSError:
            pass

    # Remove chunks from ChromaDB
    try:
        col = get_materials_collection()
        existing = col.get(where={"$and": [{"user_id": user.id}, {"filename": doc.filename}]})
        if existing and existing.get("ids"):
            col.delete(ids=existing["ids"])
    except Exception:
        pass

    db.delete(doc)
    db.commit()
    return {"deleted": True, "id": doc_id}


# ==============================================================================
# TOPIC MAP & PAST PAPER WEIGHTAGE
# ==============================================================================
def _extract_questions_from_chunks(past_chunks: List[dict]) -> List[str]:
    questions = []
    seen = set()
    for chunk in past_chunks:
        for line in chunk["content"].splitlines():
            s = line.strip()
            if not s:
                continue
            if re.match(r"^(?:Q\d+[\.:)]|\d+[\.:)])\s+.+", s, re.I) or s.endswith("?"):
                if s not in seen and len(s) > 12:
                    seen.add(s)
                    questions.append(s)
    return questions


@app.post("/api/topics/generate", response_model=List[TopicItem])
def generate_topic_map(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    syllabus_chunks = retrieve_chunks_by_type(user.id, "syllabus", top_k=30)
    if not syllabus_chunks:
        raise HTTPException(
            status_code=400,
            detail="No syllabus uploaded yet. Please upload a Syllabus file first.",
        )

    extracted_topics = extract_syllabus_topics_llm(syllabus_chunks)
    if not extracted_topics:
        raise HTTPException(
            status_code=400,
            detail="Could not extract topics from the uploaded syllabus.",
        )

    # Clear existing topics for user and rebuild map
    db.query(Topic).filter(Topic.user_id == user.id).delete()
    db.commit()

    topic_records = []
    for t in extracted_topics:
        t_row = Topic(
            user_id=user.id,
            name=t["name"],
            subtopics_json=json.dumps(t.get("subtopics", [])),
            past_paper_frequency=0,
            linked_questions_json="[]",
        )
        db.add(t_row)
        db.commit()
        db.refresh(t_row)
        topic_records.append(t_row)

    # Match Past Paper questions to closest syllabus topic using vector similarity
    past_chunks = retrieve_chunks_by_type(user.id, "past_paper", top_k=40)
    questions = _extract_questions_from_chunks(past_chunks)

    if questions and topic_records:
        # Score each question against each topic using ChromaDB embedding function
        col = get_materials_collection()
        embed_fn = col._embedding_function
        topic_texts = [
            f"{tr.name} {' '.join(json.loads(tr.subtopics_json))}" for tr in topic_records
        ]
        topic_vecs = embed_fn(topic_texts)
        q_vecs = embed_fn(questions)

        linked_map = {tr.id: [] for tr in topic_records}
        for q_text, q_vec in zip(questions, q_vecs):
            best_idx = 0
            best_sim = -1.0
            for idx, t_vec in enumerate(topic_vecs):
                sim = sum(a * b for a, b in zip(q_vec, t_vec))
                if sim > best_sim:
                    best_sim = sim
                    best_idx = idx
            best_topic = topic_records[best_idx]
            linked_map[best_topic.id].append(q_text)

        for tr in topic_records:
            qs = linked_map[tr.id]
            tr.past_paper_frequency = len(qs)
            tr.linked_questions_json = json.dumps(qs)
        db.commit()

    return [
        TopicItem(
            id=tr.id,
            name=tr.name,
            subtopics=json.loads(tr.subtopics_json),
            past_paper_frequency=tr.past_paper_frequency,
            linked_questions=json.loads(tr.linked_questions_json),
        )
        for tr in topic_records
    ]


@app.get("/api/topics", response_model=List[TopicItem])
def get_topics(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    topics = (
        db.query(Topic)
        .filter(Topic.user_id == user.id)
        .order_by(Topic.past_paper_frequency.desc(), Topic.id.asc())
        .all()
    )
    return [
        TopicItem(
            id=t.id,
            name=t.name,
            subtopics=json.loads(t.subtopics_json),
            past_paper_frequency=t.past_paper_frequency,
            linked_questions=json.loads(t.linked_questions_json),
        )
        for t in topics
    ]


# ==============================================================================
# DIAGNOSTIC QUIZ & EVALUATION
# ==============================================================================
@app.post("/api/quiz/generate")
def generate_quiz(
    payload: GenerateQuizRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Topic).filter(Topic.user_id == user.id)
    if payload.topic_ids:
        query = query.filter(Topic.id.in_(payload.topic_ids))
    topics = query.all()

    if not topics:
        raise HTTPException(
            status_code=400,
            detail="No topics found. Please upload a syllabus and generate the topic map first.",
        )

    questions = generate_quiz_for_topics(
        topics, user_id=user.id, questions_per_topic=payload.questions_per_topic
    )
    if not questions:
        raise HTTPException(
            status_code=400,
            detail="No study material chunks found to ground quiz questions. Please upload Study Material / Notes.",
        )

    return {"questions": questions}


@app.post("/api/quiz/submit")
def submit_quiz(
    payload: SubmitQuizRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.answers:
        raise HTTPException(status_code=400, detail="No answers submitted")

    evaluated = evaluate_quiz_answers(
        [a.model_dump() if hasattr(a, "model_dump") else a.dict() for a in payload.answers]
    )

    # Group evaluated answers by topic and save QuizAttempt records
    by_topic = {}
    for item in evaluated:
        tname = item["topic_name"]
        by_topic.setdefault(tname, []).append(item)

    saved_attempts = []
    for tname, items in by_topic.items():
        prev_count = (
            db.query(QuizAttempt)
            .filter(QuizAttempt.user_id == user.id, QuizAttempt.topic_name == tname)
            .count()
        )
        correct_cnt = sum(1 for i in items if i["is_correct"])
        total_cnt = len(items)
        acc_pct = round((correct_cnt / total_cnt) * 100, 1) if total_cnt > 0 else 0.0
        topic_id = items[0].get("topic_id")

        attempt = QuizAttempt(
            user_id=user.id,
            topic_id=topic_id,
            topic_name=tname,
            attempt_number=prev_count + 1,
            total_questions=total_cnt,
            correct_answers=correct_cnt,
            accuracy_pct=acc_pct,
            questions_json=json.dumps(items),
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
        saved_attempts.append(
            {
                "topic_name": tname,
                "attempt_number": attempt.attempt_number,
                "correct_answers": correct_cnt,
                "total_questions": total_cnt,
                "accuracy_pct": acc_pct,
            }
        )

    total_correct = sum(1 for e in evaluated if e["is_correct"])
    return {
        "total_questions": len(evaluated),
        "total_correct": total_correct,
        "overall_accuracy_pct": round((total_correct / len(evaluated)) * 100, 1),
        "evaluated_answers": evaluated,
        "topic_attempts": saved_attempts,
    }


@app.get("/api/quiz/attempts")
def get_quiz_attempts(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.created_at.asc())
        .all()
    )
    return [
        {
            "id": a.id,
            "topic_id": a.topic_id,
            "topic_name": a.topic_name,
            "attempt_number": a.attempt_number,
            "total_questions": a.total_questions,
            "correct_answers": a.correct_answers,
            "accuracy_pct": a.accuracy_pct,
            "created_at": a.created_at.isoformat(),
        }
        for a in attempts
    ]


# ==============================================================================
# GAP REPORT (MAIN OUTPUT) & ADAPTIVE REVISION PLAN
# ==============================================================================
@app.get("/api/gap-report")
def get_gap_report(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    report = compute_gap_report(user.id, db)
    weak_count = sum(1 for r in report if r["status"] == "Weak")
    medium_count = sum(1 for r in report if r["status"] == "Medium")
    strong_count = sum(1 for r in report if r["status"] == "Strong")
    return {
        "summary": {
            "total_topics": len(report),
            "weak": weak_count,
            "medium": medium_count,
            "strong": strong_count,
        },
        "topics": report,
    }


@app.post("/api/revision-plan/generate")
def generate_revision_plan(
    payload: RevisionPlanRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    gap_items = compute_gap_report(user.id, db)
    if not gap_items:
        raise HTTPException(
            status_code=400,
            detail="No topics available to build a revision plan. Upload materials and generate topics first.",
        )

    plan_data = build_revision_plan(
        gap_items,
        days_available=payload.days_available,
        hours_per_day=payload.hours_per_day,
    )

    plan_row = RevisionPlan(
        user_id=user.id,
        days_available=payload.days_available,
        hours_per_day=payload.hours_per_day,
        plan_json=json.dumps(plan_data),
    )
    db.add(plan_row)
    db.commit()
    db.refresh(plan_row)

    return plan_data


@app.get("/api/revision-plan/latest")
def get_latest_revision_plan(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    plan = (
        db.query(RevisionPlan)
        .filter(RevisionPlan.user_id == user.id)
        .order_by(RevisionPlan.created_at.desc())
        .first()
    )
    if not plan:
        return None
    return json.loads(plan.plan_json)


# ==============================================================================
# GROUNDED "EXPLAIN THIS TOPIC" CHAT & RAG ARCHITECTURE INFO
# ==============================================================================
@app.post("/api/chat/explain")
def explain_topic(
    payload: TopicChatRequest, user: User = Depends(get_current_user)
):
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    return generate_topic_explanation(
        topic_name=payload.topic_name,
        user_question=payload.question,
        user_id=user.id,
    )


@app.get("/api/rag/architecture")
def get_rag_architecture():
    return {
        "llm_configured": is_llm_configured(),
        "stage_a_retrieval": {
            "name": "Stage A: Retrieval (Deterministic Vector Search)",
            "description": "Queries ChromaDB using the target topic name, filtering strictly by user_id and doc_type='notes'. Returns only the top 3-5 matching chunks with filename and page_number metadata. Zero LLM generation happens here.",
        },
        "stage_b_generation": {
            "name": "Stage B: Generation (Constrained Synthesis)",
            "description": "Receives ONLY the retrieved chunks from Stage A. Prompt enforces: 'Use ONLY the provided context. Cite exact filename and page_number.' Used across Quiz Generation, Answer Evaluation, Gap Diagnosis, Revision Planning, and Explain-This-Topic Chat.",
        },
    }
