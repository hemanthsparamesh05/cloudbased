"""Limits repeated guesses at passwords, codes and policy numbers.

Counts are kept in memory, so they cover one server process and reset on restart.
"""

from __future__ import annotations

import math
import time

from fastapi import HTTPException


class AttemptLimiter:
    def __init__(self, max_attempts: int, window_seconds: float) -> None:
        self.max_attempts = max_attempts
        self.window = window_seconds
        self._attempts: dict[str, list[float]] = {}

    def attempt(self, key: str) -> None:
        """Count an attempt *before* checking it, so parallel guesses can't slip through."""
        now = time.monotonic()
        if len(self._attempts) > 5000:
            self._attempts = {
                k: v for k, v in self._attempts.items() if v and v[-1] > now - self.window
            }
        recent = [t for t in self._attempts.get(key, []) if t > now - self.window]
        if len(recent) >= self.max_attempts:
            self._attempts[key] = recent
            wait = max(1, math.ceil(recent[0] + self.window - now))
            raise HTTPException(
                status_code=429,
                detail=f"Too many attempts. Try again in {math.ceil(wait / 60)} minute(s).",
                headers={"Retry-After": str(wait)},
            )
        self._attempts[key] = [*recent, now]

    def clear(self, key: str) -> None:
        self._attempts.pop(key, None)

    def undo(self, key: str) -> None:
        """Take back the latest attempt because it was genuine."""
        if self._attempts.get(key):
            self._attempts[key].pop()


FIVE_MINUTES = 300
# One person mistyping: 5 tries per account from one address.
sign_in_limiter = AttemptLimiter(5, FIVE_MINUTES)
# Guesses at many accounts from one address.
address_limiter = AttemptLimiter(30, FIVE_MINUTES)
# Guesses at one account from many addresses. Visitors can fake their address
# (X-Forwarded-For), so this limit must not depend on it.
account_limiter = AttemptLimiter(20, FIVE_MINUTES)
# Hospital users looking up a new patient's policy.
policy_lookup_limiter = AttemptLimiter(10, FIVE_MINUTES)
