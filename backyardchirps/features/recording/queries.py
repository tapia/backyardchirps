from datetime import datetime

from backyardchirps.features.recording.entity import AudioOutageReport
from backyardchirps.models.audio_outage import StoredAudioOutage


def open_audio_outage(started_at: datetime) -> None:
    """
    Record that the microphone stopped sending audio.

    Does nothing when an outage is already open. A microphone that stays away is one
    outage however many times the recorder tries to start in the meantime, and the time it
    went away is the first one, not the time of the latest attempt.
    """
    if StoredAudioOutage.objects.filter(ended_at__isnull=True).exists():
        return
    StoredAudioOutage.objects.create(started_at=started_at)


def close_audio_outage(ended_at: datetime) -> None:
    """
    Record that audio is arriving again. Does nothing when no outage is open, which is the
    normal case: a recorder that starts after a deploy or a settings change has nothing to
    close.
    """
    StoredAudioOutage.objects.filter(ended_at__isnull=True).update(ended_at=ended_at)


def audio_outage_report() -> AudioOutageReport:
    """
    How many outages are waiting to be cleared, and the most recent one.
    """
    row = StoredAudioOutage.objects.first()
    return AudioOutageReport(
        unacknowledged_count=StoredAudioOutage.objects.filter(acknowledged=False).count(),
        last_outage=row.to_entity() if row is not None else None,
    )


def acknowledge_audio_outages() -> None:
    """
    Clear the warning. The rows stay, so the next outage starts a fresh count rather than
    reviving the ones an admin has already seen.
    """
    StoredAudioOutage.objects.filter(acknowledged=False).update(acknowledged=True)
