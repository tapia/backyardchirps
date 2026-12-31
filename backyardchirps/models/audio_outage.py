from django.db import models

from backyardchirps.features.recording.entity import AudioOutage


class StoredAudioOutage(models.Model):
    """
    One stretch of time the recorder spent with no audio arriving from the microphone.

    A row is opened when the recorder gives up waiting for a clip, and closed when a later
    recorder records its first one. A microphone that stays away across several restarts
    is one row, because the restarts in between never record anything.

    `acknowledged` is what makes the warning stick. Without it the server-status page could
    only warn while the recorder happened to be down, which on a microphone that drops off
    and recovers by itself is about a minute at a time: long enough to matter, far too
    short to be seen.
    """

    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    acknowledged = models.BooleanField(default=False)

    class Meta:
        verbose_name = "audio outage"
        ordering = ["-started_at"]  # noqa: RUF012

    def __str__(self) -> str:
        if self.ended_at is None:
            return f"no audio since {self.started_at:%Y-%m-%d %H:%M}"
        return f"no audio from {self.started_at:%Y-%m-%d %H:%M} to {self.ended_at:%H:%M}"

    def to_entity(self) -> AudioOutage:
        return AudioOutage(
            started_at=self.started_at,
            ended_at=self.ended_at,
        )
