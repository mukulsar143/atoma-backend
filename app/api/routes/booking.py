from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.models import BookingStatus, User
from app.db.session import get_db_session
from app.schemas.booking import BookingCreateRequest, BookingResponse, BookingStatusUpdateRequest
from app.services.booking_service import BookingServiceManager

router = APIRouter()


@router.post("", response_model=BookingResponse)
async def create_booking(
    payload: BookingCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BookingResponse:
    return await BookingServiceManager(session).create_booking(current_user, payload)


@router.patch("/{booking_id}/status", response_model=BookingResponse)
async def update_booking_status(
    booking_id: int,
    payload: BookingStatusUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BookingResponse:
    return await BookingServiceManager(session).update_status(current_user, booking_id, payload.status)

