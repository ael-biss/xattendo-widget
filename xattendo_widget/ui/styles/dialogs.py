"""Web login, onboarding, update screen, and day strip styles."""

DIALOGS_CSS = b"""/* Universal Web Login Window */
.xattendo-login-bar {
    background-color: #0B1220;
    border-bottom: 1px solid #223049;
    padding: 10px 14px;
}

.xattendo-login-pill {
    font-size: 11px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 999px;
    background-color: #142036;
    border: 1px solid #223049;
    color: #9AA9C0;
}

.xattendo-login-pill.linked {
    background-color: #10301F;
    border-color: #3D9268;
    color: #ACF0C9;
}

/* First-Time Onboarding / Quick Guide */
.xattendo-guide-card {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 18px;
}

.xattendo-guide-preview {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 11px;
    padding: 14px;
}

.xattendo-guide-heading {
    font-size: 17px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-guide-bullet {
    font-size: 12.5px;
    color: #C9D6EA;
}

.xattendo-guide-bullet-dot {
    font-size: 12px;
    font-weight: 800;
    color: #4FB3FF;
}

.xattendo-step-dot {
    min-width: 8px;
    min-height: 8px;
    border-radius: 999px;
    background-color: #223049;
}

.xattendo-step-dot.active {
    min-width: 22px;
    background-color: #4FB3FF;
}

/* In-Home Forced Update & Optional Banner */
.xattendo-update-card {
    background-color: #121B2D;
    border: 1px solid #2A6FA3;
    border-radius: 12px;
    padding: 18px 16px;
}

.xattendo-update-version-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #4FB3FF;
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 999px;
    padding: 3px 10px;
}

.xattendo-update-notes {
    font-size: 11.5px;
    color: #C9D6EA;
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 8px 10px;
}

.xattendo-update-error {
    font-size: 11.5px;
    font-weight: 600;
    color: #f85149;
}

.xattendo-update-banner {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 10px;
    padding: 8px 10px;
}

/* Current Day Strip */
.xattendo-today-strip {
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 2px 2px;
}

.xattendo-today-dot {
    color: #4FB3FF;
    font-size: 10px;
}

.xattendo-today-dot.done {
    color: #ACF0C9;
}

.xattendo-today-dot.off-day {
    color: #FBD876;
}

.xattendo-today-date {
    font-size: 13px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-day-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #4FB3FF;
    background-color: #142036;
    border: 1px solid #223049;
    border-radius: 999px;
    padding: 3px 10px;
}

.xattendo-day-pill.done {
    color: #ACF0C9;
    background-color: #10301F;
    border-color: #3D9268;
}

.xattendo-day-pill.off-day {
    color: #FBD876;
    background-color: #241D0B;
    border-color: #6B531A;
}

.xattendo-decimal-badge {
    background-color: #142036;
    color: #4FB3FF;
    border: 1px solid #2A6FA3;
    border-radius: 6px;
    padding: 2px 7px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-pct-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 700;
    color: #4FB3FF;
}

.xattendo-daily-row {
    margin-top: 2px;
    margin-bottom: 2px;
}

.xattendo-hero-divider {
    background-color: #223049;
    min-height: 1px;
}

.xattendo-stat-label {
    font-size: 10.5px;
    color: #9AA9C0;
}

.xattendo-stat-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12.5px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-stat-green {
    color: #ACF0C9;
}

.xattendo-stat-amber {
    color: #FBD876;
}

.xattendo-stat-cyan {
    color: #4FB3FF;
}

.xattendo-stat-goal {
    color: #DEEAAA;
}

.xattendo-mini-clock {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 13.5px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-mono-sm {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 600;
    color: #E8EEF8;
}

"""
