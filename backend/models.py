from typing import List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str = "Student"


class UserResponse(BaseModel):
    id: int
    email: str
    name: str


class LoginResponse(BaseModel):
    token: str
    user: UserResponse


class DocumentResponse(BaseModel):
    id: int
    filename: str
    doc_type: str
    chunk_count: int
    uploaded_at: str


class TopicItem(BaseModel):
    id: int
    name: str
    subtopics: List[str] = Field(default_factory=list)
    past_paper_frequency: int = 0
    linked_questions: List[str] = Field(default_factory=list)


class ExtractedTopicSchema(BaseModel):
    name: str
    subtopics: List[str] = Field(default_factory=list)


class SyllabusExtractionResponse(BaseModel):
    topics: List[ExtractedTopicSchema]


class QuizQuestion(BaseModel):
    id: str
    topic_id: Optional[int] = None
    topic_name: str
    question_type: str = "mcq"  # "mcq" or "short_answer"
    question: str
    options: List[str] = Field(default_factory=list)
    correct_answer: str
    explanation: str
    citation: str
    source_excerpt: str = ""


class GenerateQuizRequest(BaseModel):
    topic_ids: Optional[List[int]] = None
    questions_per_topic: int = 2


class QuizAnswerSubmission(BaseModel):
    question_id: str
    topic_id: Optional[int] = None
    topic_name: str
    question: str
    question_type: str = "mcq"
    options: List[str] = Field(default_factory=list)
    correct_answer: str
    student_answer: str
    citation: str
    source_excerpt: str = ""


class SubmitQuizRequest(BaseModel):
    answers: List[QuizAnswerSubmission]


class EvaluatedAnswer(BaseModel):
    question_id: str
    topic_name: str
    question: str
    student_answer: str
    correct_answer: str
    is_correct: bool
    explanation: str
    citation: str


class TopicGapItem(BaseModel):
    topic_id: int
    topic_name: str
    subtopics: List[str]
    past_paper_frequency: int
    correct: int
    total: int
    accuracy_pct: float
    status: str  # "Weak", "Medium", "Strong"
    badge_color: str  # "red", "yellow", "green"
    priority_score: float
    diagnostic_reason: str


class RevisionPlanRequest(BaseModel):
    days_available: int = Field(ge=1, le=90)
    hours_per_day: float = Field(ge=0.5, le=16.0)


class RevisionDayTask(BaseModel):
    topic_name: str
    status: str
    hours_allocated: float
    focus_areas: str
    citation_hint: str = ""


class RevisionDaySchedule(BaseModel):
    day: int
    total_hours: float
    tasks: List[RevisionDayTask]


class TopicChatRequest(BaseModel):
    topic_name: str
    question: str
