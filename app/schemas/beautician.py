from pydantic import BaseModel, Field


class BeauticianProfileUpsert(BaseModel):
    bio: str | None = Field(default=None, max_length=1000)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    is_available: bool = True
    services: list[str] = Field(default_factory=list, min_length=1)


class BeauticianAvailabilityUpdate(BaseModel):
    is_available: bool


class BeauticianProfileResponse(BaseModel):
    id: int
    user_id: int
    full_name: str
    bio: str | None
    latitude: float
    longitude: float
    is_available: bool
    services: list[str]


class BeauticianListResponse(BaseModel):
    items: list[BeauticianProfileResponse]
    total: int

