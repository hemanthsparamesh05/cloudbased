from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.claim_rules import same_text
from app.models import Claim, HospitalMembership, PolicyHolder
from app.rate_limit import policy_lookup_limiter
from app.schemas import UserOut

DECISION_ROLES = {"insurance_admin", "claim_reviewer"}
INSURER_ROLES = DECISION_ROLES | {"compliance_officer", "auditor"}


async def hospital_id_for_user(user: UserOut, db: AsyncSession) -> str:
    membership = await db.scalar(
        select(HospitalMembership).where(HospitalMembership.user_id == int(user.id))
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hospital user is not linked to a hospital",
        )
    return membership.hospital_id


async def require_claim_access(claim: Claim, user: UserOut, db: AsyncSession) -> None:
    if user.role != "hospital_staff":
        return
    if claim.hospital_id != await hospital_id_for_user(user, db):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Claim access denied")


async def find_policy_for_hospital(
    policy_id: str, member_name: str | None, hospital_id: str, user: UserOut, db: AsyncSession
) -> PolicyHolder:
    """A hospital can use a policy it has already treated, or one it can name the patient for."""
    holder = await db.scalar(select(PolicyHolder).where(PolicyHolder.policy_id == policy_id.strip()))
    if holder:
        known = await db.scalar(
            select(Claim.id)
            .where(Claim.policy_id == holder.policy_id, Claim.hospital_id == hospital_id)
            .limit(1)
        )
        if known:
            return holder
    policy_lookup_limiter.attempt(user.id)
    if not holder or not member_name or not same_text(holder.member_name, member_name):
        raise HTTPException(
            status_code=422,
            detail="Policy number and patient name don't match. Check both against the policy card.",
        )
    policy_lookup_limiter.undo(user.id)
    return holder


def require_decision_role(user: UserOut) -> None:
    if user.role not in DECISION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only claim reviewers and insurance admins may make claim decisions",
        )


def require_insurer_role(user: UserOut) -> None:
    if user.role not in INSURER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This insurer workspace is not available to hospital users",
        )
