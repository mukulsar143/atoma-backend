from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.enums import Role
from app.core.exceptions import NotFoundException, UnauthorizedException
from app.db.models import BeauticianProfile, BeauticianService, User
from app.schemas.beautician import (
    BeauticianAvailabilityUpdate,
    BeauticianListResponse,
    BeauticianProfileResponse,
    BeauticianProfileUpsert,
)


class BeauticianServiceManager:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert_profile(self, current_user: User, payload: BeauticianProfileUpsert) -> BeauticianProfileResponse:
        if current_user.role != Role.BEAUTICIAN:
            raise UnauthorizedException("Only beauticians can manage beautician profiles")

        result = await self.session.execute(
            select(BeauticianProfile)
            .options(selectinload(BeauticianProfile.services))
            .where(BeauticianProfile.user_id == current_user.id)
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            profile = BeauticianProfile(
                user_id=current_user.id,
                bio=payload.bio,
                latitude=payload.latitude,
                longitude=payload.longitude,
                is_available=payload.is_available,
                services=[BeauticianService(name=service_name.strip()) for service_name in payload.services],
            )
            self.session.add(profile)
        else:
            profile.bio = payload.bio
            profile.latitude = payload.latitude
            profile.longitude = payload.longitude
            profile.is_available = payload.is_available
            await self.session.execute(
                delete(BeauticianService).where(BeauticianService.beautician_profile_id == profile.id)
            )
            self.session.add_all(
                [
                    BeauticianService(
                        beautician_profile_id=profile.id,
                        name=service_name.strip(),
                    )
                    for service_name in payload.services
                ]
            )

        await self.session.commit()
        refreshed_profile = await self._get_profile_with_services(current_user.id)
        return self._serialize_profile(refreshed_profile, current_user.full_name)

    async def update_availability(self, current_user: User, payload: BeauticianAvailabilityUpdate) -> BeauticianProfileResponse:
        if current_user.role != Role.BEAUTICIAN:
            raise UnauthorizedException("Only beauticians can update availability")

        result = await self.session.execute(
            select(BeauticianProfile)
            .options(selectinload(BeauticianProfile.services))
            .where(BeauticianProfile.user_id == current_user.id)
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            raise NotFoundException("Beautician profile not found")

        profile.is_available = payload.is_available
        await self.session.commit()
        refreshed_profile = await self._get_profile_with_services(current_user.id)
        return self._serialize_profile(refreshed_profile, current_user.full_name)

    async def list_available(self, service_name: str | None = None) -> BeauticianListResponse:
        query = (
            select(BeauticianProfile)
            .join(BeauticianProfile.user)
            .options(selectinload(BeauticianProfile.services), selectinload(BeauticianProfile.user))
            .where(BeauticianProfile.is_available.is_(True), User.role == Role.BEAUTICIAN)
        )
        count_query = (
            select(func.count(func.distinct(BeauticianProfile.id)))
            .join(BeauticianProfile.user)
            .where(BeauticianProfile.is_available.is_(True), User.role == Role.BEAUTICIAN)
        )

        if service_name:
            normalized_service_name = service_name.strip().lower()
            query = query.join(BeauticianProfile.services).where(
                func.lower(BeauticianService.name) == normalized_service_name
            )
            count_query = count_query.join(BeauticianProfile.services).where(
                func.lower(BeauticianService.name) == normalized_service_name
            )

        result = await self.session.execute(query.order_by(BeauticianProfile.updated_at.desc()))
        total = await self.session.scalar(count_query)
        profiles = result.scalars().unique().all()
        items = [self._serialize_profile(profile, profile.user.full_name) for profile in profiles]
        return BeauticianListResponse(items=items, total=total or 0)

    @staticmethod
    def _serialize_profile(profile: BeauticianProfile, full_name: str) -> BeauticianProfileResponse:
        return BeauticianProfileResponse(
            id=profile.id,
            user_id=profile.user_id,
            full_name=full_name,
            bio=profile.bio,
            latitude=profile.latitude,
            longitude=profile.longitude,
            is_available=profile.is_available,
            services=[service.name for service in profile.services],
        )

    async def _get_profile_with_services(self, user_id: int) -> BeauticianProfile:
        result = await self.session.execute(
            select(BeauticianProfile)
            .options(selectinload(BeauticianProfile.services))
            .where(BeauticianProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            raise NotFoundException("Beautician profile not found")
        return profile
