"""Dynamic Island expanded obsidian card, glass header, and status pill styles."""

POPUP_CSS = b"""/* Dynamic Island Expanded Shell & Card Surfaces */
.xattendo-card {
    background-color: #050507;
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.045) 0%, rgba(255, 255, 255, 0.008) 12%, rgba(0, 0, 0, 0.0) 100%);
    border: 1px solid rgba(255, 255, 255, 0.13);
    border-radius: 26px;
    padding: 0px;
    margin: 8px 12px 16px 12px;
    color: #F5F5F7;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12),
                0 16px 38px rgba(0, 0, 0, 0.72),
                0 4px 12px rgba(0, 0, 0, 0.50);
}

.xattendo-card-body {
    padding: 15px 15px 12px 15px;
}

.xattendo-panel {
    background-color: #111318;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 18px;
    padding: 13px 14px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

.xattendo-inset-card {
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 13px;
    padding: 9px 11px;
}

.xattendo-section {
    background-color: #111318;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 16px;
    padding: 12px 13px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
}

.xattendo-mini-card {
    background-color: #111318;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 18px;
    padding: 13px 14px;
}

.xattendo-badge-42 {
    background-color: #F5F5F7;
    color: #000000;
    font-weight: 900;
    font-size: 13.5px;
    border-radius: 12px;
    padding: 7px 9px;
    box-shadow: 0 2px 8px rgba(255, 255, 255, 0.14);
}

.xattendo-title {
    font-weight: 700;
    font-size: 15px;
    color: #F5F5F7;
}

.xattendo-version-tag {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 9.5px;
    font-weight: 600;
    color: #A1A1AA;
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    padding: 1px 7px;
}

.xattendo-dev-badge {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 0.7px;
    color: #FFB340;
    background-color: rgba(255, 159, 10, 0.16);
    border: 1px solid rgba(255, 159, 10, 0.45);
    border-radius: 999px;
    padding: 1px 6px;
}

.xattendo-subtitle {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    color: #8E8E93;
}

.xattendo-section-title {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.7px;
    color: #8E8E93;
}

.xattendo-panel-label {
    font-size: 11.5px;
    font-weight: 500;
    color: #A1A1AA;
}

.xattendo-field-label {
    font-size: 12.5px;
    font-weight: 600;
    color: #F5F5F7;
}

.xattendo-hint {
    font-size: 11px;
    color: #8E8E93;
}

.xattendo-pace-text {
    font-size: 11.5px;
    color: #8E8E93;
}

.xattendo-big-metric {
    font-size: 22px;
    font-weight: 800;
    color: #F5F5F7;
}

.xattendo-header-icon-btn {
    background-image: none;
    background-color: rgba(255, 255, 255, 0.06);
    color: #D4D4D8;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    padding: 0px;
    min-height: 30px;
    min-width: 30px;
    font-size: 13px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
    transition: background-color 180ms ease, border-color 180ms ease, color 180ms ease;
}

.xattendo-header-icon-btn:hover {
    background-color: rgba(255, 255, 255, 0.13);
    border-color: rgba(56, 189, 248, 0.55);
    color: #FFFFFF;
}

.xattendo-header-icon-btn.pinned {
    color: #38BDF8;
    background-color: rgba(56, 189, 248, 0.16);
    border-color: rgba(56, 189, 248, 0.50);
}

.xattendo-bottom-nav {
    background-color: #08090C;
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 0px 0px 25px 25px;
    padding: 6px 10px 7px 10px;
}

.xattendo-nav-btn {
    background-image: none;
    background-color: transparent;
    color: #8E8E93;
    border: 1px solid transparent;
    border-radius: 999px;
    padding: 7px 10px;
    margin: 0px 3px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
    transition: background-color 200ms ease, color 180ms ease, border-color 200ms ease;
}

.xattendo-nav-btn:hover {
    color: #F5F5F7;
    background-color: rgba(255, 255, 255, 0.06);
}

.xattendo-nav-btn.active {
    color: #F5F5F7;
    background-color: rgba(255, 255, 255, 0.12);
    border-color: rgba(255, 255, 255, 0.14);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
}

/* Header Status Pill */
.xattendo-status-pill {
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.3px;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.10);
    background-color: rgba(255, 255, 255, 0.06);
    color: #A1A1AA;
    transition: background-color 220ms ease, border-color 220ms ease, color 220ms ease;
}

.xattendo-status-pill.status-active {
    background-color: rgba(48, 209, 88, 0.14);
    border-color: rgba(48, 209, 88, 0.38);
    color: #30D158;
}

.xattendo-status-pill.status-locked {
    background-color: rgba(255, 214, 10, 0.14);
    border-color: rgba(255, 214, 10, 0.42);
    color: #FFD60A;
}

/* Hero Attendance Card */
.xattendo-hero-card {
    background-color: #111318;
    border: 1px solid rgba(56, 189, 248, 0.35);
    border-radius: 18px;
    padding: 13px;
}

.xattendo-hero-card.goal-reached {
    background-color: #06180D;
    border-color: rgba(48, 209, 88, 0.45);
}

.xattendo-hero-card.locked-mode {
    background-color: #181304;
    border-color: rgba(255, 214, 10, 0.45);
}

.xattendo-hero-clock {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 34px;
    font-weight: 800;
    color: #F5F5F7;
}

.xattendo-eta-badge {
    background-color: rgba(56, 189, 248, 0.13);
    border: 1px solid rgba(56, 189, 248, 0.36);
    color: #38BDF8;
    border-radius: 999px;
    padding: 4px 10px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-eta-badge.done {
    background-color: rgba(48, 209, 88, 0.14);
    border-color: rgba(48, 209, 88, 0.40);
    color: #30D158;
}

.xattendo-eta-badge.off-day {
    background-color: rgba(255, 214, 10, 0.14);
    border-color: rgba(255, 214, 10, 0.38);
    color: #FFD60A;
}

"""
