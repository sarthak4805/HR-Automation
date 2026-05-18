"""Simple in-memory store for candidate OnboardingState objects.
   Replace with a database (Redis, Postgres, etc.) in production.
"""

from models.schemas import OnboardingState

_store: dict[str, OnboardingState] = {}


def save(state: OnboardingState) -> None:
    _store[state.candidate_id] = state


def get(candidate_id: str) -> OnboardingState | None:
    return _store.get(candidate_id)


def all_candidates() -> list[OnboardingState]:
    return list(_store.values())


def delete(candidate_id: str) -> bool:
    if candidate_id in _store:
        del _store[candidate_id]
        return True
    return False