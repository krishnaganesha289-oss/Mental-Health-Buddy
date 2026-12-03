"""Transparent emotion-signal analysis for conversational text.

The default backend is a deterministic, dependency-free lexicon. When the
optional Hugging Face dependencies are installed, a pretrained emotion
classifier can be used instead. Both paths return a *text-based estimate* of
emotional tone, never a diagnosis or a claim about a person's mental state.
"""

from __future__ import annotations

import importlib.util
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable, Iterable, Mapping, Sequence

EMOTION_LABELS: tuple[str, ...] = (
    "happiness",
    "sadness",
    "anxiety",
    "stress",
    "anger",
    "frustration",
    "loneliness",
    "fear",
    "neutrality",
)
ALL_EMOTIONS: tuple[str, ...] = (*EMOTION_LABELS, "mixed")

DISCLAIMER = (
    "This is a text-based estimate of emotional tone, not a psychological "
    "assessment or diagnosis."
)

DEFAULT_MODEL = "j-hartmann/emotion-english-distilroberta-base"

# Weighted language cues. Multi-word phrases are matched as whole phrases.
_LEXICON: dict[str, tuple[tuple[str, float], ...]] = {
    "happiness": (
        ("happy", 1.0),
        ("happiness", 1.0),
        ("joy", 1.0),
        ("joyful", 1.0),
        ("grateful", 1.0),
        ("gratitude", 0.9),
        ("excited", 0.9),
        ("proud", 0.9),
        ("hopeful", 0.9),
        ("wonderful", 1.0),
        ("great", 0.7),
        ("good", 0.5),
        ("content", 0.7),
        ("peaceful", 0.7),
        ("calm", 0.6),
        ("love", 0.8),
        ("smiling", 0.8),
    ),
    "sadness": (
        ("sad", 1.1),
        ("unhappy", 1.1),
        ("down", 0.7),
        ("feeling low", 0.9),
        ("miserable", 1.2),
        ("heartbroken", 1.2),
        ("crying", 1.0),
        ("tearful", 1.0),
        ("grief", 1.1),
        ("grieving", 1.1),
        ("hopeless", 1.1),
        ("empty", 0.8),
        ("numb", 0.8),
        ("worthless", 1.0),
        ("lost", 0.6),
    ),
    "anxiety": (
        ("anxious", 1.1),
        ("anxiety", 1.1),
        ("worried", 1.0),
        ("worry", 0.9),
        ("nervous", 1.0),
        ("panic", 1.1),
        ("panicking", 1.1),
        ("uneasy", 0.9),
        ("racing thoughts", 1.1),
        ("thoughts keep racing", 1.2),
        ("overthinking", 1.0),
        ("on edge", 1.0),
        ("dread", 0.9),
        ("restless", 0.8),
    ),
    "stress": (
        ("stressed", 1.1),
        ("stress", 1.0),
        ("overwhelmed", 1.2),
        ("overwhelming", 1.1),
        ("pressure", 0.9),
        ("burnout", 1.1),
        ("burnt out", 1.1),
        ("too much", 0.8),
        ("workload", 0.9),
        ("deadline", 0.8),
        ("exhausted", 0.8),
        ("drained", 0.9),
        ("can't cope", 1.2),
        ("cannot cope", 1.2),
    ),
    "anger": (
        ("angry", 1.2),
        ("anger", 1.1),
        ("furious", 1.2),
        ("rage", 1.2),
        ("mad", 0.8),
        ("resentful", 1.0),
        ("hate", 0.8),
    ),
    "frustration": (
        ("frustrated", 1.2),
        ("frustration", 1.1),
        ("frustrating", 1.0),
        ("stuck", 1.0),
        ("annoyed", 1.0),
        ("irritated", 0.9),
        ("fed up", 1.1),
        ("nothing works", 1.1),
        ("nothing is working", 1.2),
        ("blocked", 0.7),
    ),
    "loneliness": (
        ("lonely", 1.2),
        ("loneliness", 1.2),
        ("alone", 0.9),
        ("isolated", 1.1),
        ("no one", 0.8),
        ("nobody", 0.8),
        ("disconnected", 0.9),
        ("left out", 1.0),
        ("abandoned", 1.0),
    ),
    "fear": (
        ("afraid", 1.1),
        ("scared", 1.1),
        ("terrified", 1.2),
        ("frightened", 1.1),
        ("fearful", 1.1),
        ("unsafe", 1.2),
        ("threatened", 1.1),
        ("panicked", 1.0),
    ),
    "neutrality": (
        ("neutral", 1.0),
        ("okay", 0.7),
        ("fine", 0.7),
        ("alright", 0.7),
        ("normal", 0.7),
        ("nothing much", 0.9),
        ("same as usual", 0.9),
        ("average", 0.7),
        ("so-so", 0.8),
    ),
}

_NEGATIONS = {
    "not",
    "no",
    "never",
    "hardly",
    "barely",
    "cannot",
    "can't",
    "cant",
    "don't",
    "dont",
    "didn't",
    "didnt",
    "isn't",
    "isnt",
    "wasn't",
    "wasnt",
    "aren't",
    "arent",
    "weren't",
    "werent",
    "n't",
}

# Hugging Face model labels → app taxonomy. A label may feed several signals.
_TRANSFORMER_MAP: dict[str, tuple[tuple[str, float], ...]] = {
    "joy": (("happiness", 1.0),),
    "happiness": (("happiness", 1.0),),
    "sadness": (("sadness", 1.0),),
    "fear": (("fear", 0.6), ("anxiety", 0.4)),
    "anxiety": (("anxiety", 1.0),),
    "anger": (("anger", 0.7), ("frustration", 0.3)),
    "disgust": (("frustration", 0.7), ("anger", 0.3)),
    "surprise": (("mixed", 1.0),),
    "neutral": (("neutrality", 1.0),),
    "neutrality": (("neutrality", 1.0),),
    "love": (("happiness", 1.0),),
    "stress": (("stress", 1.0),),
    "loneliness": (("loneliness", 1.0),),
}

TransformerPipeline = Callable[
    [str], Sequence[Mapping[str, object]] | Sequence[Sequence[Mapping[str, object]]]
]


@dataclass(frozen=True)
class EmotionResult:
    """A transparent, non-diagnostic estimate of emotional tone."""

    primary: str
    scores: dict[str, float]
    confidence: float | None
    backend: str
    mixed: bool = False
    disclaimer: str = field(default=DISCLAIMER)

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-friendly payload for session state or display."""
        return {
            "primary": self.primary,
            "scores": dict(self.scores),
            "confidence": self.confidence,
            "backend": self.backend,
            "mixed": self.mixed,
            "disclaimer": self.disclaimer,
        }


def _phrase_pattern(phrase: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)


@lru_cache(maxsize=256)
def _compiled_lexicon() -> tuple[tuple[str, tuple[tuple[re.Pattern[str], float], ...]], ...]:
    return tuple(
        (
            label,
            tuple((_phrase_pattern(phrase), weight) for phrase, weight in cues),
        )
        for label, cues in _LEXICON.items()
    )


def _is_negated(text: str, start: int) -> bool:
    """Return True when a negation appears in the few words before a cue."""
    prefix = text[:start]
    words = re.findall(r"[a-z']+", prefix.lower())[-3:]
    return any(word in _NEGATIONS for word in words)


def _lexicon_scores(text: str) -> dict[str, float]:
    scores: dict[str, float] = {}
    lowered = text.lower()
    for label, patterns in _compiled_lexicon():
        total = 0.0
        for pattern, weight in patterns:
            for match in pattern.finditer(lowered):
                if not _is_negated(lowered, match.start()):
                    total += weight
        if total:
            scores[label] = round(total, 4)
    return scores


def _normalise(scores: Mapping[str, float]) -> dict[str, float]:
    positive = {key: max(0.0, float(value)) for key, value in scores.items() if value > 0}
    total = sum(positive.values())
    if total <= 0:
        return {"neutrality": 1.0}
    return {
        key: round(value / total, 4)
        for key, value in sorted(positive.items(), key=lambda item: item[1], reverse=True)
    }


def _choose_primary(scores: Mapping[str, float]) -> tuple[str, bool]:
    if not scores:
        return "neutrality", False
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    top_label, top_score = ranked[0]
    if top_label == "neutrality":
        return "neutrality", False
    if len(ranked) >= 2:
        second_score = ranked[1][1]
        if top_score >= 0.25 and second_score >= top_score * 0.8:
            return "mixed", True
    return top_label, False


def _transformer_scores(
    text: str, pipeline: TransformerPipeline
) -> tuple[dict[str, float], float]:
    raw = pipeline(text)
    if raw and isinstance(raw[0], (list, tuple)):
        raw = [item for group in raw for item in group]  # type: ignore[assignment]
    mapped: dict[str, float] = {}
    top_raw = 0.0
    for item in raw:
        if not isinstance(item, Mapping):
            continue
        label = str(item.get("label", "")).strip().lower()
        try:
            score = float(item.get("score", 0.0))
        except (TypeError, ValueError):
            continue
        top_raw = max(top_raw, score)
        for target, weight in _TRANSFORMER_MAP.get(label, ()):
            if target == "mixed":
                mapped["happiness"] = mapped.get("happiness", 0.0) + score * 0.5
                mapped["anxiety"] = mapped.get("anxiety", 0.0) + score * 0.5
            else:
                mapped[target] = mapped.get(target, 0.0) + score * weight

    # The pretrained model has no dedicated stress/loneliness labels; add a
    # small, clearly bounded lexicon signal for those two experiences.
    lexicon = _lexicon_scores(text)
    for label in ("stress", "loneliness"):
        if lexicon.get(label):
            mapped[label] = mapped.get(label, 0.0) + min(0.15, lexicon[label] * 0.05)
    return mapped, top_raw


@lru_cache(maxsize=2)
def _load_pipeline(model_name: str) -> TransformerPipeline:
    from transformers import pipeline  # type: ignore[import-not-found]

    return pipeline(
        "text-classification",
        model=model_name,
        top_k=None,
        truncation=True,
    )


def _transformers_available() -> bool:
    return importlib.util.find_spec("transformers") is not None


def _resolve_backend(requested: str) -> str:
    if requested == "transformer":
        return "transformer" if _transformers_available() else "lexicon"
    if requested == "auto":
        return "transformer" if _transformers_available() else "lexicon"
    return "lexicon"


def detect_emotion(
    text: str,
    *,
    backend: str | None = None,
    model_name: str | None = None,
    pipeline: TransformerPipeline | None = None,
) -> EmotionResult:
    """Estimate emotional tone from text.

    ``pipeline`` is injectable for tests. Any model loading or inference error
    falls back to the deterministic lexicon so chat never breaks.
    """
    requested = (
        backend
        or os.environ.get("MHB_EMOTION_BACKEND", "auto").strip().lower()
        or "auto"
    )
    model = (
        model_name
        or os.environ.get("MHB_EMOTION_MODEL", DEFAULT_MODEL).strip()
        or DEFAULT_MODEL
    )
    cleaned = text.strip()
    resolved = _resolve_backend(requested)

    if resolved == "transformer" or pipeline is not None:
        try:
            active_pipeline = pipeline or _load_pipeline(model)
            mapped, top_raw = _transformer_scores(cleaned, active_pipeline)
            scores = _normalise(mapped)
            primary, mixed = _choose_primary(scores)
            confidence = round(min(1.0, max(0.0, top_raw)), 4) if top_raw else None
            return EmotionResult(
                primary=primary,
                scores=scores,
                confidence=confidence,
                backend="transformer",
                mixed=mixed,
            )
        except Exception:
            # Deliberately quiet: no user text is logged on model failure.
            pass

    raw_scores = _lexicon_scores(cleaned) if cleaned else {}
    scores = _normalise(raw_scores)
    primary, mixed = _choose_primary(scores)
    return EmotionResult(
        primary=primary,
        scores=scores,
        confidence=None,
        backend="lexicon",
        mixed=mixed,
    )


def emotion_backend_status(model_name: str | None = None) -> dict[str, object]:
    """Describe which backend is available without downloading a model."""
    requested = (
        os.environ.get("MHB_EMOTION_BACKEND", "auto").strip().lower() or "auto"
    )
    model = (
        model_name
        or os.environ.get("MHB_EMOTION_MODEL", DEFAULT_MODEL).strip()
        or DEFAULT_MODEL
    )
    available = _transformers_available()
    active = _resolve_backend(requested)
    return {
        "transformers_available": available,
        "active_backend": active,
        "model": model,
        "requested_backend": requested,
        "note": (
            "Hugging Face transformer backend available."
            if available
            else "Install the optional emotion extra to enable Hugging Face classification."
        ),
    }
