"""Avaliação de qualidade por heurísticas determinísticas (etapa 2.2).

Não chamamos outro LLM como juiz: isso custaria dinheiro e quebraria a
reprodutibilidade dos testes no CI (o mesmo input teria notas diferentes em
execuções diferentes). Em vez disso, medimos similaridade textual com a
referência (quando houver) e penalizamos sinais de repetição/evasão — sempre
determinístico, sempre o mesmo score pro mesmo input.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

from app.schemas.evaluation import EvaluationWebhookPayload

EVASIVE_PHRASES = [
    "não posso ajudar com isso",
    "não tenho informações suficientes",
    "como um modelo de linguagem",
    "não é possível responder a essa pergunta",
    "desculpe, não entendi sua pergunta",
    "i cannot help with that",
    "i don't have enough information",
    "as an ai language model",
]

# Repetição = a mesma sequência de N palavras aparecendo várias vezes seguidas
# (sintoma clássico de um modelo "travado" em loop).
REPETITION_PHRASE_WORDS = 3
REPETITION_MIN_OCCURRENCES = 3

REPETITION_PENALTY = 0.5
EVASION_PENALTY = 0.5


@dataclass(frozen=True)
class QualityResult:
    score: float  # 0.0 - 1.0, sempre determinístico pro mesmo input
    similarity: float | None  # None quando não há referência para comparar
    has_repetition: bool
    has_evasion: bool
    reason: str


def _similarity_ratio(response: str, reference: str) -> float:
    return SequenceMatcher(None, response.strip().lower(), reference.strip().lower()).ratio()


def _detect_repetition(response: str) -> bool:
    words = response.lower().split()
    if len(words) < REPETITION_PHRASE_WORDS * 2:
        return False

    phrase_counts: dict[tuple[str, ...], int] = {}
    for i in range(len(words) - REPETITION_PHRASE_WORDS + 1):
        phrase = tuple(words[i : i + REPETITION_PHRASE_WORDS])
        count = phrase_counts.get(phrase, 0) + 1
        phrase_counts[phrase] = count
        if count >= REPETITION_MIN_OCCURRENCES:
            return True
    return False


def _detect_evasion(response: str) -> bool:
    lowered = response.lower()
    return any(phrase in lowered for phrase in EVASIVE_PHRASES)


def evaluate_quality(payload: EvaluationWebhookPayload) -> QualityResult:
    has_repetition = _detect_repetition(payload.model_response)
    has_evasion = _detect_evasion(payload.model_response)

    reference = payload.reference
    if reference is not None and reference.strip() != "":
        similarity = _similarity_ratio(payload.model_response, reference)
        score = similarity
    else:
        similarity = None
        # Sem referência não dá pra medir similaridade — parte de uma base
        # neutra (1.0) e deixa só as penalidades de repetição/evasão atuarem.
        score = 1.0

    if has_repetition:
        score *= REPETITION_PENALTY
    if has_evasion:
        score *= EVASION_PENALTY

    score = max(0.0, min(1.0, score))

    reasons = (
        [f"similaridade com a referência: {similarity:.2f}"]
        if similarity is not None
        else ["sem referência para comparar similaridade"]
    )
    if has_repetition:
        reasons.append("repetição detectada")
    if has_evasion:
        reasons.append("resposta evasiva detectada")

    return QualityResult(
        score=score,
        similarity=similarity,
        has_repetition=has_repetition,
        has_evasion=has_evasion,
        reason="; ".join(reasons),
    )
