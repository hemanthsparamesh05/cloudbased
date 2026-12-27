"""Business rules a claim must pass before it is accepted or approved."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditEvent, Claim, PolicyHolder
from app.schemas import ClaimCreate, UserOut

IST = timezone(timedelta(hours=5, minutes=30))

# Held from the first check until commit, so a double-click or two reviewers
# acting together cannot both pass. This covers one server process; running
# several workers would need a database-level lock instead.
claim_write_lock = asyncio.Lock()


def _refuse(status: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status, detail=detail)


def inr(amount: float) -> str:
    """Rupees with Indian digit grouping, e.g. ₹7,50,000."""
    digits = f"{amount:.0f}"
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join([*groups, tail])


def same_text(a: str, b: str) -> bool:
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def check_dates(admission: date, discharge: date, holder: PolicyHolder) -> None:
    today = datetime.now(IST).date()
    if discharge < admission:
        raise _refuse(422, "Discharge date cannot be before admission date")
    if admission > today:
        raise _refuse(422, "Admission date cannot be in the future")
    if discharge > today:
        raise _refuse(422, "Discharge date cannot be in the future")
    if holder.validity_start and admission.isoformat() < holder.validity_start:
        raise _refuse(422, f"Policy had not started on the admission date (starts {holder.validity_start})")
    if holder.validity_end and admission.isoformat() > holder.validity_end:
        raise _refuse(422, "Policy had expired before the admission date")


def check_doctor_fee(doctor_fee: float, amount: float) -> None:
    if doctor_fee > amount:
        raise _refuse(422, "Doctor fee cannot be more than the total claim amount")


async def policy_claims(policy_id: str, db: AsyncSession) -> list[Claim]:
    result = await db.execute(select(Claim).where(Claim.policy_id == policy_id))
    return list(result.scalars().all())


def is_duplicate(
    other: Claim, treatment: str, amount: float, admission: str, discharge: str
) -> bool:
    overlapping = other.admission_date <= discharge and admission <= other.discharge_date
    if overlapping and same_text(other.treatment_type, treatment):
        return True
    # Same bill under a reworded treatment name.
    same_dates = (other.admission_date, other.discharge_date) == (admission, discharge)
    return same_dates and abs(other.amount - amount) < 0.01


def check_not_duplicate(body: ClaimCreate, hospital_id: str, existing: Iterable[Claim]) -> None:
    """Rejected claims don't count, so a corrected claim can be sent again."""
    for other in existing:
        if other.status != "rejected" and is_duplicate(
            other,
            body.treatment_type,
            body.amount,
            body.admission_date.isoformat(),
            body.discharge_date.isoformat(),
        ):
            # Don't reveal another hospital's claim number.
            which = other.id if other.hospital_id == hospital_id else "a claim from another hospital"
            raise _refuse(409, f"Duplicate claim: {which} already covers this treatment and stay")


def approved_total(
    holder: PolicyHolder, existing: Iterable[Claim], exclude_id: str | None = None
) -> float:
    """Amount already approved in this policy period."""
    return sum(
        c.amount
        for c in existing
        if c.status == "approved"
        and c.id != exclude_id
        and c.admission_date >= (holder.validity_start or "")
    )


def check_cover(
    amount: float, holder: PolicyHolder, existing: Iterable[Claim], exclude_id: str | None = None
) -> None:
    """Remaining cover = sum insured minus claims approved in this policy period."""
    used = approved_total(holder, existing, exclude_id)
    remaining = max(0.0, holder.sum_insured - used)
    if amount > remaining:
        raise _refuse(
            422,
            f"Claim amount {inr(amount)} exceeds the remaining cover of {inr(remaining)} "
            f"(sum insured {inr(holder.sum_insured)}, already approved {inr(used)})",
        )


async def check_can_approve(claim: Claim, user: UserOut, db: AsyncSession) -> None:
    submitter = await db.scalar(
        select(AuditEvent.actor)
        .where(AuditEvent.entity == claim.id, AuditEvent.action == "claim_submitted")
        .limit(1)
    )
    if submitter and submitter.casefold() == str(user.email).casefold():
        raise _refuse(403, "You submitted this claim, so another reviewer must approve it")

    holder = await db.scalar(select(PolicyHolder).where(PolicyHolder.policy_id == claim.policy_id))
    if not holder:
        raise _refuse(422, "Policy not found for this claim")
    existing = await policy_claims(claim.policy_id, db)
    # Catches duplicates that were stored before these rules existed.
    for other in existing:
        if other.id != claim.id and other.status == "approved" and is_duplicate(
            other, claim.treatment_type, claim.amount, claim.admission_date, claim.discharge_date
        ):
            raise _refuse(409, f"Duplicate claim: {other.id} is already approved for this treatment and stay")
    check_cover(claim.amount, holder, existing, exclude_id=claim.id)
