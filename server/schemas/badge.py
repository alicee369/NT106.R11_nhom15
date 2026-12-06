from typing import List, Optional
from pydantic import BaseModel


class BadgeCheckUnlockRequestData(BaseModel):
    sessionId: Optional[int] = None


class NewlyUnlockedBadgeItem(BaseModel):
    badgeId: int
    badgeName: str
    iconUrl: str
    description: str
    theme: str = "star"


class BadgeCheckUnlockResponseData(BaseModel):
    newlyUnlockedBadges: List[NewlyUnlockedBadgeItem]


class BadgeCollectionItem(BaseModel):
    badgeId: int
    badgeName: str
    iconUrl: str
    description: str
    isUnlocked: bool
    isDisplayed: bool
    unlockedAt: Optional[str] = None
    theme: str = "star"


class BadgeListResponseData(BaseModel):
    badges: List[BadgeCollectionItem]


class BadgeDisplayRequestData(BaseModel):
    badgeIds: List[int]


class BadgeDisplayResponseData(BaseModel):
    badgeIds: List[int]

