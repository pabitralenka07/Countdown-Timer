<div align="center">

# 🚀 Nixie Countdown Timer

**A zero-dependency Python desktop countdown timer with Nixie-tube styling, multi-event tracking, session persistence, and a synthesized chime alarm.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-brightgreen)](#%EF%B8%8F-tech-stack)
[![Tests](https://img.shields.io/badge/Tests-20%20passing-success)](#-testing)

</div>

---

## 📑 Table of Contents

- [📖 About the Project](#-about-the-project)
- [✨ Features](#-features)
- [🛠️ Tech Stack](#%EF%B8%8F-tech-stack)
- [📸 Screenshots / Demo](#-screenshots--demo)
- [📂 Project Structure](#-project-structure)
- [⚙️ Getting Started](#%EF%B8%8F-getting-started)
- [🧪 Testing](#-testing)
- [📡 Usage & API Reference](#-usage--api-reference)
- [🗺️ Roadmap](#%EF%B8%8F-roadmap)
- [🤝 Contributing](#-contributing)
- [📄 License](#-license)
- [👤 Author & Acknowledgments](#-author--acknowledgments)

---

## 📖 About the Project

**Nixie Countdown Timer** is a lightweight desktop application built entirely with Python's standard library. It tracks upcoming milestones—such as birthdays, launches, holidays, and deadlines—with a warm amber Nixie-tube-inspired display that ticks down live every second.

Unlike web-based countdown tools that rely on third-party date libraries or cloud accounts, this app computes all date/time breakdowns, calendar month differences, input validations, and local persistence using built-in Python modules (`datetime`, `calendar`, `tkinter`, `json`, and `wave`).

---

## ✨ Features

- 🕰️ **Nixie-Tube Visual Display** — Dark glass tube cards with warm amber digits (`DAYS : HOURS : MINUTES : SECONDS`) that switch to green when reached.
- 📅 **Calendar Months Mode** — Toggle **Show Months Tube** to view `MONTHS : DAYS : HOURS : MINUTES : SECONDS`, or keep the compact calendar breakdown subtitle below the days display.
- ⏱️ **Flexible Time Input** — Supports 24-hour (`HH:MM`, `HH:MM:SS`) and 12-hour (`HH:MM AM/PM`) formats; omitting the time defaults to local midnight (`00:00:00`).
- ⚠️ **Smart Input Validation** — Inline warning banners and field highlights catch blank event names, invalid calendar dates, malformed times, past dates, and overflow beyond `9999` days.
- 📋 **Multiple Simultaneous Events** — Add, monitor, and remove any number of countdown cards in a scrollable list.
- 💾 **Session Persistence** — Automatically saves and restores events in a local `events.json` file (toggleable via **Save Across Sessions**).
- 🔔 **Synthesized Alarm & Alerts** — Plays a synthesized 3-note chime WAV (`A5 → C#6 → E6`) up to 3 times when an event reaches zero, paired with a popup dialog, banner notification, **Stop Alarm** button, and mute toggle.

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **GUI / Frontend** | `tkinter`, `ttk` | Desktop window, Nixie digit cards, scrollable canvas, dialogs |
| **Core Logic** | `datetime`, `calendar`, `re`, `math`, `dataclasses` | Date/time parsing, validation, overflow checks, countdown math |
| **Audio** | `wave`, `struct`, `subprocess`, `shutil`, `tempfile` | In-memory WAV chime synthesis & cross-platform playback (`afplay` / `winsound` / `paplay` / `aplay` / bell fallback) |
| **Storage** | `json`, `pathlib`, `uuid` | Local persistence in `events.json` |
| **Testing** | `unittest`, `unittest.mock` | Unit and headless Tkinter UI integration tests |

> No third-party packages or `pip install` steps are required.

---

## 📸 Screenshots / Demo

> **TODO:** Add screenshots or a screen recording of the running app inside a `docs/` folder (for example, `docs/screenshot-main.png`) and update the image paths below.

| Main Window (Active Countdowns) | Event Reached & Alarm State |
| :---: | :---: |
| *TODO: `![Main Window](docs/screenshot-main.png)`* | *TODO: `![Alarm Alert](docs/screenshot-reached.png)`* |

---

## 📂 Project Structure

```text
Countdown-Timer/
├── app.py               # Tkinter GUI, Nixie tube cards, event loop, and alert wiring
├── countdown_core.py    # Input validation, datetime parsing, countdown math, JSON store
├── alarm.py             # Standard-library WAV chime generator and async audio player
├── test_countdown.py    # Unit tests and mocked Tkinter UI integration tests (20 tests)
├── .gitignore           # Excludes __pycache__, *.py[cod], .DS_Store, and local events.json
├── LICENSE              # MIT License
└── README.md            # Project documentation
```

*Note: `events.json` is created automatically in the project root at runtime when **Save Across Sessions** is enabled.*

---

## ⚙️ Getting Started

### ✅ Prerequisites

- **Python 3.10+** (verified on Python `3.14.3`) with **Tkinter** included:
  - **macOS**: Included with python.org installers or Homebrew (`brew install python-tk`). Uses built-in `afplay` for alarm playback.
  - **Windows**: Included with standard Python installer. Uses built-in `winsound`.
  - **Linux**: Install `python3-tk` if not bundled (e.g., `sudo apt install python3-tk`). Uses `paplay` or `aplay` when available, falling back to the system bell.

Verify Tkinter is available:

```bash
python3 -c "import tkinter; print('tkinter ready')"
```

### 📥 Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/pabitralenka07/Countdown-Timer.git
   ```

2. Navigate into the project directory:

   ```bash
   cd Countdown-Timer
   ```

*(No virtual environment or `pip install` is required because the project uses only the Python standard library.)*

### 🔑 Environment Variables

This application does not require any environment variables or `.env` configuration.

### ▶️ Running the Project

Launch the desktop application:

```bash
python3 app.py
```

*(This is a standalone local GUI application, so there are no separate development or production servers.)*

---

## 🧪 Testing

The project includes a `unittest` suite covering input validation, rollover math across seconds/minutes/hours/days/months, JSON persistence, WAV chime synthesis, and Tkinter UI behavior.

Run all tests with:

```bash
python3 -m unittest -v test_countdown.py
```

Expected result: `Ran 20 tests ... OK`.

---

## 📡 Usage & API Reference

### GUI Input Rules

| Field | Required | Accepted Formats | Notes |
| :--- | :--- | :--- | :--- |
| **Event Name** | Yes | Any non-blank text | Leading/trailing whitespace is trimmed |
| **Date** | Yes | `YYYY-MM-DD` | Must be a valid calendar date in the future (max `9999` days ahead) |
| **Time** | No | `HH:MM`, `HH:MM:SS`, `HH:MM AM/PM`, `HH:MM:SS AM/PM` | Blank defaults to `00:00:00` (local midnight) |

<details>
<summary><strong>📚 Core Python Module Reference (<code>countdown_core.py</code> &amp; <code>alarm.py</code>)</strong></summary>

| Symbol | Module | Description |
| :--- | :--- | :--- |
| `CountdownEvent.create(name, date_str, time_str="", now=None)` | `countdown_core.py` | Validates inputs and creates a `CountdownEvent` instance |
| `parse_event_datetime(date_str, time_str="", now=None)` | `countdown_core.py` | Parses date/time strings and raises `CountdownValidationError` on invalid/past/overflowing values |
| `compute_countdown(target, now=None)` | `countdown_core.py` | Returns a `CountdownBreakdown` with `days`, `hours`, `minutes`, `seconds`, `months`, `month_days`, `reached`, and `overflow` |
| `EventStore(file_path=None)` | `countdown_core.py` | Loads and saves `CountdownEvent` lists to JSON (defaults to `events.json`) |
| `build_alarm_wav_bytes(sample_rate=22050)` | `alarm.py` | Synthesizes a mono 16-bit PCM WAV chime in memory |
| `AlarmPlayer(max_repeats=3)` | `alarm.py` | Non-blocking alarm playback controller with `start()`, `stop()`, and `cleanup()` |

```python
from datetime import datetime
from countdown_core import CountdownEvent, compute_countdown

event = CountdownEvent.create("New Year", "2027-01-01")
remaining = compute_countdown(event.target_datetime, now=datetime.now())
print(f"{remaining.days}d {remaining.hours:02d}h {remaining.minutes:02d}m {remaining.seconds:02d}s")
```

</details>

---

## 🗺️ Roadmap

- [ ] Add custom alarm tone / repeat count selector in the UI
- [ ] Add ability to edit an existing event's name or target time in place
- [ ] Add recurring annual events (birthdays & anniversaries)
- [ ] Package standalone executables (macOS `.app` / Windows `.exe`) via GitHub Releases
- [ ] Add GitHub Actions workflow to run `unittest` automatically on push

---

## 🤝 Contributing

Contributions are welcome!

1. Fork the repository.
2. Create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Make your changes and verify all tests pass:
   ```bash
   python3 -m unittest -v test_countdown.py
   ```
4. Commit your changes:
   ```bash
   git commit -m "Add your feature description"
   ```
5. Push to your branch and open a Pull Request.

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for full details.

---

## 👤 Author & Acknowledgments

- **Author:** Pabitra Lenka — [@pabitralenka07](https://github.com/pabitralenka07) <!-- TODO: Add email or portfolio link if desired -->
- **Acknowledgments:**
  - Visual aesthetic inspired by analog Nixie-tube countdown clocks ([Nixieshop](https://nixieshop.com/)).
  - Built for the **Tier 1 Beginner Countdown Timer** project specification using pure Python.
