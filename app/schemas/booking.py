from datetime import datetime

from pydantic import BaseModel, Field

from app.db.models import BookingStatus


class BookingCreateRequest(BaseModel):
    service_name: str = Field(min_length=2, max_length=120)
    customer_latitude: float = Field(ge=-90, le=90)
    customer_longitude: float = Field(ge=-180, le=180)
    notes: str | None = Field(default=None, max_length=1000)


class BookingStatusUpdateRequest(BaseModel):
    status: BookingStatus


class BookingResponse(BaseModel):
    id: int
    customer_id: int
    beautician_id: int
    customer_name: str
    beautician_name: str
    service_name: str
    notes: str | None
    customer_latitude: float
    customer_longitude: float
    status: BookingStatus
    created_at: datetime
    updated_at: datetime


class BookingListResponse(BaseModel):
    items: list[BookingResponse]
    total: int
    page: int
    page_size: int

