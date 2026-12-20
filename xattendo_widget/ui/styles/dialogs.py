"""Dynamic Island web login, onboarding, update screen, and day strip styles."""

DIALOGS_CSS = b"""/* Universal Web Login Window */
.xattendo-login-bar {
    background-color: #050507;
    border-bottom: 1px solid rgba(255, 255, 255, 0.09);
    padding: 10px 14px;
}

.xattendo-login-pill {
    font-size: 11px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 999px;
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.10);
    color: #8E8E93;
}

.xattendo-login-pill.linked {
    background-color: rgba(48, 209, 88, 0.14);
    border-color: rgba(48, 209, 88, 0.42);
    color: #30D158;
}

/* First-Time Onboarding / Quick Guide */
.xattendo-guide-card {
    background-color: #111318;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 18px;
    padding: 18px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07);
}

.xattendo-guide-preview {
    background-color: #050507;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 14px;
    padding: 14px;
}

.xattendo-guide-heading {
    font-size: 17px;
    font-weight: 800;
    color: #F5F5F7;
}

.xattendo-guide-bullet {
    font-size: 12.5px;
    color: #D4D4D8;
}

.xattendo-guide-bullet-dot {
    font-size: 12px;
    font-weight: 800;
    color: #38BDF8;
}

.xattendo-step-dot {
    min-width: 8px;
    min-height: 8px;
    border-radius: 999px;
    background-color: rgba(255, 255, 255, 0.16);
    transition: min-width 220ms ease, background-color 220ms ease;
}

.xattendo-step-dot.active {
    min-width: 24px;
    background-color: #38BDF8;
}

/* In-Home Forced Update & Optional Banner */
.xattendo-update-card {
    background-color: #111318;
    border: 1px solid rgba(56, 189, 248, 0.40);
    border-radius: 18px;
    padding: 18px 16px;
}

.xattendo-update-version-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #38BDF8;
    background-color: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.40);
    border-radius: 999px;
    padding: 3px 10px;
}

.xattendo-update-notes {
    font-size: 11.5px;
    color: #D4D4D8;
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 8px 10px;
}

.xattendo-update-error {
    font-size: 11.5px;
    font-weight: 600;
    color: #FF453A;
}

.xattendo-update-banner {
    background-color: rgba(56, 189, 248, 0.10);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 14px;
    padding: 8px 10px;
}

.xattendo-calibration-banner {
    background-color: rgba(255, 214, 10, 0.10);
    border: 1px solid rgba(255, 214, 10, 0.36);
    border-radius: 14px;
    padding: 9px 11px;
}

.xattendo-calibration-title {
    font-size: 11.5px;
    font-weight: 700;
    color: #FFD60A;
}

.xattendo-calibration-desc {
    font-size: 11px;
    color: #F5F5F7;
}

/* Current Day Strip */
.xattendo-today-strip {
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 2px 2px;
}

.xattendo-today-dot {
    color: #38BDF8;
    font-size: 10px;
}

.xattendo-today-dot.done {
    color: #30D158;
}

.xattendo-today-dot.off-day {
    color: #FFD60A;
}

.xattendo-today-date {
    font-size: 13px;
    font-weight: 700;
    color: #F5F5F7;
}

.xattendo-day-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #38BDF8;
    background-color: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.30);
    border-radius: 999px;
    padding: 3px 10px;
}

.xattendo-day-pill.done {
    color: #30D158;
    background-color: rgba(48, 209, 88, 0.14);
    border-color: rgba(48, 209, 88, 0.38);
}

.xattendo-day-pill.off-day {
    color: #FFD60A;
    background-color: rgba(255, 214, 10, 0.14);
    border-color: rgba(255, 214, 10, 0.38);
}

.xattendo-decimal-badge {
    background-color: rgba(56, 189, 248, 0.12);
    color: #38BDF8;
    border: 1px solid rgba(56, 189, 248, 0.35);
    border-radius: 999px;
    padding: 2px 8px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-pct-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 700;
    color: #38BDF8;
}

.xattendo-daily-row {
    margin-top: 2px;
    margin-bottom: 2px;
}

.xattendo-hero-divider {
    background-color: rgba(255, 255, 255, 0.08);
    min-height: 1px;
}

.xattendo-stat-label {
    font-size: 10.5px;
    color: #8E8E93;
}

.xattendo-stat-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12.5px;
    font-weight: 700;
    color: #F5F5F7;
}

.xattendo-stat-green {
    color: #30D158;
}

.xattendo-stat-amber {
    color: #FFD60A;
}

.xattendo-stat-cyan {
    color: #38BDF8;
}

.xattendo-stat-goal {
    color: #FDE68A;
}

.xattendo-mini-clock {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 13.5px;
    font-weight: 700;
    color: #F5F5F7;
}

.xattendo-mono-sm {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 600;
    color: #F5F5F7;
}

"""
