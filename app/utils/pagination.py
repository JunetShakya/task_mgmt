import math
from typing import TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.common import PaginatedResponse, PaginationMeta

T = TypeVar("T")


async def paginate(
    db: AsyncSession,
    query: Select,
    page: int,
    page_size: int,
    response_schema,
) -> PaginatedResponse:
    """Execute a paginated query and return a PaginatedResponse."""
    # Count total rows
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    # Fetch page
    offset = (page - 1) * page_size
    paginated_query = query.offset(offset).limit(page_size)
    result = await db.execute(paginated_query)
    items = result.scalars().all()

    total_pages = max(1, math.ceil(total / page_size))

    return PaginatedResponse(
        data=[response_schema.model_validate(item) for item in items],
        meta=PaginationMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        ),
    )
