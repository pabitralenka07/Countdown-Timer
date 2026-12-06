"""Unit tests for countdown_core."""

from datetime import datetime, timedelta
import io
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch
import wave

from alarm import AlarmPlayer, build_alarm_wav_bytes
from app import CountdownApp
from countdown_core import (
    CountdownEvent,
    CountdownValidationError,
    EventStore,
    MAX_DISPLAY_DAYS,
    compute_countdown,
    parse_event_datetime,
    validate_event_name,
)


class TestValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 12, 6, 11, 52, 0)

    def test_blank_event_name_raises_warning(self) -> None:
        for bad in ("", "   ", "\t\n"):
            with self.assertRaises(CountdownValidationError) as ctx:
                validate_event_name(bad)
            self.assertEqual(ctx.exception.field, "name")
            self.assertIn("blank", ctx.exception.message.lower())

    def test_valid_event_name_trims_whitespace(self) -> None:
        self.assertEqual(validate_event_name("  New Year  "), "New Year")

    def test_omitted_time_defaults_to_midnight(self) -> None:
        target = parse_event_datetime("2027-01-01", "", now=self.now)
        self.assertEqual(target, datetime(2027, 1, 1, 0, 0, 0))

        target_ws = parse_event_datetime("2027-01-01", "   ", now=self.now)
        self.assertEqual(target_ws, datetime(2027, 1, 1, 0, 0, 0))

    def test_valid_24h_and_12h_times(self) -> None:
        self.assertEqual(
            parse_event_datetime("2027-01-01", "18:45", now=self.now),
            datetime(2027, 1, 1, 18, 45, 0),
        )
        self.assertEqual(
            parse_event_datetime("2027-01-01", "09:15:30", now=self.now),
            datetime(2027, 1, 1, 9, 15, 30),
        )
        self.assertEqual(
            parse_event_datetime("2027-01-01", "12:00 AM", now=self.now),
            datetime(2027, 1, 1, 0, 0, 0),
        )
        self.assertEqual(
            parse_event_datetime("2027-01-01", "12:30 PM", now=self.now),
            datetime(2027, 1, 1, 12, 30, 0),
        )
        self.assertEqual(
            parse_event_datetime("2027-01-01", "08:05:10 pm", now=self.now),
            datetime(2027, 1, 1, 20, 5, 10),
        )

    def test_invalid_dates_raise_warning(self) -> None:
        for bad_date in ("", "2027/01/01", "01-01-2027", "2027-02-30", "2027-13-01", "abc"):
            with self.assertRaises(CountdownValidationError) as ctx:
                parse_event_datetime(bad_date, "", now=self.now)
            self.assertEqual(ctx.exception.field, "date")

    def test_invalid_times_raise_warning(self) -> None:
        for bad_time in ("25:00", "12:60", "12:00:60", "13:00 PM", "00:15 AM", "noon"):
            with self.assertRaises(CountdownValidationError) as ctx:
                parse_event_datetime("2027-01-01", bad_time, now=self.now)
            self.assertEqual(ctx.exception.field, "time")

    def test_past_datetime_raises_warning(self) -> None:
        with self.assertRaises(CountdownValidationError) as ctx:
            parse_event_datetime("2026-12-06", "11:51:59", now=self.now)
        self.assertEqual(ctx.exception.field, "date")
        self.assertIn("future", ctx.exception.message.lower())

    def test_overflow_raises_warning(self) -> None:
        too_far = self.now + timedelta(days=MAX_DISPLAY_DAYS + 1, hours=1)
        with self.assertRaises(CountdownValidationError) as ctx:
            parse_event_datetime(
                too_far.strftime("%Y-%m-%d"),
                too_far.strftime("%H:%M:%S"),
                now=self.now,
            )
        self.assertEqual(ctx.exception.field, "overflow")
        self.assertIn("overflow", ctx.exception.message.lower())

    def test_max_boundary_within_precision_succeeds(self) -> None:
        boundary = self.now + timedelta(days=MAX_DISPLAY_DAYS, hours=23, minutes=59, seconds=59)
        target = parse_event_datetime(
            boundary.strftime("%Y-%m-%d"),
            boundary.strftime("%H:%M:%S"),
            now=self.now,
        )
        bd = compute_countdown(target, now=self.now)
        self.assertFalse(bd.overflow)
        self.assertEqual(bd.days, MAX_DISPLAY_DAYS)


class TestCountdownProgression(unittest.TestCase):
    def test_seconds_minutes_hours_days_rollover(self) -> None:
        target = datetime(2026, 12, 8, 0, 0, 0)

        # At 1 day, 0 hours, 0 minutes, 0 seconds remaining
        t0 = datetime(2026, 12, 7, 0, 0, 0)
        b0 = compute_countdown(target, now=t0)
        self.assertEqual((b0.days, b0.hours, b0.minutes, b0.seconds), (1, 0, 0, 0))

        # 1 second later: days decrements 1->0, hours=23, minutes=59, seconds=59
        t1 = datetime(2026, 12, 7, 0, 0, 1)
        b1 = compute_countdown(target, now=t1)
        self.assertEqual((b1.days, b1.hours, b1.minutes, b1.seconds), (0, 23, 59, 59))

        # Verify minute rollover: 0h 1m 0s -> 1s later -> 0h 0m 59s
        b_min0 = compute_countdown(target, now=datetime(2026, 12, 7, 23, 59, 0))
        self.assertEqual((b_min0.days, b_min0.hours, b_min0.minutes, b_min0.seconds), (0, 0, 1, 0))
        b_min1 = compute_countdown(target, now=datetime(2026, 12, 7, 23, 59, 1))
        self.assertEqual((b_min1.days, b_min1.hours, b_min1.minutes, b_min1.seconds), (0, 0, 0, 59))

    def test_reached_event(self) -> None:
        target = datetime(2026, 12, 6, 12, 0, 0)
        at_target = compute_countdown(target, now=target)
        self.assertTrue(at_target.reached)
        self.assertEqual((at_target.days, at_target.hours, at_target.minutes, at_target.seconds), (0, 0, 0, 0))

        after_target = compute_countdown(target, now=target + timedelta(seconds=5))
        self.assertTrue(after_target.reached)
        self.assertEqual((after_target.days, after_target.hours, after_target.minutes, after_target.seconds), (0, 0, 0, 0))

    def test_calendar_months_and_days(self) -> None:
        now = datetime(2026, 12, 6, 12, 0, 0)
        target = datetime(2027, 2, 10, 14, 30, 15)
        bd = compute_countdown(target, now=now)
        self.assertEqual(bd.months, 2)
        self.assertEqual(bd.month_days, 4)
        self.assertEqual((bd.hours, bd.minutes, bd.seconds), (2, 30, 15))


class TestPersistence(unittest.TestCase):
    def test_save_and_load_roundtrip(self) -> None:
        now = datetime(2026, 12, 6, 11, 52, 0)
        with tempfile.TemporaryDirectory() as tmpdir:
            store = EventStore(Path(tmpdir) / "events.json")
            ev1 = CountdownEvent.create("Birthday", "2027-05-20", "19:30", now=now)
            ev2 = CountdownEvent.create("New Year", "2027-01-01", "", now=now)
            store.save([ev1, ev2])

            loaded = store.load()
            self.assertEqual(len(loaded), 2)
            self.assertEqual(loaded[0].name, "Birthday")
            self.assertEqual(loaded[0].target_datetime, datetime(2027, 5, 20, 19, 30, 0))
            self.assertEqual(loaded[1].name, "New Year")
            self.assertEqual(loaded[1].target_datetime, datetime(2027, 1, 1, 0, 0, 0))

    def test_corrupt_json_returns_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "events.json"
            path.write_text("{not valid json", encoding="utf-8")
            store = EventStore(path)
            self.assertEqual(store.load(), [])


class TestCountdownAppUI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.store = EventStore(Path(self.tmpdir.name) / "events.json")
        self.mock_alarm = MagicMock(spec=AlarmPlayer)
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = CountdownApp(self.root, store=self.store, alarm_player=self.mock_alarm)

    def tearDown(self) -> None:
        if self.app._tick_job is not None:
            self.root.after_cancel(self.app._tick_job)
            self.app._tick_job = None
        if self.root.winfo_exists():
            self.root.destroy()
        self.tmpdir.cleanup()

    def test_validation_warnings_in_ui(self) -> None:
        # Blank event name
        self.app.name_var.set("   ")
        self.app.date_var.set("2027-01-01")
        self.app.on_start_clicked()
        self.assertIn("blank", self.app.banner_var.get().lower())
        self.assertEqual(len(self.app.events), 0)

        # Invalid date
        self.app.name_var.set("Launch")
        self.app.date_var.set("2027-02-30")
        self.app.on_start_clicked()
        self.assertIn("invalid", self.app.banner_var.get().lower())
        self.assertEqual(len(self.app.events), 0)

        # Invalid time
        self.app.date_var.set("2027-01-01")
        self.app.time_var.set("99:99")
        self.app.on_start_clicked()
        self.assertIn("time", self.app.banner_var.get().lower())
        self.assertEqual(len(self.app.events), 0)

        # Overflow precision
        self.app.date_var.set("2099-01-01")
        self.app.time_var.set("")
        self.app.on_start_clicked()
        self.assertIn("overflow", self.app.banner_var.get().lower())
        self.assertEqual(len(self.app.events), 0)

    def test_multiple_events_and_persistence_and_months_toggle(self) -> None:
        future1 = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")
        future2 = (datetime.now() + timedelta(days=40)).strftime("%Y-%m-%d")

        self.app.name_var.set("Event One")
        self.app.date_var.set(future1)
        self.app.time_var.set("")
        self.app.on_start_clicked()

        self.app.name_var.set("Event Two")
        self.app.date_var.set(future2)
        self.app.time_var.set("15:30:00")
        self.app.on_start_clicked()

        self.assertEqual(len(self.app.events), 2)
        self.assertEqual(len(self.app.cards), 2)
        self.assertEqual(len(self.store.load()), 2)

        # Toggle months tube
        self.app.show_months_var.set(True)
        self.app._on_toggle_months()
        self.root.update_idletasks()
        card2 = self.app.cards[self.app.events[1].id]
        self.assertTrue(card2._show_months)

        # Remove first event
        first_id = self.app.events[0].id
        self.app._remove_event(first_id)
        self.assertEqual(len(self.app.events), 1)
        self.assertEqual(len(self.store.load()), 1)

    def test_event_reached_alert(self) -> None:
        past_event = CountdownEvent(
            id="ev-reached",
            name="Finish Line",
            target_iso=(datetime.now() - timedelta(seconds=1)).isoformat(timespec="seconds"),
            created_at_iso=datetime.now().isoformat(timespec="seconds"),
            alerted=False,
        )
        self.app.events.append(past_event)
        self.app._add_card(past_event)

        with patch("app.messagebox.showinfo") as mock_info:
            self.app._update_all_cards()
            self.root.update()
            self.assertTrue(past_event.alerted)
            self.assertIn("finish line", self.app.banner_var.get().lower())
            mock_info.assert_called_once()
            self.mock_alarm.start.assert_called_once()
            self.mock_alarm.stop.assert_called_once()

    def test_alarm_muted_does_not_ring(self) -> None:
        self.app.alarm_enabled_var.set(False)
        past_event = CountdownEvent(
            id="ev-muted",
            name="Silent Finish",
            target_iso=(datetime.now() - timedelta(seconds=1)).isoformat(timespec="seconds"),
            created_at_iso=datetime.now().isoformat(timespec="seconds"),
            alerted=False,
        )
        self.app.events.append(past_event)
        self.app._add_card(past_event)

        with patch("app.messagebox.showinfo"):
            self.app._update_all_cards()
            self.root.update()
            self.mock_alarm.start.assert_not_called()


class TestAlarm(unittest.TestCase):
    def test_build_alarm_wav_bytes_produces_valid_pcm_wav(self) -> None:
        data = build_alarm_wav_bytes()
        with wave.open(io.BytesIO(data), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), 22050)
            self.assertGreater(wf.getnframes(), 10000)

    def test_alarm_player_fallback_and_cleanup(self) -> None:
        root = tk.Tk()
        root.withdraw()
        try:
            player = AlarmPlayer(max_repeats=2)
            bell_calls: list[int] = []
            finished: list[bool] = []
            with patch.object(player, "_find_player_cmd", return_value=None), patch(
                "alarm.sys.platform", "linux"
            ):
                player.start(
                    root,
                    on_bell_fallback=lambda: bell_calls.append(1),
                    on_finished=lambda: finished.append(True),
                )
                self.assertTrue(player.is_playing)
                self.assertEqual(len(bell_calls), 1)
                player.stop()
                self.assertFalse(player.is_playing)
            player.cleanup()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
