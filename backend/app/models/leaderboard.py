from pydantic import BaseModel


class LeaderboardEntry(BaseModel):
    name: str
    avatar_url: str
    best_score: int
