import secrets
from datetime import datetime, timezone
from typing import Dict, List, Optional

from Models import StudyPlan, pomo_session, study_plan_gr
from sqlalchemy import func
from sqlmodel import Session, col, or_, select


def _calc_progress(studied_minutes: int, target_minutes: int) -> float:
    if target_minutes <= 0:
        return 0.0
    percent = (studied_minutes / target_minutes) * 100.0
    return round(min(100.0, max(0.0, percent)), 2)


def _generate_invite_code(session: Session) -> str:
    while True:
        code = secrets.token_hex(4).upper()
        exists = session.exec(
            select(StudyPlan).where(col(StudyPlan.invite_code) == code)
        ).first()
        if exists is None:
            return code


def _to_plan_item_dict(plan: StudyPlan, studied_minutes: int) -> dict:
    assert plan.id is not None
    return {
        "planId": int(plan.id),
        "planName": plan.name,
        "targetMinutes": plan.target_min,
        "progressPercent": _calc_progress(studied_minutes, plan.target_min),
        "studiedMinutes": studied_minutes,
    }


def list_plans(session: Session, user_id: int) -> List[dict]:
    joined_plan_ids = select(study_plan_gr.plan_id).where(
        col(study_plan_gr.user_id) == user_id
    )
    plans = list(
        session.exec(
            select(StudyPlan)
            .where(
                or_(
                    col(StudyPlan.user_id) == user_id,
                    col(StudyPlan.id).in_(joined_plan_ids),
                )
            )
            .order_by(col(StudyPlan.id).desc())
        ).all()
    )
    if not plans:
        return []

    plan_ids = [int(p.id) for p in plans if p.id is not None]
    rows = session.exec(
        select(
            pomo_session.plan_id,
            func.coalesce(func.sum(pomo_session.duration_min), 0),
        )
        .where(
            col(pomo_session.plan_id).in_(plan_ids),
        )
        .group_by(pomo_session.plan_id)
    ).all()
    studied_map: Dict[int, int] = {
        int(pid): int(total) for pid, total in rows if pid is not None
    }

    return [
        _to_plan_item_dict(plan, studied_map.get(int(plan.id), 0))
        for plan in plans
        if plan.id is not None
    ]


def create_plan(
    session: Session,
    user_id: int,
    plan_name: str,
    target_minutes: int,
) -> dict:
    plan = StudyPlan(
        user_id=user_id,
        name=plan_name.strip(),
        target_min=target_minutes,
        invite_code=_generate_invite_code(session),
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return _to_plan_item_dict(plan, studied_minutes=0)


def update_plan(
    session: Session,
    user_id: int,
    plan_id: int,
    plan_name: str,
    target_minutes: int,
) -> Optional[dict]:
    plan = session.exec(
        select(StudyPlan).where(
            col(StudyPlan.id) == plan_id,
            col(StudyPlan.user_id) == user_id,
        )
    ).first()
    if plan is None:
        return None

    plan.name = plan_name.strip()
    plan.target_min = target_minutes
    plan.updated_at = datetime.now(timezone.utc)
    session.add(plan)
    session.commit()
    session.refresh(plan)

    studied = session.exec(
        select(func.coalesce(func.sum(pomo_session.duration_min), 0)).where(
            col(pomo_session.plan_id) == plan_id,
        )
    ).one()
    return _to_plan_item_dict(plan, studied_minutes=int(studied or 0))


def delete_plan(session: Session, user_id: int, plan_id: int) -> bool:
    plan = session.exec(
        select(StudyPlan).where(
            col(StudyPlan.id) == plan_id,
            col(StudyPlan.user_id) == user_id,
        )
    ).first()
    if plan is None:
        return False

    # Gỡ thành viên nhóm (nếu có) và giữ nguyên lịch sử phút học trong pomo_session
    members = session.exec(
        select(study_plan_gr).where(col(study_plan_gr.plan_id) == plan_id)
    ).all()
    for m in members:
        session.delete(m)

    linked_sessions = session.exec(
        select(pomo_session).where(col(pomo_session.plan_id) == plan_id)
    ).all()
    for ps in linked_sessions:
        ps.plan_id = None
        session.add(ps)

    session.delete(plan)
    session.commit()
    return True
