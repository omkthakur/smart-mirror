"""Model-agnostic virtual try-on adapter interface.

Every concrete adapter performs *real* inference (local GPU worker or a hosted commercial API). There is
deliberately no demo/mock adapter in the application: if no provider is available the job fails with an
explanatory error instead of returning a fabricated picture.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field

from PIL import Image


@dataclass
class TryOnInput:
    person: Image.Image
    garment: Image.Image
    tryon_class: str  # upper_body | lower_body | dresses
    garment_description: str = ""
    seed: int | None = None


@dataclass
class TryOnOutput:
    image: Image.Image
    meta: dict = field(default_factory=dict)


@dataclass
class ProviderStatus:
    name: str
    label: str
    available: bool
    reason: str
    licence: str
    commercial_use: bool
    kind: str  # local-gpu | hosted-api
    details: dict = field(default_factory=dict)


class TryOnError(Exception):
    def __init__(self, message: str, *, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


ProgressFn = Callable[[str], None]


class TryOnAdapter(ABC):
    name: str
    label: str
    licence: str
    commercial_use: bool
    kind: str

    @abstractmethod
    def status(self) -> ProviderStatus: ...

    @abstractmethod
    def run(self, inp: TryOnInput, progress: ProgressFn) -> TryOnOutput: ...
