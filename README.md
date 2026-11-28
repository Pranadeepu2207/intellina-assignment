# GapFinder AI

GapFinder AI is a diagnostic study assistant built to help students figure out what they actually need to revise before an exam. Instead of waiting for a student to ask questions in a chat box, the app ingests their syllabus, study notes, and past exam papers, tests their understanding with source-grounded quizzes, pinpoints weak topics, and builds a prioritized revision schedule that updates as they improve.

## How It Works

1. **Upload Study Materials**: Upload PDF or text files categorized as Syllabus, Study Material (notes/textbooks), or Past Papers. Documents are split into overlapping chunks with filename and page number metadata and indexed for vector search.
2. **Syllabus Topic Map & Exam Weightage**: Extracts topics and subtopics from the syllabus and matches past-paper questions to each topic using vector similarity to measure how often each topic appears in exams.
3. **Diagnostic Quiz**: Generates multiple-choice questions strictly from the uploaded study notes. Every question carries a source citation (filename and page number) and provides an explanation after submission.
4. **Gap Report**: Classifies every topic into **Weak** (below 50% accuracy), **Medium** (50% to 79%), or **Strong** (80% and above), with a short diagnostic reason explaining what was missed.
5. **Adaptive Revision Plan**: Takes your available days and daily study hours, then orders topics by `Priority = (1 - Accuracy) * (1 + Exam_Weightage * 0.2)`. Retaking a quiz and improving your score automatically shrinks or removes mastered topics when you recalculate the plan.
6. **Explain This Topic (Grounded Chat)**: A sidebar tutor that answers follow-up questions using only retrieved chunks from your uploaded notes, with citations.
7. **Progress Dashboard**: Tracks your quiz accuracy across attempts per topic.

## RAG Architecture

Retrieval and generation are kept strictly separate across all AI features:

- **Stage 1 (Retrieval)**: Queries the vector store using the target topic name, filtering strictly by `user_id` and `doc_type="notes"`. Returns only the top matching chunks along with their filename and page metadata.
- **Stage 2 (Generation)**: Passes only those retrieved chunks to the LLM prompt (Gemini API when `GEMINI_API_KEY` is configured in `.env`, or a deterministic grounded extractive fallback when no key is set) with instructions to answer strictly from the provided context and cite exact sources.

## Tech Stack

- **Frontend**: React, Vite, Tailwind CSS, Lucide Icons
- **Backend**: FastAPI, Uvicorn, SQLAlchemy, SQLite, pypdf
- **AI & Vector Search**: Google Gemini API (`GEMINI_API_KEY`), local vector store / ChromaDB

## Getting Started

### 1. Configure Environment Variables

Create or edit `.env` in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

If you leave `GEMINI_API_KEY` blank, the app runs in deterministic grounded extractive mode using your uploaded files.

### 2. Set Up and Start the Backend

```powershell
python -m venv .venv
.\.venv\bin\python.exe -m pip install -r requirements.txt
.\.venv\bin\python.exe -m uvicorn backend.main:app --reload --port 8000
```

On first startup, the backend initializes `storage/study_app.db` and seeds sample course data.

### 3. Start the Frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser and create an account (or sign in) to get started.
