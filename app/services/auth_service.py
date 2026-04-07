from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BookingConflictException, UnauthorizedException
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, TokenResponse, UserResponse


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def signup(self, payload: SignupRequest) -> AuthResponse:
        result = await self.session.execute(select(User).where(User.email == payload.email))
        existing_user = result.scalar_one_or_none()
        if existing_user:
            raise BookingConflictException("Email is already registered")

        user = User(
            full_name=payload.full_name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            role=payload.role,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        token = create_access_token(str(user.id), user.role)
        return AuthResponse(
            user=UserResponse.model_validate(user),
            token=TokenResponse(access_token=token),
        )

    async def login(self, payload: LoginRequest) -> AuthResponse:
        result = await self.session.execute(select(User).where(User.email == payload.email))
        user = result.scalar_one_or_none()
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedException("Invalid email or password")

        token = create_access_token(str(user.id), user.role)
        return AuthResponse(
            user=UserResponse.model_validate(user),
            token=TokenResponse(access_token=token),
        )

