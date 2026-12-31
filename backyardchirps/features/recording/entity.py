from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RecorderStartupSettings:
    """
    Everything the recorder is built from and cannot change afterwards: the microphone it
    opens, and the three values the analyzer is compiled with.

    The recorder takes a copy of this when it starts and compares it against the stored
    settings on every clip, which is how it notices a change it would otherwise never
    see. Nothing else it uses is cached, so nothing else belongs here.
    """

    audio_device: int | None
    latitude: float
    longitude: float
    min_confidence: float


@dataclass(frozen=True)
class AudioOutage:
    """
    One stretch of time the recorder spent with no audio arriving from the microphone.

    It opens when the recorder gives up waiting for a clip and closes when a later one
    records its first. `ended_at` is None while it is still going on, which includes the
    case where the microphone never came back.
    """

    started_at: datetime
    ended_at: datetime | None


@dataclass(frozen=True)
class AudioOutageReport:
    """
    What the server-status page says about the microphone.

    The count is of outages an admin has not cleared yet, which is the number that matters:
    a microphone that drops off every few hours reads as one warning with a growing count,
    rather than a warning that is only visible while the recorder happens to be down.
    """

    unacknowledged_count: int
    last_outage: AudioOutage | None
