from typing import Literal

from pydantic import BaseModel, Field

period_type = Literal["ALL_TIME", "WEEKLY", "MONTHLY"]


class LeaderboardRequest(BaseModel):
    period: period_type = "ALL_TIME"
    limit: int = Field(default=50, ge=1, le=200)


class LeaderboardItem(BaseModel):
    rank: int
    displayName: str
    totalStudyMinutes: int


class LeaderboardResponse(BaseModel):
    currentUserRank: int | None
    leaderboard: list[LeaderboardItem]
