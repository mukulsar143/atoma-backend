from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SqlEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import expression

from app.core.enums import Role
from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BookingStatus(str, Enum):
    REQUESTED = "REQUESTED"
    ACCEPTED = "ACCEPTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Role] = mapped_column(SqlEnum(Role, name="user_role"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )

    beautician_profile: Mapped["BeauticianProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    customer_bookings: Mapped[list["Booking"]] = relationship(
        back_populates="customer",
        foreign_keys="Booking.customer_id",
    )
    assigned_bookings: Mapped[list["Booking"]] = relationship(
        back_populates="beautician",
        foreign_keys="Booking.beautician_id",
    )


class BeauticianProfile(Base):
    __tablename__ = "beautician_profiles"
    __table_args__ = (
        Index("ix_beautician_profiles_is_available", "is_available"),
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_beautician_latitude"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_beautician_longitude"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=expression.true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="beautician_profile")
    services: Mapped[list["BeauticianService"]] = relationship(
        back_populates="beautician_profile",
        cascade="all, delete-orphan",
    )


class BeauticianService(Base):
    __tablename__ = "beautician_services"
    __table_args__ = (Index("ix_beautician_services_name", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    beautician_profile_id: Mapped[int] = mapped_column(
        ForeignKey("beautician_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)

    beautician_profile: Mapped["BeauticianProfile"] = relationship(back_populates="services")


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_status", "status"),
        Index(
            "uq_active_booking_per_beautician",
            "beautician_id",
            unique=True,
            postgresql_where=expression.text(
                "status IN ('REQUESTED', 'ACCEPTED', 'IN_PROGRESS')"
            ),
            sqlite_where=expression.text(
                "status IN ('REQUESTED', 'ACCEPTED', 'IN_PROGRESS')"
            ),
        ),
        CheckConstraint("customer_latitude >= -90 AND customer_latitude <= 90", name="ck_booking_customer_latitude"),
        CheckConstraint("customer_longitude >= -180 AND customer_longitude <= 180", name="ck_booking_customer_longitude"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    beautician_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    service_name: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    customer_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    customer_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[BookingStatus] = mapped_column(
        SqlEnum(BookingStatus, name="booking_status"),
        nullable=False,
        default=BookingStatus.REQUESTED,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )

    customer: Mapped["User"] = relationship(back_populates="customer_bookings", foreign_keys=[customer_id])
    beautician: Mapped["User"] = relationship(back_populates="assigned_bookings", foreign_keys=[beautician_id])
