import json
import re
import uuid
import random
from typing import List, Dict, Any, Optional

from sqlalchemy.orm import Session

from backend.database import Topic, QuizAttempt
from backend.rag_engine import (
    retrieve_topic_context,
    build_grounded_quiz_prompt,
    _call_gemini,
)


def classify_topic_gap(correct: int, total: int, exam_frequency: int) -> Dict[str, Any]:
    """Exact classification & priority scoring from assignment specification."""
    accuracy = (correct / total) if total > 0 else 0.0

    if accuracy < 0.50:
        status = "Weak"
        color = "red"
    elif accuracy < 0.80:
        status = "Medium"
        color = "yellow"
    else:
        status = "Strong"
        color = "green"

    priority_score = round((1.0 - accuracy) * (1 + exam_frequency * 0.2), 2)

    return {
        "accuracy_pct": round(accuracy * 100, 1),
        "status": status,
        "badge_color": color,
        "priority_score": priority_score,
    }


def _fallback_mcq_from_blocks(
    topic_id: int,
    topic_name: str,
    retrieved_blocks: List[Dict[str, Any]],
    count: int = 2,
) -> List[Dict[str, Any]]:
    """Deterministic grounded MCQ generator when no LLM key is configured."""
    questions: List[Dict[str, Any]] = []
    candidate_sentences: List[Dict[str, str]] = []

    for block in retrieved_blocks:
        sents = re.split(r"(?<=[.!?])\s+", block["content"])
        for s in sents:
            s_clean = s.strip()
            if 35 <= len(s_clean) <= 220:
                candidate_sentences.append(
                    {
                        "sentence": s_clean,
                        "citation": block["citation"],
                        "excerpt": block["content"],
                    }
                )

    if not candidate_sentences and retrieved_blocks:
        for block in retrieved_blocks[:count]:
            candidate_sentences.append(
                {
                    "sentence": block["content"][:180].strip(),
                    "citation": block["citation"],
                    "excerpt": block["content"],
                }
            )

    generic_distractors = [
        f"It is unrelated to {topic_name} and occurs only in closed theoretical systems with zero energy exchange.",
        f"It reverses the primary mechanism of {topic_name} under standard laboratory conditions.",
        f"It applies exclusively when {topic_name} variables remain constant at absolute zero.",
        f"None of the principles in the uploaded notes support this behavior for {topic_name}.",
    ]

    for idx in range(min(count, len(candidate_sentences))):
        item = candidate_sentences[idx]
        correct_stmt = item["sentence"]

        # Pick distractors from other sentences if available, or modified statements
        other_sents = [
            c["sentence"]
            for j, c in enumerate(candidate_sentences)
            if j != idx and c["sentence"] != correct_stmt
        ]
        distractors = []
        for osent in other_sents[:2]:
            # Negate or alter slightly so it's clearly distinct
            distractors.append(f"Incorrect: {osent[:140]} (contradicts source)" if len(distractors) == 0 else osent)

        while len(distractors) < 3:
            distractors.append(generic_distractors[len(distractors) % len(generic_distractors)])

        options = [correct_stmt] + distractors[:3]
        rng = random.Random(f"{topic_name}_{idx}")
        rng.shuffle(options)

        questions.append(
            {
                "id": str(uuid.uuid4())[:8],
                "topic_id": topic_id,
                "topic_name": topic_name,
                "question_type": "mcq",
                "question": f'According to your uploaded study material on "{topic_name}", which statement is accurate?',
                "options": options,
                "correct_answer": correct_stmt,
                "explanation": f'The source states: "{correct_stmt}" ({item["citation"]}).',
                "citation": item["citation"],
                "source_excerpt": item["excerpt"],
            }
        )

    return questions


def generate_quiz_for_topics(
    topics: List[Topic], user_id: int, questions_per_topic: int = 2
) -> List[Dict[str, Any]]:
    all_questions: List[Dict[str, Any]] = []

    for topic in topics:
        # Stage 1: Retrieval ONLY
        retrieved_blocks = retrieve_topic_context(topic.name, user_id=user_id, top_k=4)
        if not retrieved_blocks:
            continue

        # Stage 2: Grounded Generation
        prompt = build_grounded_quiz_prompt(
            topic.name, retrieved_blocks, count=questions_per_topic
        )
        raw = _call_gemini(prompt, json_mode=True)
        parsed_questions = []

        if raw:
            try:
                data = json.loads(raw)
                if isinstance(data, dict) and "questions" in data:
                    data = data["questions"]
                if isinstance(data, list):
                    for q in data[:questions_per_topic]:
                        if q.get("question") and q.get("options") and q.get("correct_answer"):
                            parsed_questions.append(
                                {
                                    "id": str(uuid.uuid4())[:8],
                                    "topic_id": topic.id,
                                    "topic_name": topic.name,
                                    "question_type": "mcq",
                                    "question": str(q["question"]),
                                    "options": [str(o) for o in q["options"]],
                                    "correct_answer": str(q["correct_answer"]),
                                    "explanation": str(
                                        q.get("explanation", "Grounded in uploaded study material.")
                                    ),
                                    "citation": str(
                                        q.get("citation", retrieved_blocks[0]["citation"])
                                    ),
                                    "source_excerpt": retrieved_blocks[0]["content"],
                                }
                            )
            except Exception:
                parsed_questions = []

        if not parsed_questions:
            parsed_questions = _fallback_mcq_from_blocks(
                topic.id, topic.name, retrieved_blocks, count=questions_per_topic
            )

        all_questions.extend(parsed_questions)

    return all_questions


def evaluate_quiz_answers(answers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    evaluated: List[Dict[str, Any]] = []

    for ans in answers:
        student_ans = ans["student_answer"].strip()
        correct_ans = ans["correct_answer"].strip()
        is_correct = student_ans.lower() == correct_ans.lower()

        if ans.get("question_type") == "short_answer" and not is_correct:
            # Check key term overlap for short answers
            c_words = set(re.findall(r"[a-z0-9]{4,}", correct_ans.lower()))
            s_words = set(re.findall(r"[a-z0-9]{4,}", student_ans.lower()))
            if c_words and len(c_words & s_words) / len(c_words) >= 0.6:
                is_correct = True

        explanation = ""
        if ans.get("source_excerpt"):
            prompt = f"""Evaluate the student's answer strictly using the Source Excerpt.
Question: {ans['question']}
Correct Answer: {correct_ans}
Student Answer: {student_ans}
Source Citation: {ans['citation']}
Source Excerpt: {ans['source_excerpt']}

Write a concise 2-sentence explanation of why the student's answer is {'correct' if is_correct else 'incorrect'}, citing {ans['citation']}."""
            llm_exp = _call_gemini(prompt, json_mode=False)
            if llm_exp:
                explanation = llm_exp.strip()

        if not explanation:
            if is_correct:
                explanation = (
                    f"Correct. Your answer matches the source material ({ans['citation']}): "
                    f'"{correct_ans[:180]}"'
                )
            else:
                explanation = (
                    f"Incorrect. According to {ans['citation']}, the correct concept is: "
                    f'"{correct_ans[:180]}"'
                )

        evaluated.append(
            {
                "question_id": ans["question_id"],
                "topic_id": ans.get("topic_id"),
                "topic_name": ans["topic_name"],
                "question": ans["question"],
                "student_answer": student_ans,
                "correct_answer": correct_ans,
                "is_correct": is_correct,
                "explanation": explanation,
                "citation": ans["citation"],
            }
        )

    return evaluated


def _generate_diagnostic_reason(
    topic_name: str,
    correct: int,
    total: int,
    exam_frequency: int,
    missed_questions: List[Dict[str, Any]],
) -> str:
    if total == 0:
        if exam_frequency > 0:
            return (
                f"Not yet tested on {topic_name}. Appears {exam_frequency} time(s) in past papers, "
                "making it a high-priority blind spot."
            )
        return f"Not yet tested on {topic_name}. Take a diagnostic quiz to measure mastery."

    if missed_questions:
        missed_summary = "; ".join([m["question"][:90] for m in missed_questions[:2]])
        prompt = f"""Summarize the student's knowledge gap in one concise diagnostic sentence (max 25 words).
Topic: {topic_name}
Score: {correct}/{total}
Missed Questions: {missed_summary}"""
        llm_reason = _call_gemini(prompt, json_mode=False)
        if llm_reason:
            return llm_reason.strip()

        return (
            f"Missed {total - correct} of {total} questions on {topic_name}, "
            f'particularly around: "{missed_questions[0]["question"][:90]}".'
        )

    return f"Answered {correct} of {total} questions correctly on {topic_name}."


def compute_gap_report(user_id: int, db: Session) -> List[Dict[str, Any]]:
    topics = db.query(Topic).filter(Topic.user_id == user_id).all()
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.created_at.desc())
        .all()
    )

    # Use the most recent attempt per topic so retakes immediately update the Gap Report
    latest_by_topic: Dict[str, QuizAttempt] = {}
    for att in attempts:
        if att.topic_name not in latest_by_topic:
            latest_by_topic[att.topic_name] = att

    report: List[Dict[str, Any]] = []
    for topic in topics:
        att = latest_by_topic.get(topic.name)
        correct = att.correct_answers if att else 0
        total = att.total_questions if att else 0
        missed_questions: List[Dict[str, Any]] = []

        if att:
            try:
                q_list = json.loads(att.questions_json)
                missed_questions = [q for q in q_list if not q.get("is_correct", False)]
            except Exception:
                missed_questions = []

        classification = classify_topic_gap(correct, total, topic.past_paper_frequency)
        reason = _generate_diagnostic_reason(
            topic.name, correct, total, topic.past_paper_frequency, missed_questions
        )

        try:
            subtopics = json.loads(topic.subtopics_json)
        except Exception:
            subtopics = []

        report.append(
            {
                "topic_id": topic.id,
                "topic_name": topic.name,
                "subtopics": subtopics,
                "past_paper_frequency": topic.past_paper_frequency,
                "correct": correct,
                "total": total,
                "accuracy_pct": classification["accuracy_pct"],
                "status": classification["status"],
                "badge_color": classification["badge_color"],
                "priority_score": classification["priority_score"],
                "diagnostic_reason": reason,
            }
        )

    # Sort Weakest & highest priority first
    report.sort(key=lambda x: x["priority_score"], reverse=True)
    return report


def build_revision_plan(
    gap_items: List[Dict[str, Any]], days_available: int, hours_per_day: float
) -> Dict[str, Any]:
    """Generates a time-bound, priority-ordered daily revision schedule."""
    # Filter out Strong topics if there are Weak/Medium topics, or give Strong topics minimal review
    active_topics = [g for g in gap_items if g["status"] != "Strong"]
    if not active_topics:
        active_topics = gap_items[:3]

    # Sort by priority_score descending: Priority = (1 - Accuracy) * (1 + Exam_Weightage * 0.2)
    sorted_topics = sorted(active_topics, key=lambda x: x["priority_score"], reverse=True)

    total_budget_hours = round(days_available * hours_per_day, 1)

    if not sorted_topics:
        return {
            "days_available": days_available,
            "hours_per_day": hours_per_day,
            "total_hours": total_budget_hours,
            "prioritized_topics": [],
            "schedule": [],
        }

    # Try LLM-structured schedule first
    topics_summary = "\n".join(
        [
            f"- {t['topic_name']} (Status: {t['status']}, Accuracy: {t['accuracy_pct']}%, "
            f"Exam Frequency: {t['past_paper_frequency']}, Priority: {t['priority_score']}, "
            f"Gap: {t['diagnostic_reason']})"
            for t in sorted_topics
        ]
    )
    prompt = f"""Create a {days_available}-day revision schedule with {hours_per_day} hours per day.
Prioritize Weak and high-priority topics on earlier days.
Return valid JSON as an array of day objects:
[{{"day": 1, "total_hours": {hours_per_day}, "tasks": [{{"topic_name": "...", "status": "Weak|Medium|Strong", "hours_allocated": 1.0, "focus_areas": "...", "citation_hint": ""}}]}}]

Prioritized Topics:
{topics_summary}
"""
    raw = _call_gemini(prompt, json_mode=True)
    schedule: List[Dict[str, Any]] = []
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and "schedule" in parsed:
                parsed = parsed["schedule"]
            if isinstance(parsed, list) and len(parsed) > 0:
                schedule = parsed
        except Exception:
            schedule = []

    if not schedule:
        # Deterministic priority-weighted allocation across days
        total_priority = sum(max(t["priority_score"], 0.2) for t in sorted_topics)
        topic_allocations = []
        for t in sorted_topics:
            weight = max(t["priority_score"], 0.2) / total_priority
            alloc_hours = max(0.5, round(total_budget_hours * weight * 2) / 2)
            topic_allocations.append(
                {
                    "topic_name": t["topic_name"],
                    "status": t["status"],
                    "remaining_hours": alloc_hours,
                    "focus_areas": t["diagnostic_reason"],
                    "subtopics": t.get("subtopics", []),
                }
            )

        topic_idx = 0
        for day_num in range(1, days_available + 1):
            day_remaining = float(hours_per_day)
            day_tasks = []

            while day_remaining > 0.05 and topic_idx < len(topic_allocations):
                cur = topic_allocations[topic_idx]
                take = min(day_remaining, cur["remaining_hours"])
                take = round(take * 2) / 2
                if take <= 0:
                    topic_idx += 1
                    continue

                sub_hint = (
                    f" Review subtopics: {', '.join(cur['subtopics'][:3])}."
                    if cur["subtopics"]
                    else ""
                )
                day_tasks.append(
                    {
                        "topic_name": cur["topic_name"],
                        "status": cur["status"],
                        "hours_allocated": take,
                        "focus_areas": f"{cur['focus_areas']}{sub_hint}",
                        "citation_hint": "Review flagged citations in notes",
                    }
                )
                cur["remaining_hours"] = round(cur["remaining_hours"] - take, 2)
                day_remaining = round(day_remaining - take, 2)
                if cur["remaining_hours"] <= 0.05:
                    topic_idx += 1

            # If budget remains after covering all weak/medium topics, add practice/re-test block
            if day_remaining >= 0.5:
                top_weak = sorted_topics[0]
                day_tasks.append(
                    {
                        "topic_name": top_weak["topic_name"],
                        "status": top_weak["status"],
                        "hours_allocated": round(day_remaining, 1),
                        "focus_areas": "Practice past-paper questions and retake diagnostic quiz to verify improvement.",
                        "citation_hint": "Past Papers & Diagnostic Quiz",
                    }
                )

            schedule.append(
                {
                    "day": day_num,
                    "total_hours": round(sum(t["hours_allocated"] for t in day_tasks), 1),
                    "tasks": day_tasks,
                }
            )

    return {
        "days_available": days_available,
        "hours_per_day": hours_per_day,
        "total_hours": total_budget_hours,
        "prioritized_topics": sorted_topics,
        "schedule": schedule,
    }
