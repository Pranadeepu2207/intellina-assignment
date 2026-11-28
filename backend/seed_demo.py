import os
import json
import hashlib
from sqlalchemy.orm import Session

from backend.database import (
    SessionLocal,
    UPLOAD_DIR,
    User,
    Document,
    Topic,
    QuizAttempt,
    RevisionPlan,
    init_db,
)
from backend.ingestion import ingest_document


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


SAMPLE_SYLLABUS = """Course Syllabus: Introductory Cell Biology & Thermodynamics

1. Thermodynamics
- First Law of Thermodynamics and energy conservation
- Enthalpy, entropy, and Gibbs free energy
- Adiabatic and isothermal processes

2. Cellular Respiration
- Glycolysis in the cytoplasm
- Citric acid cycle (Krebs cycle)
- Oxidative phosphorylation and electron transport chain

3. Photosynthesis
- Light-dependent reactions in thylakoid membranes
- Calvin cycle and carbon fixation
- Chlorophyll and photosystems I and II

4. Enzyme Kinetics
- Activation energy and transition states
- Michaelis-Menten kinetics (Km and Vmax)
- Competitive and non-competitive inhibition
"""

SAMPLE_NOTES = """Chapter 1: Thermodynamics in Biological Systems
The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another. In a closed system, the change in internal energy equals heat added minus work done by the system (dU = Q - W).
An adiabatic process is a thermodynamic process in which no heat is transferred into or out of the system (Q = 0). Therefore, in an adiabatic expansion, internal energy decreases as the system performs work.
An isothermal process occurs at constant temperature, meaning internal energy of an ideal gas remains constant (dU = 0) and heat added equals work performed.
Gibbs free energy (G = H - TS) determines reaction spontaneity. A negative delta G indicates an exergonic, spontaneous reaction.

Chapter 2: Cellular Respiration
Cellular respiration converts biochemical energy from nutrients into ATP. Glycolysis occurs in the cytoplasm and breaks one 6-carbon glucose molecule into two 3-carbon pyruvate molecules, yielding a net gain of 2 ATP and 2 NADH.
Pyruvate enters the mitochondrial matrix and is converted to acetyl-CoA before entering the Citric Acid Cycle (Krebs cycle), which generates NADH, FADH2, and GTP/ATP while releasing CO2.
Oxidative phosphorylation takes place across the inner mitochondrial membrane. The electron transport chain creates a proton gradient that drives ATP synthase to produce approximately 28-32 ATP per glucose.

Chapter 3: Photosynthesis
Photosynthesis consists of two main stages: light-dependent reactions and the Calvin cycle.
Light-dependent reactions occur in the thylakoid membranes of chloroplasts. Chlorophyll molecules in Photosystem II and Photosystem I absorb light energy to split water molecules (photolysis), releasing oxygen gas and generating ATP and NADPH.
The Calvin cycle occurs in the stroma and uses ATP and NADPH from the light reactions to fix carbon dioxide into glucose via the enzyme RuBisCO.

Chapter 4: Enzyme Kinetics
Enzymes are biological catalysts that lower the activation energy of a chemical reaction without being consumed or altering the overall Gibbs free energy change.
In Michaelis-Menten kinetics, Vmax is the maximum reaction velocity when all enzyme active sites are saturated with substrate. Km is the substrate concentration at which the reaction velocity is half of Vmax, reflecting enzyme-substrate affinity.
Competitive inhibitors bind directly to the active site, increasing apparent Km while leaving Vmax unchanged. Non-competitive inhibitors bind to an allosteric site, decreasing Vmax without changing Km.
"""

SAMPLE_PAST_PAPER = """Past Exam Questions (2023-2025)

Q1. State the First Law of Thermodynamics and explain what happens to internal energy during an adiabatic expansion where Q = 0.
Q2. Differentiate between an isothermal process and an adiabatic process in terms of heat transfer and temperature.
Q3. Where does glycolysis occur in the cell, and what is the net ATP and NADH yield per glucose molecule?
Q4. Describe the role of the proton gradient in oxidative phosphorylation across the inner mitochondrial membrane.
Q5. In photosynthesis, where do the light-dependent reactions occur and what are their primary products?
Q6. Explain how RuBisCO functions during carbon fixation in the Calvin cycle.
Q7. How does a competitive inhibitor affect Km and Vmax in Michaelis-Menten enzyme kinetics?
Q8. What is the difference between Photosystem II and Photosystem I in the thylakoid membrane?
Q9. Calculate or explain how Gibbs free energy (G = H - TS) predicts whether a reaction is spontaneous.
"""


def seed_demo_data(db: Session = None):
    close_db = False
    if db is None:
        init_db()
        db = SessionLocal()
        close_db = True

    try:
        demo_user = db.query(User).filter(User.email == "student@demo.com").first()
        if not demo_user:
            demo_user = User(
                email="student@demo.com",
                name="Alex Rivera",
                password_hash=hash_password("demo123"),
            )
            db.add(demo_user)
            db.commit()
            db.refresh(demo_user)

        # Only seed sample documents/topics/attempts if user has no documents yet
        existing_docs = db.query(Document).filter(Document.user_id == demo_user.id).count()
        if existing_docs == 0:
            files = [
                ("Biology_Thermodynamics_Syllabus.txt", "syllabus", SAMPLE_SYLLABUS),
                ("Course_Study_Notes.txt", "notes", SAMPLE_NOTES),
                ("Past_Exam_Papers_2023_2025.txt", "past_paper", SAMPLE_PAST_PAPER),
            ]
            for fname, dtype, content in files:
                fpath = os.path.join(UPLOAD_DIR, f"u{demo_user.id}_{fname}")
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)
                doc_row = Document(
                    user_id=demo_user.id,
                    filename=fname,
                    doc_type=dtype,
                    file_path=fpath,
                    chunk_count=0,
                )
                db.add(doc_row)
                db.commit()
                db.refresh(doc_row)

                chunk_count = ingest_document(fpath, fname, dtype, demo_user.id, doc_row.id)
                doc_row.chunk_count = chunk_count
                db.commit()

            # Seed Topics matching the syllabus & past paper frequencies
            seed_topics = [
                {
                    "name": "Thermodynamics",
                    "subtopics": [
                        "First Law of Thermodynamics and energy conservation",
                        "Enthalpy, entropy, and Gibbs free energy",
                        "Adiabatic and isothermal processes",
                    ],
                    "past_paper_frequency": 3,
                    "linked_questions": [
                        "Q1. State the First Law of Thermodynamics and explain what happens to internal energy during an adiabatic expansion where Q = 0.",
                        "Q2. Differentiate between an isothermal process and an adiabatic process in terms of heat transfer and temperature.",
                        "Q9. Calculate or explain how Gibbs free energy (G = H - TS) predicts whether a reaction is spontaneous.",
                    ],
                },
                {
                    "name": "Photosynthesis",
                    "subtopics": [
                        "Light-dependent reactions in thylakoid membranes",
                        "Calvin cycle and carbon fixation",
                        "Chlorophyll and photosystems I and II",
                    ],
                    "past_paper_frequency": 3,
                    "linked_questions": [
                        "Q5. In photosynthesis, where do the light-dependent reactions occur and what are their primary products?",
                        "Q6. Explain how RuBisCO functions during carbon fixation in the Calvin cycle.",
                        "Q8. What is the difference between Photosystem II and Photosystem I in the thylakoid membrane?",
                    ],
                },
                {
                    "name": "Cellular Respiration",
                    "subtopics": [
                        "Glycolysis in the cytoplasm",
                        "Citric acid cycle (Krebs cycle)",
                        "Oxidative phosphorylation and electron transport chain",
                    ],
                    "past_paper_frequency": 2,
                    "linked_questions": [
                        "Q3. Where does glycolysis occur in the cell, and what is the net ATP and NADH yield per glucose molecule?",
                        "Q4. Describe the role of the proton gradient in oxidative phosphorylation across the inner mitochondrial membrane.",
                    ],
                },
                {
                    "name": "Enzyme Kinetics",
                    "subtopics": [
                        "Activation energy and transition states",
                        "Michaelis-Menten kinetics (Km and Vmax)",
                        "Competitive and non-competitive inhibition",
                    ],
                    "past_paper_frequency": 1,
                    "linked_questions": [
                        "Q7. How does a competitive inhibitor affect Km and Vmax in Michaelis-Menten enzyme kinetics?"
                    ],
                },
            ]

            topic_objs = {}
            for t in seed_topics:
                t_row = Topic(
                    user_id=demo_user.id,
                    name=t["name"],
                    subtopics_json=json.dumps(t["subtopics"]),
                    past_paper_frequency=t["past_paper_frequency"],
                    linked_questions_json=json.dumps(t["linked_questions"]),
                )
                db.add(t_row)
                db.commit()
                db.refresh(t_row)
                topic_objs[t["name"]] = t_row

            # Seed initial quiz attempts so Progress Dashboard and Gap Report work immediately
            attempts_seed = [
                {
                    "topic_name": "Thermodynamics",
                    "attempt_number": 1,
                    "total_questions": 3,
                    "correct_answers": 1,
                    "accuracy_pct": 33.3,
                    "questions": [
                        {
                            "question": "What happens to internal energy during an adiabatic expansion (Q = 0)?",
                            "student_answer": "Internal energy remains constant",
                            "correct_answer": "Internal energy decreases as the system performs work",
                            "is_correct": False,
                            "citation": "Course_Study_Notes.txt, Page 1",
                        },
                        {
                            "question": "Which equation defines Gibbs free energy?",
                            "student_answer": "G = H - TS",
                            "correct_answer": "G = H - TS",
                            "is_correct": True,
                            "citation": "Course_Study_Notes.txt, Page 1",
                        },
                        {
                            "question": "In an isothermal process for an ideal gas, what is dU?",
                            "student_answer": "dU = Q",
                            "correct_answer": "dU = 0",
                            "is_correct": False,
                            "citation": "Course_Study_Notes.txt, Page 1",
                        },
                    ],
                },
                {
                    "topic_name": "Photosynthesis",
                    "attempt_number": 1,
                    "total_questions": 2,
                    "correct_answers": 1,
                    "accuracy_pct": 50.0,
                    "questions": [
                        {
                            "question": "Where do light-dependent reactions occur?",
                            "student_answer": "Stroma",
                            "correct_answer": "Thylakoid membranes of chloroplasts",
                            "is_correct": False,
                            "citation": "Course_Study_Notes.txt, Page 1",
                        },
                        {
                            "question": "Which enzyme fixes CO2 in the Calvin cycle?",
                            "student_answer": "RuBisCO",
                            "correct_answer": "RuBisCO",
                            "is_correct": True,
                            "citation": "Course_Study_Notes.txt, Page 1",
                        },
                    ],
                },
                {
                    "topic_name": "Cellular Respiration",
                    "attempt_number": 1,
                    "total_questions": 2,
                    "correct_answers": 2,
                    "accuracy_pct": 100.0,
                    "questions": [
                        {
                            "question": "Where does glycolysis occur?",
                            "student_answer": "Cytoplasm",
                            "correct_answer": "Cytoplasm",
                            "is_correct": True,
                            "citation": "Course_Study_Notes.txt, Page 1",
                        },
                        {
                            "question": "What drives ATP synthase in oxidative phosphorylation?",
                            "student_answer": "Proton gradient across the inner mitochondrial membrane",
                            "correct_answer": "Proton gradient across the inner mitochondrial membrane",
                            "is_correct": True,
                            "citation": "Course_Study_Notes.txt, Page 1",
                        },
                    ],
                },
            ]

            for a in attempts_seed:
                t_row = topic_objs.get(a["topic_name"])
                db.add(
                    QuizAttempt(
                        user_id=demo_user.id,
                        topic_id=t_row.id if t_row else None,
                        topic_name=a["topic_name"],
                        attempt_number=a["attempt_number"],
                        total_questions=a["total_questions"],
                        correct_answers=a["correct_answers"],
                        accuracy_pct=a["accuracy_pct"],
                        questions_json=json.dumps(a["questions"]),
                    )
                )
            db.commit()
    finally:
        if close_db:
            db.close()


if __name__ == "__main__":
    seed_demo_data()
    print("Demo user and sample data seeded successfully.")
