"""Database models. Portable SQLAlchemy types only (SQLite now, PostgreSQL later)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Table, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; everything stored is UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# Model-facing garment classes understood by the try-on adapters.
TRYON_CLASSES = ("upper_body", "lower_body", "dresses")


class Store(Base):
    __tablename__ = "stores"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    tagline: Mapped[str] = mapped_column(String(200), default="")
    welcome_title: Mapped[str] = mapped_column(String(160), default="Try it on. Instantly.")
    welcome_subtitle: Mapped[str] = mapped_column(String(300), default="")
    accent_color: Mapped[str] = mapped_column(String(9), default="#C8A96A")
    logo_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    idle_timeout_seconds: Mapped[int] = mapped_column(Integer, default=120)
    show_prices: Mapped[bool] = mapped_column(Boolean, default=True)
    currency: Mapped[str] = mapped_column(String(8), default="₹")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    categories: Mapped[list[Category]] = relationship(back_populates="store", cascade="all, delete-orphan")


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("store_id", "slug"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    slug: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(80))
    tryon_class: Mapped[str] = mapped_column(String(20), default="upper_body")
    description: Mapped[str] = mapped_column(String(300), default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    store: Mapped[Store] = relationship(back_populates="categories")
    garments: Mapped[list[Garment]] = relationship(back_populates="category", cascade="all, delete-orphan")


garment_fabrics = Table(
    "garment_fabrics",
    Base.metadata,
    Column("garment_id", ForeignKey("garments.id", ondelete="CASCADE"), primary_key=True),
    Column("fabric_id", ForeignKey("fabrics.id", ondelete="CASCADE"), primary_key=True),
)


class Garment(Base):
    __tablename__ = "garments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    sku: Mapped[str] = mapped_column(String(64), default="")
    price: Mapped[str] = mapped_column(String(32), default="")
    collection: Mapped[str] = mapped_column(String(80), default="")
    details: Mapped[dict] = mapped_column(JSON, default=dict)  # e.g. {"fit": "Regular", "material": "Cotton"}
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    category: Mapped[Category] = relationship(back_populates="garments")
    variants: Mapped[list[GarmentVariant]] = relationship(
        back_populates="garment", cascade="all, delete-orphan", order_by="GarmentVariant.sort_order"
    )
    fabrics: Mapped[list[Fabric]] = relationship(secondary=garment_fabrics, back_populates="garments")


class GarmentVariant(Base):
    """A design/colour variation of a garment, each with its own product photograph (what the AI model sees)."""

    __tablename__ = "garment_variants"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    garment_id: Mapped[int] = mapped_column(ForeignKey("garments.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(80))
    color_hex: Mapped[str] = mapped_column(String(9), default="#888888")
    image_path: Mapped[str] = mapped_column(String(300))
    image_width: Mapped[int] = mapped_column(Integer, default=0)
    image_height: Mapped[int] = mapped_column(Integer, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    garment: Mapped[Garment] = relationship(back_populates="variants")


class Fabric(Base):
    """A real fabric / pattern swatch photograph uploaded by the store."""

    __tablename__ = "fabrics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16), default="fabric")  # fabric | pattern
    material: Mapped[str] = mapped_column(String(80), default="")
    description: Mapped[str] = mapped_column(String(300), default="")
    image_path: Mapped[str] = mapped_column(String(300))
    dominant_hex: Mapped[str] = mapped_column(String(9), default="#888888")
    tile_scale: Mapped[float] = mapped_column(Float, default=0.25)  # swatch width as a fraction of garment width
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    garments: Mapped[list[Garment]] = relationship(secondary=garment_fabrics, back_populates="fabrics")


class KioskSession(Base):
    """One customer visit. Holds the confirmed photograph; everything is purged when it expires."""

    __tablename__ = "kiosk_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    photo_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    photo_width: Mapped[int] = mapped_column(Integer, default=0)
    photo_height: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Jobs outlive their session as anonymous statistics (garment, timings, errors – no images, no person data):
    # when a session is purged its jobs are detached (session_id -> NULL) after their files have been deleted.
    jobs: Mapped[list[TryOnJob]] = relationship(back_populates="session", passive_deletes=True)


JOB_STATES = ("queued", "preparing", "generating", "finishing", "succeeded", "failed", "cancelled")


class TryOnJob(Base):
    __tablename__ = "tryon_jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("kiosk_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    garment_id: Mapped[int | None] = mapped_column(ForeignKey("garments.id", ondelete="SET NULL"), nullable=True)
    variant_id: Mapped[int | None] = mapped_column(ForeignKey("garment_variants.id", ondelete="SET NULL"), nullable=True)
    fabric_id: Mapped[int | None] = mapped_column(ForeignKey("fabrics.id", ondelete="SET NULL"), nullable=True)
    garment_name: Mapped[str] = mapped_column(String(200), default="")
    tryon_class: Mapped[str] = mapped_column(String(20), default="upper_body")
    provider: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[str] = mapped_column(String(16), default="queued")
    stage_message: Mapped[str] = mapped_column(String(300), default="Waiting in queue")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    garment_input_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    result_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    result_meta: Mapped[dict] = mapped_column(JSON, default=dict)
    saved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session: Mapped[KioskSession | None] = relationship(back_populates="jobs")


class ShareLink(Base):
    """QR download link. Only a hash of the random token is stored; links expire and can be revoked."""

    __tablename__ = "share_links"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("kiosk_sessions.id", ondelete="CASCADE"))
    job_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    views: Mapped[int] = mapped_column(Integer, default=0)


class EventLog(Base):
    """Operational events shown in the admin panel (AI failures, purges, provider status)."""

    __tablename__ = "event_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    level: Mapped[str] = mapped_column(String(8), default="info")
    source: Mapped[str] = mapped_column(String(40), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
