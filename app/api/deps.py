from typing import Annotated

from fastapi import Depends, Query

from app.core.config import settings
from app.schemas.common import PaginationParams


def get_pagination_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=settings.page_size_max)] = settings.page_size_default,
) -> PaginationParams:
    return PaginationParams(page=page, page_size=page_size)

