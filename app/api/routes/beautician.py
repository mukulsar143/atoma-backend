from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.models import User
from app.db.session import get_db_session
from app.schemas.beautician import (
    BeauticianAvailabilityUpdate,
    BeauticianListResponse,
    BeauticianProfileResponse,
    BeauticianProfileUpsert,
)
from app.services.beautician_service import BeauticianServiceManager

router = APIRouter()


@router.post("/me/profile", response_model=BeauticianProfileResponse)
async def upsert_profile(
    payload: BeauticianProfileUpsert,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BeauticianProfileResponse:
    return await BeauticianServiceManager(session).upsert_profile(current_user, payload)


@router.patch("/me/availability", response_model=BeauticianProfileResponse)
async def update_availability(
    payload: BeauticianAvailabilityUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BeauticianProfileResponse:
    return await BeauticianServiceManager(session).update_availability(current_user, payload)


@router.get("/available", response_model=BeauticianListResponse)
async def list_available_beauticians(
    service_name: Annotated[str | None, Query()] = None,
    session: Annotated[AsyncSession, Depends(get_db_session)] = ...,
) -> BeauticianListResponse:
    return await BeauticianServiceManager(session).list_available(service_name)
