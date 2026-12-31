"""
The record the recorder leaves behind when the microphone stops sending audio.

The behaviour that matters is that one absence is one outage however many times the
recorder restarts inside it, and that the count survives recovery: a microphone that drops
off and comes back on its own would otherwise leave nothing for an admin to find.
"""

from datetime import datetime
from datetime import timedelta
from datetime import timezone

import pytest

from backyardchirps.features.recording import queries as recording_queries

pytestmark = pytest.mark.django_db

LOST_AT = datetime(2026, 12, 28, 14, 1, 23, tzinfo=timezone.utc)
BACK_AT = datetime(2026, 12, 28, 17, 25, 5, tzinfo=timezone.utc)


def test_a_station_that_has_always_heard_has_nothing_to_report() -> None:
    report = recording_queries.audio_outage_report()

    assert report.unacknowledged_count == 0
    assert report.last_outage is None


def test_an_outage_is_reported_from_the_moment_audio_stopped() -> None:
    recording_queries.open_audio_outage(LOST_AT)

    report = recording_queries.audio_outage_report()

    assert report.unacknowledged_count == 1
    assert report.last_outage is not None
    assert report.last_outage.started_at == LOST_AT
    assert report.last_outage.ended_at is None


def test_restarting_inside_one_absence_does_not_start_a_second_outage() -> None:
    recording_queries.open_audio_outage(LOST_AT)
    recording_queries.open_audio_outage(LOST_AT + timedelta(minutes=1))
    recording_queries.open_audio_outage(LOST_AT + timedelta(minutes=2))

    report = recording_queries.audio_outage_report()

    assert report.unacknowledged_count == 1
    assert report.last_outage is not None
    assert report.last_outage.started_at == LOST_AT


def test_the_first_clip_after_an_outage_closes_it() -> None:
    recording_queries.open_audio_outage(LOST_AT)

    recording_queries.close_audio_outage(BACK_AT)

    report = recording_queries.audio_outage_report()
    assert report.last_outage is not None
    assert report.last_outage.ended_at == BACK_AT


def test_a_recorder_that_starts_with_nothing_open_closes_nothing() -> None:
    recording_queries.close_audio_outage(BACK_AT)

    assert recording_queries.audio_outage_report().last_outage is None


def test_a_microphone_that_keeps_dropping_off_counts_every_time() -> None:
    for day in range(3):
        recording_queries.open_audio_outage(LOST_AT + timedelta(days=day))
        recording_queries.close_audio_outage(BACK_AT + timedelta(days=day))

    report = recording_queries.audio_outage_report()

    assert report.unacknowledged_count == 3
    assert report.last_outage is not None
    assert report.last_outage.started_at == LOST_AT + timedelta(days=2)


def test_clearing_the_warning_leaves_a_recovered_outage_reported_as_nothing() -> None:
    recording_queries.open_audio_outage(LOST_AT)
    recording_queries.close_audio_outage(BACK_AT)

    recording_queries.acknowledge_audio_outages()

    assert recording_queries.audio_outage_report().unacknowledged_count == 0


def test_an_outage_after_clearing_starts_a_fresh_count() -> None:
    recording_queries.open_audio_outage(LOST_AT)
    recording_queries.close_audio_outage(BACK_AT)
    recording_queries.acknowledge_audio_outages()

    recording_queries.open_audio_outage(LOST_AT + timedelta(days=1))

    assert recording_queries.audio_outage_report().unacknowledged_count == 1
