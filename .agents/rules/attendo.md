---
trigger: always_on
description: 1337 Attendo period, counted-day, uncounted-day, and UI slot rules for xattendo-widget
---

# 1337 Attendo Domain Invariants

Always follow these Attendo rules when editing period logic, parsers, planners, or UI in `xattendo-widget` (full reference: `docs/ATTENDO_RULES.md`):

1. **7 counted days, NOT a 7-day calendar week:** A period closes only after **7 counted days** (`counted=True`), even if it spans more than 7 calendar days or reaches 30h early. Extra hours above 30h do not carry over.
2. **What makes a day counted vs uncounted vs absent:**
   - **Counted (`counted=True`):** Eating at least 1 meal on campus (consumes 1 of the 7 slots, even with `0h` on a PC).
   - **Uncounted / bonus (`counted=False`):** PC hours with no meal. Does **not** consume 1 of the 7 slots, and its hours **automatically add to the 30h period total**. (Clicking "Include" on Attendo converts it into a counted day.)
   - **Absent:** No meal and no PC login → omitted by Attendo; the period pauses.
3. **Period start & end dates:**
   - After a 7/7 period closes, the next period starts on the **first active day** the student returns (use `today` when synthesizing a fresh Day 1 period), **never** `previous.end + 1 day` or a fixed weekday.
   - For an open period, Attendo's `weekEnd` is only the latest recorded day so far, not a 7-day calendar end date.
4. **Today & hours:**
   - Today does not appear in Attendo's `daily` history list until after midnight (`Africa/Casablanca`).
   - Attendo records exact active minutes with screen-lock time excluded (no whole-hour rounding).
5. **7-bar popup widget (`CountedDaysBar`):**
   - Never generate labels with `(start_wd + i) % 7` or index slots by `start_date + timedelta(days=i)`.
   - Populate the 7 slots from actual `counted=True` days in chronological order (real weekdays), followed by Today (real weekday), followed by generic future slot labels (`D6`, `D7`, etc.) — never guessed future weekdays.
   - Show exact dates on hover for real days. Keep uncounted (bonus) days outside the 7 bars while including their hours in the period total.
   - In Settings → Goals, an "Off day" means `0h` on one of the 7 counted days.
