from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Optional, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    has_next: bool


@dataclass(frozen=True)
class PageParams:
    page: int
    page_size: int
    offset: Optional[int] = None

    @property
    def skip(self) -> int:
        if self.offset is not None:
            return self.offset
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


def pagination_params(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
) -> tuple[int, int]:
    return skip, limit


def page_pagination_params(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


def page_or_offset_pagination_params(
    page: Optional[int] = Query(default=None, ge=1),
    page_size: Optional[int] = Query(default=None, ge=1, le=200),
    skip: Optional[int] = Query(default=None, ge=0),
    limit: Optional[int] = Query(default=None, ge=1, le=200),
) -> PageParams:
    if page is not None or page_size is not None:
        return PageParams(page=page or 1, page_size=page_size or limit or 25)

    if skip is not None or limit is not None:
        resolved_skip = skip or 0
        resolved_limit = limit or 100
        return PageParams(
            page=(resolved_skip // resolved_limit) + 1,
            page_size=resolved_limit,
            offset=resolved_skip,
        )

    return PageParams(page=1, page_size=25)


def build_page(items: list[T], *, total: int, params: PageParams) -> Page[T]:
    return Page(
        items=items,
        total=total,
        page=params.page,
        page_size=params.page_size,
        has_next=params.skip + len(items) < total,
    )
