"""
Semantic Embedding Service (BGE-M3).

Turns the textual content of a flashcard into a dense semantic vector so that
two flashcards about related topics end up close to each other in vector space.

The model is loaded lazily (the first call downloads or reads it from disk) and
kept in memory for the lifetime of the process. Inference runs in a worker
thread so the asyncio event loop is never blocked by a long CPU-bound job.
"""

import asyncio
import hashlib
import os
import re
import threading
from typing import List, Optional, Sequence

import numpy as np

from ...core.config import settings


class EmbeddingUnavailableError(RuntimeError):
    """Raised when the BGE-M3 model cannot be loaded or executed."""


# --- Text cleaning ---------------------------------------------------------

_TAG_RE = re.compile(r"<[^>]+>")
_SOUND_RE = re.compile(r"\[sound:[^\]]*\]")
_SCRIPT_STYLE_RE = re.compile(r"<(script|style).*?>.*?</\1>", flags=re.DOTALL | re.IGNORECASE)
_BLOCK_RE = re.compile(r"<(br|p|div|li|tr)[^>]*>", flags=re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_ENTITY_MAP = {
    "&nbsp;": " ",
    "&amp;": "&",
    "&lt;": "<",
    "&gt;": ">",
    "&quot;": '"',
    "&#39;": "'",
}


def clean_text(raw: str) -> str:
    """
    Strip markup, media references and entities from a note field so that only
    the readable text contributes to the semantic meaning.
    """
    if not raw:
        return ""
    text = _SCRIPT_STYLE_RE.sub(" ", raw)
    text = _SOUND_RE.sub(" ", text)
    text = _BLOCK_RE.sub("\n", text)
    text = _TAG_RE.sub(" ", text)
    for entity, replacement in _ENTITY_MAP.items():
        text = text.replace(entity, replacement)
    text = _WS_RE.sub(" ", text)
    return text.strip()


def content_hash(text: str) -> str:
    """Stable hash of an embedded text, used to skip unchanged cards."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class EmbeddingService:
    """
    Singleton wrapper around FlagEmbedding's BGE-M3 model.
    """

    _instance: Optional["EmbeddingService"] = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self._model = None
        self._model_lock = threading.Lock()
        self._loaded = False
        self._device = "cpu"
        self._model_name = settings.EMBEDDING_MODEL_NAME

    @classmethod
    def instance(cls) -> "EmbeddingService":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    # --- Model loading ----------------------------------------------------

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def device(self) -> str:
        """The device the model actually runs on ("cuda" or "cpu")."""
        return self._device

    def _load_model(self):
        """Load the model once; raises EmbeddingUnavailableError on failure."""
        if self._loaded:
            return self._model
        with self._model_lock:
            if self._loaded:
                return self._model
            try:
                from FlagEmbedding import BGEM3FlagModel
            except ImportError as exc:  # pragma: no cover - dependency missing
                raise EmbeddingUnavailableError(
                    "FlagEmbedding chưa được cài đặt. Hãy cài "
                    "'FlagEmbedding>=1.3.4' vào requirements.txt của backend."
                ) from exc

            model_path = settings.EMBEDDING_MODEL_PATH
            use_path = bool(model_path) and os.path.isdir(model_path)

            # "auto" picks the GPU when one is usable and falls back to the
            # CPU otherwise, so the same setup works on both machines.
            devices = self._resolve_devices()

            last_error: Optional[Exception] = None
            for device in devices:
                try:
                    if use_path:
                        self._model = BGEM3FlagModel(
                            model_path,
                            use_fp16=False,
                            devices=device,
                        )
                    else:
                        # No local snapshot: fall back to the HuggingFace hub.
                        self._model = BGEM3FlagModel(
                            self._model_name,
                            use_fp16=False,
                            devices=device,
                        )
                    last_error = None
                    break
                except Exception as exc:  # pragma: no cover - environment dependent
                    last_error = exc
                    self._model = None

            if self._model is None:
                raise EmbeddingUnavailableError(
                    "Không thể tải mô hình embedding "
                    f"'{self._model_name}' (đường dẫn cục bộ: {model_path}). "
                    "Hãy tải mô hình về thư mục model cache hoặc kiểm tra kết nối mạng. "
                    f"Chi tiết: {last_error}"
                )

            self._loaded = True
            self._device = devices[0]
            return self._model

    @staticmethod
    def _resolve_devices() -> List[str]:
        """
        The devices to try, in order.

        With ``EMBEDDING_DEVICE=auto`` the GPU comes first - and the CPU
        stays in the list as a fallback, because a CUDA build of torch can
        still fail at runtime (out of memory, missing driver).
        """
        configured = (settings.EMBEDDING_DEVICE or "auto").lower()
        if configured not in ("auto", ""):
            return [configured]

        try:
            import torch

            if torch.cuda.is_available():
                return ["cuda", "cpu"]
        except Exception:  # pragma: no cover - torch not installed
            pass
        return ["cpu"]

    def is_available(self) -> bool:
        """True when the model can be loaded without raising."""
        try:
            self._load_model()
            return True
        except EmbeddingUnavailableError:
            return False

    # --- Encoding ---------------------------------------------------------

    def _encode_sync(self, texts: Sequence[str]) -> np.ndarray:
        model = self._load_model()
        # BGE-M3 returns a dict with the dense vectors under "dense_vecs".
        # The sparse and colbert parts are not needed here.
        result = model.encode(
            list(texts),
            batch_size=settings.EMBEDDING_BATCH_SIZE,
            max_length=settings.EMBEDDING_MAX_LENGTH,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False,
        )
        if isinstance(result, dict):
            vectors = result.get("dense_vecs")
        else:
            vectors = result
        if vectors is None:
            raise EmbeddingUnavailableError(
                "Mô hình embedding không trả về vector nào."
            )

        arr = np.asarray(vectors, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        return arr

    async def encode_texts(self, texts: Sequence[str]) -> np.ndarray:
        """
        Encode a batch of texts into L2-normalised float32 vectors.

        Runs the model inside a worker thread so the event loop stays free.
        """
        items = [t if t and t.strip() else " " for t in texts]
        if not items:
            return np.zeros((0, settings.EMBEDDING_DIM), dtype=np.float32)
        try:
            return await asyncio.to_thread(self._encode_sync, items)
        except EmbeddingUnavailableError:
            raise
        except Exception as exc:  # pragma: no cover - environment dependent
            raise EmbeddingUnavailableError(f"Lỗi khi sinh vector embedding: {exc}") from exc

    # --- Card text ---------------------------------------------------------

    @staticmethod
    def build_card_text(term: str, meaning: str, examples: Optional[List[str]] = None) -> str:
        """
        Compose the text that represents a flashcard semantically.

        Only the readable language content is used: markup, audio and image
        references are stripped so that decks relying on pictures do not
        pollute the knowledge graph with meaningless tokens.
        """
        parts: List[str] = []
        clean_term = clean_text(term)
        clean_meaning = clean_text(meaning)
        if clean_term:
            parts.append(clean_term)
        if clean_meaning and clean_meaning != clean_term:
            parts.append(clean_meaning)
        for example in examples or []:
            clean_example = clean_text(example)
            if clean_example and clean_example not in parts:
                parts.append(clean_example)
        return " | ".join(parts).strip()
