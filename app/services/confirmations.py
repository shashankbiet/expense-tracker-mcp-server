from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Any
from uuid import uuid4

_REPLAYABLE_OPERATIONS = frozenset({"add_expense"})


@dataclass(frozen=True, slots=True)
class ConfirmationPreview:
    confirmation_id: str
    operation: str
    message: str
    details: dict[str, Any]
    expires_at: datetime
    status: str = "pending"

    def to_dict(self) -> dict[str, Any]:
        return {
            "confirmation_id": self.confirmation_id,
            "operation": self.operation,
            "message": self.message,
            "details": self.details,
            "expires_at": self.expires_at.isoformat(),
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class PendingConfirmation:
    user_id: str
    operation: str
    payload: object
    preview: ConfirmationPreview


class ConfirmationService:
    def __init__(
        self,
        *,
        ttl_seconds: int = 300,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be greater than zero")
        self._ttl = timedelta(seconds=ttl_seconds)
        self._clock = clock or (lambda: datetime.now(UTC))
        self._pending: dict[str, PendingConfirmation] = {}
        self._active_by_user: dict[str, str] = {}
        self._completed: dict[str, PendingConfirmation] = {}
        self._completed_by_signature: dict[tuple[str, str, str], str] = {}
        self._lock = Lock()

    def issue(
        self,
        *,
        user_id: str,
        operation: str,
        message: str,
        details: dict[str, Any],
        payload: object,
    ) -> ConfirmationPreview:
        normalized_user_id = self._normalized_user_id(user_id)
        now = self._current_time()
        signature = self._signature(normalized_user_id, operation, details)

        with self._lock:
            self._prune_completed(now)
            reusable_id = self._active_by_user.get(normalized_user_id)
            reusable = (
                self._pending.get(reusable_id) if reusable_id is not None else None
            )
            if reusable is not None and (
                self._signature(
                    reusable.user_id,
                    reusable.operation,
                    reusable.preview.details,
                )
                == signature
                and reusable.preview.expires_at > now
            ):
                return reusable.preview

            completed_id = (
                self._completed_by_signature.get(signature)
                if operation in _REPLAYABLE_OPERATIONS
                else None
            )
            completed = (
                self._completed.get(completed_id) if completed_id is not None else None
            )
            if completed is not None and completed_id is not None:
                if completed.preview.expires_at > now:
                    return replace(completed.preview, status="completed")
                self._completed.pop(completed_id, None)
                self._completed_by_signature.pop(signature, None)

            confirmation_id = str(uuid4())
            preview = ConfirmationPreview(
                confirmation_id=confirmation_id,
                operation=operation,
                message=message,
                details=details,
                expires_at=now + self._ttl,
            )
            confirmation = PendingConfirmation(
                user_id=normalized_user_id,
                operation=operation,
                payload=payload,
                preview=preview,
            )
            previous_id = self._active_by_user.get(normalized_user_id)
            if previous_id is not None:
                self._pending.pop(previous_id, None)
            self._pending[confirmation_id] = confirmation
            self._active_by_user[normalized_user_id] = confirmation_id
            return preview

    def consume(self, user_id: str, confirmation_id: str, operation: str) -> object:
        normalized_user_id = self._normalized_user_id(user_id)
        normalized_id = self._normalized_confirmation_id(confirmation_id)

        with self._lock:
            completed = self._completed.get(normalized_id)
            if completed is not None:
                if completed.user_id != normalized_user_id:
                    raise ValueError("Confirmation not found, expired, or replaced")
                if completed.preview.expires_at <= self._current_time():
                    self._remove_completed(normalized_id, completed)
                    raise ValueError("Confirmation expired")
                if completed.operation != operation:
                    raise ValueError("Confirmation is for a different operation")
                return completed.payload

            confirmation = self._find_active(normalized_user_id, normalized_id)
            if confirmation.operation != operation:
                raise ValueError("Confirmation is for a different operation")
            self._remove(normalized_id, confirmation.user_id)
            if operation in _REPLAYABLE_OPERATIONS:
                self._completed[normalized_id] = confirmation
                signature = self._signature(
                    confirmation.user_id,
                    confirmation.operation,
                    confirmation.preview.details,
                )
                self._completed_by_signature[signature] = normalized_id
            return confirmation.payload

    def reject(self, user_id: str, confirmation_id: str) -> ConfirmationPreview:
        normalized_user_id = self._normalized_user_id(user_id)
        normalized_id = self._normalized_confirmation_id(confirmation_id)

        with self._lock:
            confirmation = self._find_active(normalized_user_id, normalized_id)
            self._remove(normalized_id, confirmation.user_id)
            return confirmation.preview

    def _find_active(self, user_id: str, confirmation_id: str) -> PendingConfirmation:
        confirmation = self._pending.get(confirmation_id)
        if confirmation is None or confirmation.user_id != user_id:
            raise ValueError("Confirmation not found, expired, or replaced")
        if confirmation.preview.expires_at <= self._current_time():
            self._remove(confirmation_id, confirmation.user_id)
            raise ValueError("Confirmation expired")
        if self._active_by_user.get(user_id) != confirmation_id:
            self._pending.pop(confirmation_id, None)
            raise ValueError("Confirmation was replaced")
        return confirmation

    def _remove(self, confirmation_id: str, user_id: str) -> None:
        self._pending.pop(confirmation_id, None)
        if self._active_by_user.get(user_id) == confirmation_id:
            self._active_by_user.pop(user_id, None)

    def _remove_completed(
        self,
        confirmation_id: str,
        confirmation: PendingConfirmation,
    ) -> None:
        self._completed.pop(confirmation_id, None)
        signature = self._signature(
            confirmation.user_id,
            confirmation.operation,
            confirmation.preview.details,
        )
        if self._completed_by_signature.get(signature) == confirmation_id:
            self._completed_by_signature.pop(signature, None)

    def _prune_completed(self, now: datetime) -> None:
        expired = [
            (confirmation_id, confirmation)
            for confirmation_id, confirmation in self._completed.items()
            if confirmation.preview.expires_at <= now
        ]
        for confirmation_id, confirmation in expired:
            self._remove_completed(confirmation_id, confirmation)

    def _current_time(self) -> datetime:
        now = self._clock()
        if now.tzinfo is None:
            raise RuntimeError(
                "Confirmation clock must return a timezone-aware datetime"
            )
        return now

    @staticmethod
    def _normalized_user_id(user_id: str) -> str:
        normalized = user_id.strip()
        if not normalized:
            raise ValueError("user_id cannot be empty")
        return normalized

    @staticmethod
    def _normalized_confirmation_id(confirmation_id: str) -> str:
        normalized = confirmation_id.strip()
        if not normalized:
            raise ValueError("confirmation_id cannot be empty")
        return normalized

    @staticmethod
    def _signature(
        user_id: str,
        operation: str,
        details: dict[str, Any],
    ) -> tuple[str, str, str]:
        serialized_details = json.dumps(details, sort_keys=True, separators=(",", ":"))
        return user_id, operation, serialized_details
