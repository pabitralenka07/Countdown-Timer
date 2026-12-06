"""Nixie-inspired multi-event Countdown Timer GUI built with Tkinter."""

from __future__ import annotations

from datetime import datetime
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List, Optional

from alarm import AlarmPlayer
from countdown_core import (
    CountdownBreakdown,
    CountdownEvent,
    CountdownValidationError,
    EventStore,
    MAX_DISPLAY_DAYS,
    compute_countdown,
)

# Warm Nixie-tube inspired palette
BG_DARK = "#12100E"
BG_PANEL = "#1C1815"
BG_CARD = "#211C18"
BG_TUBE = "#0E0C0A"
BORDER_SUBTLE = "#382D24"
BORDER_REACHED = "#3D7A47"
NIXIE_AMBER = "#FF8C2B"
NIXIE_GLOW = "#FFB366"
NIXIE_GREEN = "#6BE38B"
TEXT_PRIMARY = "#F4EDE4"
TEXT_MUTED = "#A89B8C"
WARNING_BG = "#3B1B18"
WARNING_FG = "#FF8A7A"
INFO_BG = "#1A2E22"
INFO_FG = "#7FE39B"


class NixieUnit(tk.Frame):
    """Single Nixie-style numeric tube block with value and unit label."""

    def __init__(self, parent: tk.Widget, label_text: str, width_chars: int = 2) -> None:
        super().__init__(
            parent,
            bg=BG_TUBE,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        self.value_var = tk.StringVar(value="0" * width_chars)
        self.value_label = tk.Label(
            self,
            textvariable=self.value_var,
            font=("Menlo", 26, "bold"),
            fg=NIXIE_AMBER,
            bg=BG_TUBE,
            width=width_chars,
            anchor="center",
        )
        self.value_label.pack()

        self.unit_label = tk.Label(
            self,
            text=label_text,
            font=("Helvetica", 9, "bold"),
            fg=TEXT_MUTED,
            bg=BG_TUBE,
        )
        self.unit_label.pack(pady=(2, 0))

    def set_value(self, text: str, reached: bool = False) -> None:
        if self.value_var.get() != text:
            self.value_var.set(text)
        target_fg = NIXIE_GREEN if reached else NIXIE_AMBER
        if self.value_label.cget("fg") != target_fg:
            self.value_label.configure(fg=target_fg)


class EventCard(tk.Frame):
    """Visual card displaying one event and its live countdown timer."""

    def __init__(
        self,
        parent: tk.Widget,
        event: CountdownEvent,
        on_remove,
        show_months: bool = False,
    ) -> None:
        super().__init__(
            parent,
            bg=BG_CARD,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        self.event = event
        self._show_months = show_months
        self._last_reached: Optional[bool] = None

        header = tk.Frame(self, bg=BG_CARD)
        header.pack(fill="x", pady=(0, 10))

        title_col = tk.Frame(header, bg=BG_CARD)
        title_col.pack(side="left", fill="x", expand=True)

        self.name_label = tk.Label(
            title_col,
            text=event.name,
            font=("Helvetica", 15, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_CARD,
            anchor="w",
        )
        self.name_label.pack(fill="x")

        target_dt = event.target_datetime
        self.target_label = tk.Label(
            title_col,
            text=f"Target: {target_dt.strftime('%Y-%m-%d %H:%M:%S')} (Local)",
            font=("Helvetica", 11),
            fg=TEXT_MUTED,
            bg=BG_CARD,
            anchor="w",
        )
        self.target_label.pack(fill="x", pady=(2, 0))

        right_controls = tk.Frame(header, bg=BG_CARD)
        right_controls.pack(side="right", anchor="ne")

        self.status_badge = tk.Label(
            right_controls,
            text="ACTIVE",
            font=("Helvetica", 9, "bold"),
            fg=NIXIE_GLOW,
            bg=BG_TUBE,
            padx=8,
            pady=3,
        )
        self.status_badge.pack(side="left", padx=(0, 8))

        remove_btn = ttk.Button(
            right_controls,
            text="Remove",
            command=lambda: on_remove(self.event.id),
        )
        remove_btn.pack(side="left")

        # Nixie tubes row
        self.tubes_frame = tk.Frame(self, bg=BG_CARD)
        self.tubes_frame.pack(pady=(2, 8))

        self.months_unit = NixieUnit(self.tubes_frame, "MONTHS", width_chars=3)
        self.days_unit = NixieUnit(self.tubes_frame, "DAYS", width_chars=4)
        self.hours_unit = NixieUnit(self.tubes_frame, "HOURS", width_chars=2)
        self.minutes_unit = NixieUnit(self.tubes_frame, "MINUTES", width_chars=2)
        self.seconds_unit = NixieUnit(self.tubes_frame, "SECONDS", width_chars=2)

        self._colons: List[tk.Label] = []
        self._layout_tubes()

        self.subtitle_var = tk.StringVar(value="")
        self.subtitle_label = tk.Label(
            self,
            textvariable=self.subtitle_var,
            font=("Helvetica", 11),
            fg=TEXT_MUTED,
            bg=BG_CARD,
        )
        self.subtitle_label.pack(fill="x")

    def _layout_tubes(self) -> None:
        for widget in self.tubes_frame.winfo_children():
            widget.pack_forget()
        for colon in self._colons:
            colon.destroy()
        self._colons.clear()

        if self._show_months:
            units = [
                self.months_unit,
                self.days_unit,
                self.hours_unit,
                self.minutes_unit,
                self.seconds_unit,
            ]
            self.days_unit.value_label.configure(width=2)
        else:
            units = [
                self.days_unit,
                self.hours_unit,
                self.minutes_unit,
                self.seconds_unit,
            ]
            self.days_unit.value_label.configure(width=4)

        for idx, unit in enumerate(units):
            unit.pack(side="left")
            if idx < len(units) - 1:
                colon = tk.Label(
                    self.tubes_frame,
                    text=":",
                    font=("Menlo", 22, "bold"),
                    fg=NIXIE_GLOW,
                    bg=BG_CARD,
                    padx=4,
                )
                colon.pack(side="left")
                self._colons.append(colon)

    def set_show_months(self, show_months: bool) -> None:
        if self._show_months != show_months:
            self._show_months = show_months
            self._layout_tubes()

    def update_display(self, breakdown: CountdownBreakdown) -> None:
        reached = breakdown.reached
        if self._show_months:
            self.months_unit.set_value(f"{breakdown.months:03d}", reached=reached)
            self.days_unit.set_value(f"{breakdown.month_days:02d}", reached=reached)
            self.subtitle_var.set(
                "Event reached!"
                if reached
                else f"Total remaining: {breakdown.days} days ({breakdown.total_seconds:,} seconds)"
            )
        else:
            self.days_unit.set_value(f"{breakdown.days:04d}", reached=reached)
            self.subtitle_var.set(
                "Event reached!"
                if reached
                else (
                    f"Calendar breakdown: {breakdown.months} month(s), "
                    f"{breakdown.month_days} day(s), "
                    f"{breakdown.hours:02d}:{breakdown.minutes:02d}:{breakdown.seconds:02d}"
                )
            )

        self.hours_unit.set_value(f"{breakdown.hours:02d}", reached=reached)
        self.minutes_unit.set_value(f"{breakdown.minutes:02d}", reached=reached)
        self.seconds_unit.set_value(f"{breakdown.seconds:02d}", reached=reached)

        if self._last_reached != reached:
            self._last_reached = reached
            if reached:
                self.configure(highlightbackground=BORDER_REACHED, highlightthickness=2)
                self.status_badge.configure(text="REACHED!", fg=NIXIE_GREEN)
                self.subtitle_label.configure(fg=NIXIE_GREEN)
            else:
                self.configure(highlightbackground=BORDER_SUBTLE, highlightthickness=1)
                self.status_badge.configure(text="ACTIVE", fg=NIXIE_GLOW)
                self.subtitle_label.configure(fg=TEXT_MUTED)


class CountdownApp:
    """Main Tkinter application managing input validation, timers, alerts, and persistence."""

    def __init__(
        self,
        root: tk.Tk,
        store: Optional[EventStore] = None,
        alarm_player: Optional[AlarmPlayer] = None,
    ) -> None:
        self.root = root
        self.store = store if store is not None else EventStore()
        self.alarm_player = alarm_player if alarm_player is not None else AlarmPlayer(max_repeats=3)
        self.events: List[CountdownEvent] = self.store.load()
        self.cards: Dict[str, EventCard] = {}
        self._tick_job: Optional[str] = None

        self.root.title("Nixie Countdown Timer")
        self.root.geometry("760x700")
        self.root.minsize(640, 520)
        self.root.configure(bg=BG_DARK)

        self.show_months_var = tk.BooleanVar(value=False)
        self.persist_var = tk.BooleanVar(value=True)
        self.alarm_enabled_var = tk.BooleanVar(value=True)

        self._build_ui()
        self._rebuild_cards()
        self._tick()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        container = tk.Frame(self.root, bg=BG_DARK, padx=20, pady=18)
        container.pack(fill="both", expand=True)

        # Header
        header = tk.Frame(container, bg=BG_DARK)
        header.pack(fill="x", pady=(0, 14))

        tk.Label(
            header,
            text="COUNTDOWN TIMER",
            font=("Menlo", 20, "bold"),
            fg=NIXIE_AMBER,
            bg=BG_DARK,
        ).pack(side="left")

        mode_frame = tk.Frame(header, bg=BG_DARK)
        mode_frame.pack(side="right")

        tk.Checkbutton(
            mode_frame,
            text="Show Months Tube",
            variable=self.show_months_var,
            command=self._on_toggle_months,
            fg=TEXT_PRIMARY,
            bg=BG_DARK,
            selectcolor=BG_TUBE,
            activebackground=BG_DARK,
            activeforeground=TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 10))

        tk.Checkbutton(
            mode_frame,
            text="Save Across Sessions",
            variable=self.persist_var,
            command=self._on_toggle_persist,
            fg=TEXT_PRIMARY,
            bg=BG_DARK,
            selectcolor=BG_TUBE,
            activebackground=BG_DARK,
            activeforeground=TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 10))

        tk.Checkbutton(
            mode_frame,
            text="Alarm Sound",
            variable=self.alarm_enabled_var,
            command=self._on_toggle_alarm,
            fg=TEXT_PRIMARY,
            bg=BG_DARK,
            selectcolor=BG_TUBE,
            activebackground=BG_DARK,
            activeforeground=TEXT_PRIMARY,
        ).pack(side="left")

        # Event Input Box
        input_box = tk.Frame(
            container,
            bg=BG_PANEL,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        input_box.pack(fill="x", pady=(0, 12))

        tk.Label(
            input_box,
            text="Add New Event",
            font=("Helvetica", 13, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_PANEL,
            anchor="w",
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))

        tk.Label(
            input_box, text="Event Name *", fg=TEXT_MUTED, bg=BG_PANEL, font=("Helvetica", 11)
        ).grid(row=1, column=0, sticky="w")
        tk.Label(
            input_box,
            text="Date (YYYY-MM-DD) *",
            fg=TEXT_MUTED,
            bg=BG_PANEL,
            font=("Helvetica", 11),
        ).grid(row=1, column=1, sticky="w", padx=(10, 0))
        tk.Label(
            input_box,
            text="Time (optional, default 00:00)",
            fg=TEXT_MUTED,
            bg=BG_PANEL,
            font=("Helvetica", 11),
        ).grid(row=1, column=2, sticky="w", padx=(10, 0))

        self.name_var = tk.StringVar()
        self.date_var = tk.StringVar()
        self.time_var = tk.StringVar()

        self.name_entry = tk.Entry(
            input_box,
            textvariable=self.name_var,
            font=("Helvetica", 12),
            bg=BG_TUBE,
            fg=TEXT_PRIMARY,
            insertbackground=NIXIE_AMBER,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            highlightcolor=NIXIE_AMBER,
        )
        self.name_entry.grid(row=2, column=0, sticky="ew", ipady=6, pady=(4, 0))

        self.date_entry = tk.Entry(
            input_box,
            textvariable=self.date_var,
            font=("Menlo", 12),
            bg=BG_TUBE,
            fg=TEXT_PRIMARY,
            insertbackground=NIXIE_AMBER,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            highlightcolor=NIXIE_AMBER,
            width=14,
        )
        self.date_entry.grid(row=2, column=1, sticky="ew", padx=(10, 0), ipady=6, pady=(4, 0))

        self.time_entry = tk.Entry(
            input_box,
            textvariable=self.time_var,
            font=("Menlo", 12),
            bg=BG_TUBE,
            fg=TEXT_PRIMARY,
            insertbackground=NIXIE_AMBER,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            highlightcolor=NIXIE_AMBER,
            width=16,
        )
        self.time_entry.grid(row=2, column=2, sticky="ew", padx=(10, 0), ipady=6, pady=(4, 0))

        self.start_btn = ttk.Button(
            input_box,
            text="Start",
            command=self.on_start_clicked,
        )
        self.start_btn.grid(row=2, column=3, sticky="ew", padx=(12, 0), pady=(4, 0))

        tk.Label(
            input_box,
            text=f"Format: YYYY-MM-DD | Time: HH:MM, HH:MM:SS, or HH:MM AM/PM | Max range: {MAX_DISPLAY_DAYS} days",
            font=("Helvetica", 10),
            fg=TEXT_MUTED,
            bg=BG_PANEL,
            anchor="w",
        ).grid(row=3, column=0, columnspan=4, sticky="w", pady=(8, 0))

        input_box.columnconfigure(0, weight=3)
        input_box.columnconfigure(1, weight=2)
        input_box.columnconfigure(2, weight=2)
        input_box.columnconfigure(3, weight=1)

        # Bind Return key inside inputs to trigger Start
        for entry in (self.name_entry, self.date_entry, self.time_entry):
            entry.bind("<Return>", lambda _e: self.on_start_clicked())

        # Warning / Notification banner
        self.banner_var = tk.StringVar(value="")
        self.banner_frame = tk.Frame(container, bg=BG_DARK)
        self.banner_label = tk.Label(
            self.banner_frame,
            textvariable=self.banner_var,
            font=("Helvetica", 11, "bold"),
            fg=WARNING_FG,
            bg=BG_DARK,
            anchor="w",
            justify="left",
            wraplength=580,
            padx=12,
            pady=8,
        )
        self.banner_label.pack(side="left", fill="x", expand=True)

        self.stop_alarm_btn = ttk.Button(
            self.banner_frame,
            text="Stop Alarm",
            command=self._stop_alarm,
        )

        # Scrollable Event List
        list_outer = tk.Frame(container, bg=BG_DARK)
        list_outer.pack(fill="both", expand=True, pady=(6, 0))

        self.canvas = tk.Canvas(list_outer, bg=BG_DARK, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(list_outer, orient="vertical", command=self.canvas.yview)
        self.cards_container = tk.Frame(self.canvas, bg=BG_DARK)

        self.cards_container.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self._canvas_window = self.canvas.create_window(
            (0, 0), window=self.cards_container, anchor="nw"
        )
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfigure(self._canvas_window, width=event.width),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.empty_label = tk.Label(
            self.cards_container,
            text="No active events yet.\nEnter an event name and date above, then click Start.",
            font=("Helvetica", 12),
            fg=TEXT_MUTED,
            bg=BG_DARK,
            pady=40,
            justify="center",
        )

    def _show_banner(
        self, message: str, is_warning: bool = True, show_stop_alarm: bool = False
    ) -> None:
        self.banner_var.set(message)
        bg_color = WARNING_BG if is_warning else INFO_BG
        fg_color = WARNING_FG if is_warning else INFO_FG
        self.banner_frame.configure(bg=bg_color)
        self.banner_label.configure(bg=bg_color, fg=fg_color)
        if show_stop_alarm:
            self.stop_alarm_btn.pack(side="right", padx=(8, 10), pady=4)
        else:
            self.stop_alarm_btn.pack_forget()
        if not self.banner_frame.winfo_ismapped():
            self.banner_frame.pack(fill="x", pady=(0, 8), before=self.canvas.master)

    def _clear_banner(self) -> None:
        self.banner_var.set("")
        self.stop_alarm_btn.pack_forget()
        if self.banner_frame.winfo_ismapped():
            self.banner_frame.pack_forget()

    def _reset_entry_borders(self) -> None:
        for entry in (self.name_entry, self.date_entry, self.time_entry):
            entry.configure(highlightbackground=BORDER_SUBTLE)

    def _highlight_field(self, field: str) -> None:
        mapping = {
            "name": self.name_entry,
            "date": self.date_entry,
            "time": self.time_entry,
            "overflow": self.date_entry,
        }
        widget = mapping.get(field)
        if widget is not None:
            widget.configure(highlightbackground=WARNING_FG)
            widget.focus_set()

    def on_start_clicked(self) -> None:
        self._reset_entry_borders()
        try:
            event = CountdownEvent.create(
                name=self.name_var.get(),
                date_str=self.date_var.get(),
                time_str=self.time_var.get(),
            )
        except CountdownValidationError as exc:
            self._highlight_field(exc.field)
            self._show_banner(exc.message, is_warning=True)
            return

        self._clear_banner()
        self.events.append(event)
        self._save_if_enabled()
        self._add_card(event)

        self.name_var.set("")
        self.date_var.set("")
        self.time_var.set("")
        self.name_entry.focus_set()
        self._update_all_cards()

    def _remove_event(self, event_id: str) -> None:
        self.events = [ev for ev in self.events if ev.id != event_id]
        card = self.cards.pop(event_id, None)
        if card is not None:
            card.destroy()
        if not self.events:
            self.empty_label.pack(fill="x")
        self._save_if_enabled()

    def _add_card(self, event: CountdownEvent) -> None:
        if self.empty_label.winfo_ismapped():
            self.empty_label.pack_forget()
        card = EventCard(
            self.cards_container,
            event=event,
            on_remove=self._remove_event,
            show_months=self.show_months_var.get(),
        )
        card.pack(fill="x", pady=(0, 12))
        self.cards[event.id] = card

    def _rebuild_cards(self) -> None:
        for card in self.cards.values():
            card.destroy()
        self.cards.clear()

        if not self.events:
            self.empty_label.pack(fill="x")
        else:
            for event in self.events:
                self._add_card(event)
            self._update_all_cards()

    def _on_toggle_months(self) -> None:
        show_months = self.show_months_var.get()
        for card in self.cards.values():
            card.set_show_months(show_months)
        self._update_all_cards()

    def _on_toggle_persist(self) -> None:
        if self.persist_var.get():
            self._save_if_enabled()
            self._show_banner("Session persistence enabled (events.json).", is_warning=False)
        else:
            self._show_banner(
                "Session persistence paused. New changes will not overwrite events.json.",
                is_warning=False,
            )

    def _on_toggle_alarm(self) -> None:
        if not self.alarm_enabled_var.get():
            self._stop_alarm()

    def _ring_bell(self) -> None:
        try:
            self.root.bell()
        except tk.TclError:
            pass

    def _hide_stop_alarm_btn(self) -> None:
        self.stop_alarm_btn.pack_forget()

    def _stop_alarm(self) -> None:
        self.alarm_player.stop()
        self._hide_stop_alarm_btn()

    def _save_if_enabled(self) -> None:
        if self.persist_var.get():
            self.store.save(self.events)

    def _update_all_cards(self) -> None:
        now = datetime.now()
        newly_reached: List[CountdownEvent] = []

        for event in self.events:
            card = self.cards.get(event.id)
            if card is None:
                continue
            breakdown = compute_countdown(event.target_datetime, now=now)
            card.update_display(breakdown)
            if breakdown.reached and not event.alerted:
                event.alerted = True
                newly_reached.append(event)

        if newly_reached:
            self._save_if_enabled()
            self._trigger_reached_alerts(newly_reached)

    def _trigger_reached_alerts(self, reached_events: List[CountdownEvent]) -> None:
        names = ", ".join(ev.name for ev in reached_events)
        alarm_on = self.alarm_enabled_var.get()
        self._show_banner(
            f"Event reached: {names}!",
            is_warning=False,
            show_stop_alarm=alarm_on,
        )
        if alarm_on:
            self.alarm_player.start(
                self.root,
                on_bell_fallback=self._ring_bell,
                on_finished=self._hide_stop_alarm_btn,
            )

        def _show_popup() -> None:
            messagebox.showinfo(
                "Countdown Reached!",
                f"The countdown has reached zero for:\n\n{names}",
                parent=self.root,
            )
            self._stop_alarm()

        self.root.after_idle(_show_popup)

    def _tick(self) -> None:
        self._update_all_cards()
        self._tick_job = self.root.after(250, self._tick)

    def _on_close(self) -> None:
        if self._tick_job is not None:
            self.root.after_cancel(self._tick_job)
            self._tick_job = None
        self.alarm_player.cleanup()
        self._save_if_enabled()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    CountdownApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
