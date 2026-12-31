"""
What the recorder does when no clip arrives.

The timeout is about the microphone going away, not about a quiet garden: clips keep
coming all night and are merely reported as empty, so nothing arriving at all means the
device is gone.
"""

import sys
import time
from types import ModuleType

import pytest
from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError


@pytest.fixture
def recorder_command(monkeypatch: pytest.MonkeyPatch) -> BaseCommand:
    """
    The run_recorder command, built with sounddevice stood in for.

    The command imports the recorder, the recorder imports sounddevice, and that loads
    PortAudio, which refuses to start on a machine with no sound server. CI is such a
    machine, and installing the library there does not help: it is the audio server that
    is missing, not the library. Nothing below goes near a microphone anyway, since the
    timeout is decided from a clock reading.
    """
    monkeypatch.setitem(sys.modules, "sounddevice", ModuleType("sounddevice"))

    from backyardchirps.management.commands.run_recorder import Command

    return Command()


def test_a_clip_that_just_arrived_keeps_the_recorder_running(recorder_command: BaseCommand) -> None:
    recorder_command._fail_if_the_microphone_is_gone(time.monotonic())


def test_a_gap_shorter_than_the_timeout_keeps_the_recorder_running(recorder_command: BaseCommand) -> None:
    almost_timed_out = time.monotonic() - settings.RECORDING["no_audio_timeout"] + 5

    recorder_command._fail_if_the_microphone_is_gone(almost_timed_out)


def test_the_recorder_fails_once_no_clip_has_arrived_for_the_timeout(recorder_command: BaseCommand) -> None:
    timed_out = time.monotonic() - settings.RECORDING["no_audio_timeout"]

    with pytest.raises(CommandError, match="No audio from the microphone"):
        recorder_command._fail_if_the_microphone_is_gone(timed_out)


def test_the_failure_says_how_long_the_microphone_was_silent(recorder_command: BaseCommand) -> None:
    silent_for_a_while = time.monotonic() - settings.RECORDING["no_audio_timeout"] - 120

    with pytest.raises(CommandError) as failure:
        recorder_command._fail_if_the_microphone_is_gone(silent_for_a_while)

    assert f"{settings.RECORDING['no_audio_timeout'] + 120:.0f}s" in str(failure.value)
