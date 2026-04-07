from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, selectinload

from app.core.config import settings
from app.core.enums import Role
from app.core.exceptions import BookingConflictException, NotFoundException, UnauthorizedException
from app.core.logging import get_logger
from app.db.models import BeauticianProfile, BeauticianService, Booking, BookingStatus, User
from app.schemas.booking import BookingCreateRequest, BookingListResponse, BookingResponse

logger = get_logger(__name__)

ACTIVE_STATUSES = (
    BookingStatus.REQUESTED,
    BookingStatus.ACCEPTED,
    BookingStatus.IN_PROGRESS,
)

VALID_TRANSITIONS: dict[BookingStatus, set[BookingStatus]] = {
    BookingStatus.REQUESTED: {BookingStatus.ACCEPTED, BookingStatus.CANCELLED},
    BookingStatus.ACCEPTED: {BookingStatus.IN_PROGRESS, BookingStatus.CANCELLED},
    BookingStatus.IN_PROGRESS: {BookingStatus.COMPLETED, BookingStatus.CANCELLED},
    BookingStatus.COMPLETED: set(),
    BookingStatus.CANCELLED: set(),
}


class BookingServiceManager:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_booking(self, current_user: User, payload: BookingCreateRequest) -> BookingResponse:
        if current_user.role != Role.USER:
            raise UnauthorizedException("Only users can create bookings")

        try:
            beautician_profile = await self._lock_best_beautician(
                payload.service_name,
                payload.customer_latitude,
                payload.customer_longitude,
            )
            if beautician_profile is None:
                logger.info(
                    "booking_assignment_failed",
                    customer_id=current_user.id,
                    service_name=payload.service_name,
                    reason="no_available_beautician",
                )
                raise NotFoundException("No available beautician found for the requested service")

            beautician_profile.is_available = False
            booking = Booking(
                customer_id=current_user.id,
                beautician_id=beautician_profile.user_id,
                service_name=payload.service_name,
                notes=payload.notes,
                customer_latitude=payload.customer_latitude,
                customer_longitude=payload.customer_longitude,
                status=BookingStatus.REQUESTED,
            )
            self.session.add(booking)
            await self.session.flush()
            await self.session.commit()

            result = await self.session.execute(
                select(Booking)
                .options(
                    selectinload(Booking.customer),
                    selectinload(Booking.beautician),
                )
                .where(Booking.id == booking.id)
            )
            created_booking = result.scalar_one()
            logger.info(
                "booking_created",
                booking_id=created_booking.id,
                customer_id=current_user.id,
                beautician_id=created_booking.beautician_id,
                service_name=created_booking.service_name,
            )
            return self._serialize_booking(created_booking)
        except IntegrityError as exc:
            await self.session.rollback()
            logger.warning(
                "booking_conflict",
                customer_id=current_user.id,
                service_name=payload.service_name,
                error=str(exc),
            )
            raise BookingConflictException("Concurrent booking conflict occurred, please retry") from exc

    async def update_status(self, current_user: User, booking_id: int, new_status: BookingStatus) -> BookingResponse:
        try:
            result = await self.session.execute(
                select(Booking)
                .options(selectinload(Booking.customer), selectinload(Booking.beautician))
                .where(Booking.id == booking_id)
                .with_for_update()
            )
            booking = result.scalar_one_or_none()
            if booking is None:
                raise NotFoundException("Booking not found")

            if current_user.role == Role.USER and booking.customer_id != current_user.id:
                raise UnauthorizedException("Users can only manage their own bookings")
            if current_user.role == Role.BEAUTICIAN and booking.beautician_id != current_user.id:
                raise UnauthorizedException("Beauticians can only manage assigned bookings")
            if current_user.role not in {Role.USER, Role.BEAUTICIAN, Role.ADMIN}:
                raise UnauthorizedException("Invalid role for booking update")
            if current_user.role == Role.USER and new_status != BookingStatus.CANCELLED:
                raise UnauthorizedException("Users can only cancel bookings")
            if current_user.role == Role.BEAUTICIAN and new_status == BookingStatus.REQUESTED:
                raise UnauthorizedException("Beauticians cannot move bookings back to requested")

            if new_status not in VALID_TRANSITIONS[booking.status]:
                raise BookingConflictException(
                    f"Invalid booking status transition from {booking.status.value} to {new_status.value}"
                )

            booking.status = new_status
            if new_status in {BookingStatus.COMPLETED, BookingStatus.CANCELLED}:
                profile_result = await self.session.execute(
                    select(BeauticianProfile).where(BeauticianProfile.user_id == booking.beautician_id).with_for_update()
                )
                beautician_profile = profile_result.scalar_one_or_none()
                if beautician_profile:
                    beautician_profile.is_available = True
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        logger.info("booking_status_updated", booking_id=booking_id, status=new_status.value, actor_id=current_user.id)
        return self._serialize_booking(booking)

    async def list_bookings(
        self,
        current_user: User,
        status: BookingStatus | None = None,
        page: int = 1,
        page_size: int = settings.page_size_default,
    ) -> BookingListResponse:
        if current_user.role != Role.ADMIN:
            raise UnauthorizedException("Only admins can view all bookings")

        customer_alias = aliased(User)
        beautician_alias = aliased(User)
        filters: list = []
        if status:
            filters.append(Booking.status == status)

        query = (
            select(Booking, customer_alias.full_name, beautician_alias.full_name)
            .join(customer_alias, Booking.customer_id == customer_alias.id)
            .join(beautician_alias, Booking.beautician_id == beautician_alias.id)
            .where(*filters)
            .order_by(Booking.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        count_query = select(func.count(Booking.id)).where(*filters)

        rows = (await self.session.execute(query)).all()
        total = await self.session.scalar(count_query)
        items = [
            self._serialize_booking(row[0], customer_name=row[1], beautician_name=row[2])
            for row in rows
        ]
        return BookingListResponse(items=items, total=total or 0, page=page, page_size=page_size)

    async def _lock_best_beautician(
        self,
        service_name: str,
        customer_latitude: float,
        customer_longitude: float,
    ) -> BeauticianProfile | None:
        distance_expr = (
            (BeauticianProfile.latitude - customer_latitude) * (BeauticianProfile.latitude - customer_latitude)
            + (BeauticianProfile.longitude - customer_longitude) * (BeauticianProfile.longitude - customer_longitude)
        )
        max_distance_squared = (settings.booking_search_radius_km / 111.0) ** 2

        query = (
            select(BeauticianProfile)
            .join(BeauticianProfile.user)
            .join(BeauticianProfile.services)
            .outerjoin(
                Booking,
                and_(
                    Booking.beautician_id == BeauticianProfile.user_id,
                    Booking.status.in_(ACTIVE_STATUSES),
                ),
            )
            .options(selectinload(BeauticianProfile.services))
            .where(
                User.role == Role.BEAUTICIAN,
                BeauticianProfile.is_available.is_(True),
                func.lower(BeauticianService.name) == service_name.strip().lower(),
                Booking.id.is_(None),
                distance_expr <= max_distance_squared,
            )
            .order_by(distance_expr.asc(), BeauticianProfile.updated_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        result = await self.session.execute(query)
        return result.scalars().unique().first()

    @staticmethod
    def _serialize_booking(
        booking: Booking,
        customer_name: str | None = None,
        beautician_name: str | None = None,
    ) -> BookingResponse:
        return BookingResponse(
            id=booking.id,
            customer_id=booking.customer_id,
            beautician_id=booking.beautician_id,
            customer_name=customer_name or booking.customer.full_name,
            beautician_name=beautician_name or booking.beautician.full_name,
            service_name=booking.service_name,
            notes=booking.notes,
            customer_latitude=booking.customer_latitude,
            customer_longitude=booking.customer_longitude,
            status=booking.status,
            created_at=booking.created_at,
            updated_at=booking.updated_at,
        )
