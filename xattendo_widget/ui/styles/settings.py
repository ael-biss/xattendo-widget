"""4-tab settings layout and home locked time pill styles."""

SETTINGS_CSS = b"""/* 4-Tab Settings Layout */
.xattendo-settings-tabs {
    border-bottom: 1px solid #1E2B42;
    background-color: #0B1220;
}

.xattendo-settings-tab-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 8px 6px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-settings-tab-btn:hover {
    color: #E8EEF8;
}

.xattendo-settings-tab-btn.active {
    color: #4FB3FF;
    border-bottom: 2px solid #4FB3FF;
}

.xattendo-segmented {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 9px;
    padding: 2px;
}

.xattendo-seg-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-seg-btn:hover {
    color: #E8EEF8;
}

.xattendo-seg-btn.active {
    background-color: #4FB3FF;
    color: #0B1220;
    font-weight: 700;
}

.xattendo-stepper {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 1px 3px;
}

.xattendo-stepper-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-radius: 6px;
    padding: 2px 7px;
    min-width: 22px;
    min-height: 22px;
    font-size: 13px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-stepper-btn:hover {
    background-color: #142036;
    color: #4FB3FF;
}

.xattendo-stepper-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    font-weight: 700;
    color: #E8EEF8;
    padding: 0 6px;
}

.xattendo-day-tile {
    background-image: none;
    background-color: #0B1220;
    color: #E8EEF8;
    border: 1px solid #1E2A40;
    border-radius: 9px;
    padding: 6px 3px;
    box-shadow: none;
}

.xattendo-day-tile:hover {
    background-color: #142036;
    border-color: #2A6FA3;
}

.xattendo-day-tile.selected {
    background-color: #122840;
    border-color: #4FB3FF;
}

.xattendo-day-tile.off {
    background-color: #0B1220;
    border-color: #1A2334;
    color: #64748B;
}

.xattendo-day-tile.off.selected {
    border-color: #FBD876;
}

.xattendo-day-tile-name {
    font-size: 10px;
    font-weight: 600;
    color: #9AA9C0;
}

.xattendo-day-tile-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-day-tile.off .xattendo-day-tile-val {
    color: #64748B;
}

.xattendo-day-tile.done {
    background-color: #0F241A;
    border-color: #255A3E;
}

.xattendo-day-tile.done .xattendo-day-tile-val {
    color: #ACF0C9;
}

.xattendo-day-tile.done .xattendo-day-tile-dot {
    color: #6EE7B7;
}

.xattendo-day-tile.today {
    border-color: #4FB3FF;
}

.xattendo-day-tile.today .xattendo-day-tile-name {
    color: #4FB3FF;
    font-weight: 700;
}

.xattendo-day-tile-dot {
    font-size: 9px;
    color: #4FB3FF;
}

.xattendo-goals-summary-card {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 9px;
    padding: 8px 10px;
}

.xattendo-goals-summary-card.ok {
    border-color: #255A3E;
}

.xattendo-goals-summary-card.warning {
    background-color: #241D0B;
    border-color: #6B531A;
}

.xattendo-bonus-strip {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 8px;
    padding: 6px 9px;
    font-size: 11px;
    color: #93C5FD;
}

.xattendo-goals-error {
    font-size: 11px;
    font-weight: 600;
    color: #f87171;
}

/* Home Locked Time Pill */
.xattendo-locked-pill {
    background-color: #241D0B;
    border: 1px solid #6B531A;
    border-radius: 7px;
    padding: 2px 8px;
    color: #FBD876;
}

.xattendo-locked-pill-text {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #FBD876;
}

"""
