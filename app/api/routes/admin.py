from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_pagination_params
from app.core.security import get_current_user
from app.db.models import BookingStatus, User
from app.db.session import get_db_session
from app.schemas.booking import BookingListResponse
from app.schemas.common import PaginationParams
from app.services.booking_service import BookingServiceManager

router = APIRouter()


@router.get("/bookings", response_model=BookingListResponse)
async def list_all_bookings(
    current_user: Annotated[User, Depends(get_current_user)],
    pagination: Annotated[PaginationParams, Depends(get_pagination_params)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status: Annotated[BookingStatus | None, Query()] = None,
) -> BookingListResponse:
    return await BookingServiceManager(session).list_bookings(
        current_user=current_user,
        status=status,
        page=pagination.page,
        page_size=pagination.page_size,
    )

