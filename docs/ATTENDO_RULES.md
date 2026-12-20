# 1337 Attendo Domain Rules

This document records how **1337 Attendo** (`attendo.1337.ma`) actually works and how `xattendo-widget` must model and display Attendo periods.

> **Core rule:** An Attendo period is **7 counted days**, **NOT** a 7-day calendar week. It can span more than a calendar week whenever a student skips days.

---

## 1. Day Types in Attendo

| Day type | How it happens on campus | Uses 1 of 7 counted days? | Hours added to 30h period target? | Appears in Attendo `daily` list? |
| --- | --- | --- | --- | --- |
| **Counted day** | Student scans **at least 1 meal** on campus (even with `0h` on a PC) | **Yes** (`counted: true`) | **Yes** | Yes (after midnight) |
| **Uncounted day (bonus day)** | Student logs hours on a campus PC **without eating any meal** | **No** (`counted: false`) | **Yes, automatically** | Yes (after midnight) |
| **Absent / skipped day** | No meal scan and no PC login | **No** | No (`0h`) | **No** (omitted completely) |

- **Manual "Include" button on Attendo:** A student can manually confirm an uncounted day on Attendo to convert it from `counted: false` into `counted: true`. Even without clicking "Include", its logged hours already count toward the period total.
- **Example of a 0h counted day:** A student eats 3 meals on campus on Saturday `Dec 19` without logging into a cluster PC → Attendo records `Dec 19`, `3 meals`, `0h`, `✓ Counted`.

---

## 2. Period Lifecycle (Start, Progress, Close)

1. **Closing condition:** A period closes **only after 7 counted days** (`counted_days == 7`).
   - Reaching `30h` early (for example, `30h` in 5 counted days) does **not** close the period. Days 6 and 7 are still part of the same period (even with `0h`).
   - Extra hours above `30h` do **not** carry over to the next period.
2. **Starting condition (next period):**
   - After a period closes with 7 counted days (say on `Dec 10`), if the student stays home until `Dec 16`, the next period starts on **`Dec 16`** — the first active day they come back — **NOT** `Dec 11` (`last_end + 1 day`) and **NOT** a fixed calendar weekday.
3. **`weekStart` / `weekEnd` in Attendo's payload:**
   - For an open period (`counted_days < 7`), `weekStart` is the first recorded day and `weekEnd` is the **latest recorded day so far** (for example, `Dec 11 – Dec 19` on `Dec 20` with 4/7 counted days), NOT a fixed `weekStart + 6 days` calendar window.

---

## 3. Today & Daily Hours Rules

- **Midnight rollover (`Africa/Casablanca`):** Today does **not** appear as a row in Attendo's attendance history (`daily` list) until after midnight (the next day).
- **Live intra-day fields:** During the day, Attendo exposes:
  - `todayHours`: official net active hours from closed sessions today (**screen-lock time excluded**).
  - `todayHoursEstimation`: gross session estimate (**includes screen-lock time** — must never inflate active net time).
- **Exact minutes, no rounding:** Attendo records exact active hours and minutes (e.g., `4h 7m`, `9h 3m`, `1h 24m`) and excludes screen-lock time. It does **not** round each day to whole hours.
- **Default target:** `30h` per 7-counted-day period (or the target parsed from Attendo's profile page, with a `30h` minimum floor).

---

## 4. Real-World Example (Gaps Between Counted Days)

Suppose today is **Sunday, Dec 20**, and Attendo shows `Current period · 4/7 days counted · 14h 36m`:

- `Dec 11` (Fri) — `4h 7m`, 3 meals → `✓ Counted` (Slot 1)
- `Dec 12` (Sat) — `9h 3m`, 3 meals → `✓ Counted` (Slot 2)
- `Dec 13` (Sun) — `1h 24m`, 2 meals → `✓ Counted` (Slot 3)
- `Dec 14`–`Dec 18` — student did not come to campus (omitted by Attendo)
- `Dec 19` (Sat) — `0h`, 3 meals → `✓ Counted` (Slot 4)
- `Dec 20` (Sun, today) — `5h 13m` live active time → **Day 5 of 7** (Slot 5)
- Remaining open slots → **D6**, **D7** (Slots 6 and 7)

---

## 5. How `xattendo-widget` Must Display & Plan Periods

1. **Never assume 7 consecutive calendar days.**
   - Never compute 7-bar labels with `(start_wd + i) % 7` or match Attendo days via `start_date + timedelta(days=i)`.
2. **Popup 7-bar strip (`CountedDaysBar`):**
   - Strictly shows the **7 counted-day slots**:
     - Past counted days from `current_period.days` (`counted == True`) in chronological order, each using its **real weekday** (e.g., `Fri`, `Sat`, `Sun`, `Sat`).
     - Today (when fewer than 7 prior counted days exist) using **today's real weekday** (e.g., `Sun`) and live active hours.
     - Remaining empty future slots labeled generically as **`D6`**, **`D7`** (etc.) with `—` hours — never guessed calendar weekdays.
   - Hovering a bar shows the **exact date** for real days (e.g., `Sat, Dec 19 · 0h · Counted`) and slot status for future slots (`D6 · — · Upcoming`).
3. **Uncounted (bonus) days:**
   - Kept **outside** the 7 counted-day bars.
   - Their hours are still included in the period total, and they are displayed as bonus days in Settings → Goals and in History.
4. **Settings → Goals "Off day":**
   - Means `0h` logged on one of the 7 counted days (for example, still eating on campus that day), so remaining hours redistribute across the other working slots.
5. **Synthesized new period after a closed 7/7 period:**
   - When the latest Attendo period already has `7/7` counted days and `today > last_end`, the new period starts on **`today`** (Day 1 of 7), NOT `last_end + 1 day`.
