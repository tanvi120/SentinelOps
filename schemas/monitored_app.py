
from pydantic import BaseModel, Field
from typing import Optional


class MonitoredAppCreate(BaseModel):

    name: str = Field(min_length=2, max_length=150)

    health_url: str = Field(min_length=1, max_length=500)

    environment: str = Field(
        default="development",
        max_length=50
    )

    interval_seconds: int = Field(
        default=10,
        ge=5,
        le=3600
    )

    failure_threshold: int = Field(
        default=3,
        ge=1,
        le=20
    )

    timeout_seconds: float = Field(
        default=5.0,
        gt=0,
        le=60
    )

    enabled: bool = True


class MonitoredAppUpdate(BaseModel):

    name: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=150
    )

    health_url: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=500
    )

    environment: Optional[str] = Field(
        default=None,
        max_length=50
    )

    interval_seconds: Optional[int] = Field(
        default=None,
        ge=5,
        le=3600
    )

    failure_threshold: Optional[int] = Field(
        default=None,
        ge=1,
        le=20
    )

    timeout_seconds: Optional[float] = Field(
        default=None,
        gt=0,
        le=60
    )

    enabled: Optional[bool] = None
