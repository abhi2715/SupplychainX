"""Shared dependency aliases for the route modules."""
from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.utils.filters import Filters, get_filters

Db = Annotated[Session, Depends(get_db)]
Flt = Annotated[Filters, Depends(get_filters)]
PageNo = Annotated[int, Query(ge=1, le=100_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]
Search = Annotated[str | None, Query(max_length=100)]
