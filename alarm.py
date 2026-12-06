"""Standard-library audio alarm synthesis and cross-platform playback."""

from __future__ import annotations

import io
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from typing import Callable, Optional
import wave


def build_alarm_wav_bytes(sample_rate: int = 22050) -> bytes:
    """Synthesize a short, pleasant 3-note chime WAV in memory."""
    notes_hz = [880.0, 1108.73, 1318.51]  # A5 - C#6 - E6
    note_duration = 0.14
    gap_duration = 0.06
    tail_silence = 0.35
    amplitude = 0.32

    frames = bytearray()

    def append_silence(seconds: float) -> None:
        count = int(sample_rate * seconds)
        frames.extend(b"\x00\x00" * count)

    for freq in notes_hz:
        total_samples = int(sample_rate * note_duration)
        fade_samples = max(1, int(sample_rate * 0.02))
        for i in range(total_samples):
            env = 1.0
            if i < fade_samples:
                env = i / fade_samples
            elif i > total_samples - fade_samples:
                env = (total_samples - i) / fade_samples
            sample = math.sin(2.0 * math.pi * freq * (i / sample_rate))
            pcm = int(max(-1.0, min(1.0, sample * env * amplitude)) * 32767)
            frames.extend(struct.pack("<h", pcm))
        append_silence(gap_duration)

    append_silence(tail_silence)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return buf.getvalue()


class AlarmPlayer:
    """Plays a short repeating alarm sound without blocking the Tkinter UI."""

    def __init__(self, max_repeats: int = 3) -> None:
        self.max_repeats = max_repeats
        self._wav_path: Optional[Path] = None
        self._proc: Optional[subprocess.Popen] = None
        self._after_id: Optional[str] = None
        self._root = None
        self._bell_fallback: Optional[Callable[[], None]] = None
        self._remaining_rings = 0
        self._active = False
        self._on_finished: Optional[Callable[[], None]] = None

    @property
    def is_playing(self) -> bool:
        return self._active

    def _ensure_wav_file(self) -> Path:
        if self._wav_path is None or not self._wav_path.exists():
            fd, raw_path = tempfile.mkstemp(prefix="countdown_alarm_", suffix=".wav")
            with open(fd, "wb") as fh:
                fh.write(build_alarm_wav_bytes())
            self._wav_path = Path(raw_path)
        return self._wav_path

    def start(
        self,
        root,
        on_bell_fallback: Optional[Callable[[], None]] = None,
        on_finished: Optional[Callable[[], None]] = None,
    ) -> None:
        """Start playing the small alarm (non-blocking)."""
        self.stop()
        self._root = root
        self._bell_fallback = on_bell_fallback
        self._on_finished = on_finished
        self._remaining_rings = max(1, self.max_repeats)
        self._active = True
        self._play_next_ring()

    def _find_player_cmd(self, wav_path: Path) -> Optional[list[str]]:
        if sys.platform == "darwin" and shutil.which("afplay"):
            return ["afplay", str(wav_path)]
        for candidate in ("paplay", "aplay"):
            if shutil.which(candidate):
                return [candidate, str(wav_path)]
        return None

    def _play_next_ring(self) -> None:
        if not self._active or self._remaining_rings <= 0:
            self._finish()
            return

        self._remaining_rings -= 1

        if sys.platform == "win32":
            try:
                import winsound

                wav_path = self._ensure_wav_file()
                winsound.PlaySound(
                    str(wav_path),
                    winsound.SND_FILENAME | winsound.SND_ASYNC,
                )
                if self._root is not None:
                    self._after_id = self._root.after(1100, self._play_next_ring)
                return
            except Exception:
                pass

        try:
            wav_path = self._ensure_wav_file()
            cmd = self._find_player_cmd(wav_path)
            if cmd is not None:
                self._proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self._poll_process()
                return
        except OSError:
            self._proc = None

        # Fallback: pulse Tkinter system bell
        if self._bell_fallback is not None:
            self._bell_fallback()
        if self._root is not None and self._remaining_rings > 0:
            self._after_id = self._root.after(700, self._play_next_ring)
        else:
            self._finish()

    def _poll_process(self) -> None:
        if not self._active:
            return
        if self._proc is not None and self._proc.poll() is None:
            if self._root is not None:
                self._after_id = self._root.after(120, self._poll_process)
            return
        self._proc = None
        if self._remaining_rings > 0 and self._root is not None:
            self._after_id = self._root.after(200, self._play_next_ring)
        else:
            self._finish()

    def _finish(self) -> None:
        self._active = False
        self._after_id = None
        self._proc = None
        cb = self._on_finished
        self._on_finished = None
        if cb is not None:
            cb()

    def stop(self) -> None:
        """Immediately stop any active alarm playback."""
        self._active = False
        self._remaining_rings = 0
        self._on_finished = None

        if self._after_id is not None and self._root is not None:
            try:
                self._root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

        if self._proc is not None:
            try:
                if self._proc.poll() is None:
                    self._proc.terminate()
            except OSError:
                pass
            self._proc = None

        if sys.platform == "win32":
            try:
                import winsound

                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass

    def cleanup(self) -> None:
        """Stop playback and remove any temporary alarm WAV file."""
        self.stop()
        if self._wav_path is not None:
            try:
                self._wav_path.unlink(missing_ok=True)
            except OSError:
                pass
            self._wav_path = None
