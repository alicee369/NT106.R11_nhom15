from __future__ import annotations

from datetime import UTC, datetime

from Models import badges, pomo_session, user_badges
from sqlmodel import Session, func, select


def utc_now() -> datetime:
    return datetime.now(UTC)


def check_and_unlock_badges(db: Session, user_id: int) -> list[badges]:
    total_studied_min = int(
        db.exec(
            select(func.coalesce(func.sum(pomo_session.duration_min), 0)).where(
                pomo_session.user_id == user_id
            )
        ).one()
    )
    eligible_badges = db.exec(
        select(badges).where(badges.target <= total_studied_min)
    ).all()
    if not eligible_badges:
        return []
    unlocked_ids = set(
        db.exec(
            select(user_badges.badge_id).where(user_badges.user_id == user_id)
        ).all()
    )

    newly_unlocked: list[badges] = []
    for badge in eligible_badges:
        if badge.id not in unlocked_ids:
            db.add(
                user_badges(
                    user_id=user_id,
                    badge_id=badge.id,
                    unlocked_at=utc_now(),
                    is_featured=False,
                )
            )
            newly_unlocked.append(badge)

    if newly_unlocked:
        db.commit()

    return newly_unlocked


def get_user_badges(db: Session, user_id: int) -> list[dict]:
    all_badges = db.exec(
        select(badges).order_by(badges.target.asc(), badges.id.asc())
    ).all()

    owned_rows = db.exec(
        select(user_badges).where(user_badges.user_id == user_id)
    ).all()
    owned_map = {row.badge_id: row for row in owned_rows}

    results: list[dict] = []
    for badge in all_badges:
        owned = owned_map.get(badge.id)
        results.append(
            {
                "id": badge.id,
                "code": badge.code,
                "name": badge.name,
                "desc": badge.desc,
                "target": badge.target,
                "is_unlocked": owned is not None,
                "unlocked_at": owned.unlocked_at if owned is not None else None,
                "is_featured": owned.is_featured if owned is not None else False,
            }
        )
    return results


def set_featured_badge(
    db: Session,
    user_id: int,
    badge_id: int,
    *,
    is_featured: bool = True,
    max_featured: int = 3,
) -> user_badges:
    user_badge = db.exec(
        select(user_badges).where(
            user_badges.user_id == user_id,
            user_badges.badge_id == badge_id,
        )
    ).first()
    if user_badge is None:
        raise ValueError("Bạn chưa sở hữu huy hiệu này.")

    # Ngoại lệ 2a (UC29): Kiểm tra giới hạn số huy hiệu được trưng bày
    if is_featured and not user_badge.is_featured:
        featured_count = int(
            db.exec(
                select(func.count()).where(
                    user_badges.user_id == user_id,
                    user_badges.is_featured.is_(True),
                )
            ).one()
        )
        if featured_count >= max_featured:
            raise ValueError(
                f"Chỉ được trưng bày tối đa {max_featured} huy hiệu nổi bật."
            )

    user_badge.is_featured = is_featured
    db.add(user_badge)
    db.commit()
    db.refresh(user_badge)
    return user_badge


def get_featured_badges(db: Session, user_id: int) -> list[badges]:
    stmt = (
        select(badges)
        .join(user_badges, user_badges.badge_id == badges.id)
        .where(
            user_badges.user_id == user_id,
            user_badges.is_featured.is_(True),
        )
        .order_by(user_badges.unlocked_at.asc())
    )
    return list(db.exec(stmt).all())
