"""
Card, Study, Game, and Import/Export Pydantic Schemas.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class QuizOption(BaseModel):
    key: str  # "A", "B", "C", "D"
    label: str
    image_url: Optional[str] = None


# --- Card Schemas ---
class CardRenderedView(BaseModel):
    front_html: str
    back_html: str
    css: str


class CleanCardView(BaseModel):
    term: str
    phonetic: Optional[str] = ""
    meaning: str
    examples: List[str] = []
    audio_url: Optional[str] = None
    image_url: Optional[str] = None
    level_tag: Optional[str] = ""
    notes: Optional[str] = ""
    card_format: str = "standard"  # "standard" | "mcq"
    mcq_options: List[QuizOption] = []
    mcq_correct_key: Optional[str] = None
    mcq_explanation: Optional[str] = ""
    extra_fields: List[Dict[str, str]] = []


class CardDetailResponse(BaseModel):
    id: int
    deck_id: int
    deck_name: str
    note_id: int
    ord: int
    type: int
    queue: int
    due: int
    ivl: int
    factor: int
    reps: int
    lapses: int
    fields: Dict[str, str]
    tags: List[str]
    rendered: CardRenderedView
    clean_data: Optional[CleanCardView] = None
    next_intervals: Dict[str, str]
    ai_reason: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


# --- Study Schemas ---
class StudyQueueResponse(BaseModel):
    card: Optional[CardDetailResponse] = None
    remaining_counts: Dict[str, int] = {"new": 0, "learning": 0, "due": 0}
    raw_new_available: int = 0
    filter_mode: str = "all"


class CardAnswerRequest(BaseModel):
    card_id: int
    rating: int = Field(..., ge=1, le=4)  # 1=Again, 2=Hard, 3=Good, 4=Easy
    time_taken_ms: int = Field(0, ge=0)


class CardAnswerResponse(BaseModel):
    card_id: int
    rating: int
    new_interval: int
    due: int
    xp_awarded: int
    streak_days: int


class CustomIncreaseRequest(BaseModel):
    deck_id: Optional[int] = None
    amount: int = Field(10, ge=1, le=500)


class CustomIncreaseResponse(BaseModel):
    success: bool
    added_cards: int
    remaining_new: int


# --- Game Schemas ---
class QuizQuestion(BaseModel):
    question_id: str
    card_id: int
    prompt: str
    context_hint: Optional[str] = ""
    image_url: Optional[str] = None
    direction: str = "front_to_back"
    options: List[QuizOption]
    is_native_mcq: bool = False
    ai_distractors_used: bool = False


class StartGameRequest(BaseModel):
    deck_id: Optional[int] = None
    total_questions: int = Field(10, ge=1, le=50)
    srs_sync: bool = True
    mode: str = Field("classic", pattern="^(classic|speed_blitz|survival|lapsed_only)$")
    direction: str = Field("front_to_back", pattern="^(front_to_back|back_to_front|custom)$")
    question_field: Optional[str] = None
    answer_field: Optional[str] = None
    hint_field: Optional[str] = None
    smart_distractors: bool = True


class StartGameResponse(BaseModel):
    session_id: str
    deck_id: int
    total_questions: int
    questions: List[QuizQuestion]
    ai_distractors_used: bool = False


class SubmitGameAnswerRequest(BaseModel):
    session_id: str
    card_id: int
    selected_key: str
    response_time_ms: int = 0


class SubmitGameAnswerResponse(BaseModel):
    is_correct: bool
    correct_key: str
    points_earned: int
    xp_gained: int = 0
    combo_xp: int = 0
    current_combo: int
    explanation: str
    xp_breakdown: Optional[str] = None
    srs_updated: bool
    srs_grade: str


class FinishGameRequest(BaseModel):
    session_id: str


class FinishGameResponse(BaseModel):
    session_id: str
    score: int
    xp_earned: int
    total_questions: int
    correct_count: int
    accuracy_percent: float
    duration_seconds: int
    srs_sync: bool = True


# --- Import Schemas ---
class ImportJobStatusResponse(BaseModel):
    job_id: str
    status: str  # "processing", "completed", "failed"
    progress_percent: int
    total_cards: int
    imported_cards: int
    imported_decks: int
    imported_notetypes: int
    error_message: Optional[str] = None
