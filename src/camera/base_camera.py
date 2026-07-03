"""Camera adapter contracts."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CameraFrame:
    image: np.ndarray
    frame_number: int
    timestamp_ns: int


class BaseCamera(ABC):
    @abstractmethod
    def open(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def close(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def grab_frame(self) -> CameraFrame:
        raise NotImplementedError

