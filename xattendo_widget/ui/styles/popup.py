"""Popup surfaces, header status pill, and hero attendance card styles."""

POPUP_CSS = b"""/* Popup & Card Surfaces */
.xattendo-card {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 16px;
    padding: 0px;
    color: #E8EEF8;
}

.xattendo-card-body {
    padding: 15px 15px 12px 15px;
}

.xattendo-panel {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 13px 14px;
}

.xattendo-inset-card {
    background-color: #0B1220;
    border: 1px solid #1E2A40;
    border-radius: 10px;
    padding: 9px 11px;
}

.xattendo-section {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 12px;
    padding: 12px 13px;
}

.xattendo-mini-card {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 13px 14px;
}

.xattendo-badge-42 {
    background-color: #E8EEF8;
    color: #0B1220;
    font-weight: 900;
    font-size: 13.5px;
    border-radius: 10px;
    padding: 7px 9px;
}

.xattendo-title {
    font-weight: 700;
    font-size: 15px;
    color: #E8EEF8;
}

.xattendo-version-tag {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 9.5px;
    font-weight: 600;
    color: #9AA9C0;
    background-color: #142036;
    border: 1px solid #223049;
    border-radius: 6px;
    padding: 1px 6px;
}

.xattendo-subtitle {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-section-title {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.6px;
    color: #9AA9C0;
}

.xattendo-panel-label {
    font-size: 11.5px;
    font-weight: 500;
    color: #9AA9C0;
}

.xattendo-field-label {
    font-size: 12.5px;
    font-weight: 600;
    color: #E8EEF8;
}

.xattendo-hint {
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-pace-text {
    font-size: 11.5px;
    color: #9AA9C0;
}

.xattendo-big-metric {
    font-size: 21px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-header-icon-btn {
    background-image: none;
    background-color: #142036;
    color: #C9D6EA;
    border: 1px solid #223049;
    border-radius: 9px;
    padding: 0px;
    min-height: 30px;
    min-width: 30px;
    font-size: 13px;
    box-shadow: none;
}

.xattendo-header-icon-btn:hover {
    background-color: #1A2B46;
    border-color: #2A6FA3;
    color: #E8EEF8;
}

.xattendo-header-icon-btn.pinned {
    color: #4FB3FF;
    background-color: #122840;
    border-color: #2A6FA3;
}

.xattendo-bottom-nav {
    background-color: #0B1220;
    border-top: 1px solid #1C293D;
    border-radius: 0px 0px 15px 15px;
}

.xattendo-nav-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-top: 2px solid transparent;
    border-radius: 0px;
    padding: 11px 8px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-nav-btn:hover {
    color: #E8EEF8;
}

.xattendo-nav-btn.active {
    color: #4FB3FF;
    border-top: 2px solid #4FB3FF;
}

/* Header Status Pill */
.xattendo-status-pill {
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.3px;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid #223049;
    background-color: #142036;
    color: #9AA9C0;
}

.xattendo-status-pill.status-active {
    background-color: #10301F;
    border-color: #255A3E;
    color: #ACF0C9;
}

.xattendo-status-pill.status-locked {
    background-color: #241D0B;
    border-color: #6B531A;
    color: #FBD876;
}

/* Hero Attendance Card */
.xattendo-hero-card {
    background-color: #121B2D;
    border: 1px solid #2A6FA3;
    border-radius: 14px;
    padding: 13px;
}

.xattendo-hero-card.goal-reached {
    background-color: #10241D;
    border-color: #3D9268;
}

.xattendo-hero-card.locked-mode {
    background-color: #20190C;
    border-color: #7D6120;
}

.xattendo-hero-clock {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 34px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-eta-badge {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    color: #4FB3FF;
    border-radius: 8px;
    padding: 4px 10px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-eta-badge.done {
    background-color: #10301F;
    border-color: #3D9268;
    color: #ACF0C9;
}

.xattendo-eta-badge.off-day {
    background-color: #241D0B;
    border-color: #6B531A;
    color: #FBD876;
}

"""
