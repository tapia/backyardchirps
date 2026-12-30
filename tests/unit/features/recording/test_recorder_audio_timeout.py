"""
What the recorder does when no clip arrives.

The timeout is about the microphone going away, not about a quiet garden: clips keep
coming all night and are merely reported as empty, so nothing arriving at all means the
device is gone.
"""

import time

import pytest
from django.conf import settings
from django.core.management.base import CommandError

from backyardchirps.management.commands.run_recorder import Command


def test_a_clip_that_just_arrived_keeps_the_recorder_running() -> None:
    Command()._fail_if_the_microphone_is_gone(time.monotonic())


def test_a_gap_shorter_than_the_timeout_keeps_the_recorder_running() -> None:
    almost_timed_out = time.monotonic() - settings.RECORDING["no_audio_timeout"] + 5

    Command()._fail_if_the_microphone_is_gone(almost_timed_out)


def test_the_recorder_fails_once_no_clip_has_arrived_for_the_timeout() -> None:
    timed_out = time.monotonic() - settings.RECORDING["no_audio_timeout"]

    with pytest.raises(CommandError, match="No audio from the microphone"):
        Command()._fail_if_the_microphone_is_gone(timed_out)


def test_the_failure_says_how_long_the_microphone_was_silent() -> None:
    silent_for_a_while = time.monotonic() - settings.RECORDING["no_audio_timeout"] - 120

    with pytest.raises(CommandError) as failure:
        Command()._fail_if_the_microphone_is_gone(silent_for_a_while)

    assert f"{settings.RECORDING['no_audio_timeout'] + 120:.0f}s" in str(failure.value)
