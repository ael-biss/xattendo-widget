"""Popup hover cards and settings progressive disclosure rows."""

HOVER_AND_DISCLOSURE_CSS = b"""/* Popup Hover Cards */
.xattendo-hover-card {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 13px 15px;
}

.xattendo-hover-card.hovered {
    background-color: #152136;
    border-color: #2E4668;
}

.xattendo-hover-card.peek {
    background-color: #152136;
    border-color: #3A7CB8;
}

.xattendo-card-bottom-row {
    min-height: 24px;
}

.xattendo-card-primary-val {
    font-size: 14.5px;
    font-weight: 400;
    color: #E8EEF8;
}

.xattendo-card-meta {
    font-size: 11.5px;
    font-weight: 600;
    color: #C9D6EA;
}

.xattendo-card-meta.accent {
    color: #4FB3FF;
}

.xattendo-card-meta.done {
    color: #ACF0C9;
}

.xattendo-live-status {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 700;
    color: #4ADE80;
}

.xattendo-live-status.locked {
    color: #FBD876;
}

.xattendo-live-status.idle {
    color: #9AA9C0;
}

.xattendo-hover-badge-green {
    background-color: #10301F;
    border: 1px solid #255A3E;
    color: #4ADE80;
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-hover-badge-blue {
    background-color: #102438;
    border: 1px solid #1E4468;
    color: #4FB3FF;
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-hover-badge-amber {
    background-color: #241D0B;
    border: 1px solid #6B531A;
    color: #FBD876;
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 700;
}

/* Settings Progressive Disclosure Rows & Controls */
.xattendo-disclosure-btn {
    background-image: none;
    background-color: #0B1220;
    border: 1px solid #1E2A40;
    border-radius: 9px;
    padding: 7px 11px;
    box-shadow: none;
}

.xattendo-disclosure-btn:hover {
    background-color: #0F1A2E;
    border-color: #2A4365;
}

.xattendo-disclosure-btn.expanded {
    background-color: #102438;
    border-color: #2A6FA3;
}

.xattendo-disclosure-title {
    font-size: 12px;
    font-weight: 600;
    color: #E8EEF8;
}

.xattendo-disclosure-btn.expanded .xattendo-disclosure-title {
    color: #4FB3FF;
}

.xattendo-disclosure-summary {
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-disclosure-chevron {
    font-size: 13px;
    font-weight: 700;
    color: #9AA9C0;
}

.xattendo-disclosure-btn.expanded .xattendo-disclosure-chevron {
    color: #4FB3FF;
}

.xattendo-color-circle {
    background-image: none;
    background-color: transparent;
    border: 2px solid transparent;
    border-radius: 999px;
    padding: 2px;
    min-height: 24px;
    min-width: 24px;
    box-shadow: none;
}

.xattendo-color-circle:hover {
    border-color: #9AA9C0;
}

.xattendo-color-circle.active {
    border-color: #E8EEF8;
}

.xattendo-badge-on {
    font-size: 11px;
    font-weight: 700;
    color: #4ADE80;
}

.xattendo-settings-footer {
    background-color: #0E1626;
    border-top: 1px solid #1C293D;
    padding: 9px 14px;
}
"""
