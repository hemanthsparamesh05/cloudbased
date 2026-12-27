"""What a reviewer sees about one claim: real rule results, prices and history."""

from __future__ import annotations

import re
from datetime import date, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.claim_rules import (
    approved_total,
    check_dates,
    check_doctor_fee,
    inr,
    is_duplicate,
    policy_claims,
)
from app.models import AuditEvent, Claim, PolicyHolder
from app.permissions import DECISION_ROLES
from app.schemas import ClaimReview, HistoryEntry, PriceComparison, ReviewCheck, UserOut
from app.seed import score_claim_fields
from ml import fraud_model

ACTIONS = {
    "claim_submitted": "Claim submitted",
    "status:approved": "Approved",
    "status:rejected": "Rejected",
    "status:flagged": "Flagged",
    "status:pending": "Set back to pending",
    "status:documents_requested": "Documents requested",
    "rescore": "Fraud score recalculated",
    "document_upload": "Document uploaded",
    "document_verify": "Document verified",
    "document_delete": "Document deleted",
}


def _check(label: str, ok: bool, good: str, bad: str) -> ReviewCheck:
    return ReviewCheck(label=label, status="pass" if ok else "fail", detail=good if ok else bad)


def _rule_checks(
    claim: Claim,
    holder: PolicyHolder | None,
    others: list[Claim],
    submitter: str | None,
    user: UserOut,
) -> list[ReviewCheck]:
    if not holder:
        return [ReviewCheck(label="Policy", status="fail", detail="No policy found for this claim")]
    hospital_view = user.role == "hospital_staff"
    checks = [
        _check("Policy status", holder.status == "active", "Policy is active", f"Policy is {holder.status}")
    ]

    try:
        check_dates(date.fromisoformat(claim.admission_date), date.fromisoformat(claim.discharge_date), holder)
        dates_problem = ""
    except HTTPException as err:
        dates_problem = str(err.detail)
    except ValueError:
        dates_problem = "Admission or discharge date is not a valid date"
    checks.append(
        _check("Dates", not dates_problem, "Admission and discharge fall within the rules", dates_problem)
    )

    try:
        check_doctor_fee(claim.doctor_fee, claim.amount)
        fee_ok = True
    except HTTPException:
        fee_ok = False
    share = claim.doctor_fee / claim.amount if claim.amount else 0
    checks.append(
        _check(
            "Doctor fee",
            fee_ok,
            f"{inr(claim.doctor_fee)}, {share:.0%} of the bill",
            "Doctor fee is more than the whole bill",
        )
    )

    twins = [
        o
        for o in others
        if o.status != "rejected"
        and is_duplicate(o, claim.treatment_type, claim.amount, claim.admission_date, claim.discharge_date)
    ]
    # A hospital is not told another hospital's claim number.
    names = ", ".join(
        o.id if not hospital_view or o.hospital_id == claim.hospital_id else "a claim from another hospital"
        for o in twins
    )
    checks.append(
        _check("Duplicates", not twins, "No other claim for this treatment and stay", f"Matches {names}")
    )

    remaining = max(0.0, holder.sum_insured - approved_total(holder, others))
    fits = claim.amount <= remaining
    figures = "" if hospital_view else f" ({inr(remaining)} of {inr(holder.sum_insured)} left)"
    checks.append(
        _check(
            "Remaining cover",
            fits,
            f"Bill fits within the remaining cover{figures}",
            f"Bill is more than the remaining cover{figures}",
        )
    )

    open_claim = claim.status not in ("approved", "rejected")
    if open_claim and user.role in DECISION_ROLES and submitter:
        own = submitter.casefold() == str(user.email).casefold()
        checks.append(
            _check("Second person", not own, "Submitted by someone else", "You submitted it, so another reviewer must approve")
        )
    return checks


def _history(claim: Claim, events: list[AuditEvent], user: UserOut) -> list[HistoryEntry]:
    entries = []
    if not any(e.action == "claim_submitted" for e in events):
        entries.append(
            HistoryEntry(
                action="Claim submitted",
                actor="Sample data",
                at=claim.submitted_at,
                detail="Loaded with the demo, so no user was recorded",
            )
        )
    for e in events:
        actor = e.actor
        # Hospitals see what happened, not which insurer employee did it.
        if user.role == "hospital_staff" and actor.casefold() != str(user.email).casefold():
            actor = "Insurer team"
        detail = e.detail or ""
        if e.action == "claim_submitted":
            detail = detail.split(";")[0]
        elif e.action == "rescore":
            match = re.search(r"probability=([\d.]+)", detail)
            detail = f"Model probability {float(match.group(1)):.0%}" if match else ""
        entries.append(
            HistoryEntry(
                action=ACTIONS.get(e.action, e.action),
                actor=actor,
                # SQLite stores the time in UTC without saying so.
                at=e.created_at.replace(tzinfo=timezone.utc).isoformat() if e.created_at else "",
                detail=detail,
            )
        )
    return entries


async def build_review(claim: Claim, user: UserOut, db: AsyncSession) -> ClaimReview:
    holder = await db.scalar(select(PolicyHolder).where(PolicyHolder.policy_id == claim.policy_id))
    others = [c for c in await policy_claims(claim.policy_id, db) if c.id != claim.id]
    events = list(
        (await db.execute(select(AuditEvent).where(AuditEvent.entity == claim.id).order_by(AuditEvent.id)))
        .scalars()
        .all()
    )
    submitter = next((e.actor for e in events if e.action == "claim_submitted"), None)

    comparison = None
    normal = fraud_model.normal_for(claim.treatment_type)
    # Typical prices are for the insurer only: they show how high a bill can go unnoticed.
    if normal and user.role != "hospital_staff":
        comparison = PriceComparison(
            typicalAmount=normal[0], typicalStayDays=normal[1], stayDays=claim.claim_duration_days
        )

    current = score_claim_fields(
        amount=claim.amount,
        patient_age=claim.patient_age,
        patient_gender=claim.patient_gender,
        claim_duration_days=claim.claim_duration_days,
        doctor_fee=claim.doctor_fee,
        hospital_id=claim.hospital_id,
        treatment_type=claim.treatment_type,
        diagnosis=claim.diagnosis,
    )
    return ClaimReview(
        checks=_rule_checks(claim, holder, others, submitter, user),
        comparison=comparison,
        currentScore=float(current["risk_score"]),
        modelVersion=fraud_model.meta.get("model_version"),
        history=_history(claim, events, user),
    )
