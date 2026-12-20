"""Dynamic Island 4-tab settings layout and home locked time pill styles."""

SETTINGS_CSS = b"""/* 4-Tab Settings Layout */
.xattendo-settings-tabs {
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    background-color: #050507;
    padding: 0 8px;
}

.xattendo-settings-tab-btn {
    background-image: none;
    background-color: transparent;
    color: #8E8E93;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 8px 6px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
    transition: color 180ms ease, border-color 180ms ease;
}

.xattendo-settings-tab-btn:hover {
    color: #F5F5F7;
}

.xattendo-settings-tab-btn.active {
    color: #38BDF8;
    border-bottom: 2px solid #38BDF8;
}

.xattendo-segmented {
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 999px;
    padding: 2px;
}

.xattendo-seg-btn {
    background-image: none;
    background-color: transparent;
    color: #8E8E93;
    border: none;
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
    transition: background-color 180ms ease, color 180ms ease;
}

.xattendo-seg-btn:hover {
    color: #F5F5F7;
}

.xattendo-seg-btn.active {
    background-color: #F5F5F7;
    color: #000000;
    font-weight: 700;
}

.xattendo-stepper {
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    padding: 1px 4px;
}

.xattendo-stepper-btn {
    background-image: none;
    background-color: transparent;
    color: #8E8E93;
    border: none;
    border-radius: 999px;
    padding: 2px 7px;
    min-width: 22px;
    min-height: 22px;
    font-size: 13px;
    font-weight: 700;
    box-shadow: none;
    transition: background-color 160ms ease, color 160ms ease;
}

.xattendo-stepper-btn:hover {
    background-color: rgba(255, 255, 255, 0.10);
    color: #38BDF8;
}

.xattendo-stepper-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    font-weight: 700;
    color: #F5F5F7;
    padding: 0 6px;
}

.xattendo-day-tile {
    background-image: none;
    background-color: #090A0D;
    color: #F5F5F7;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 6px 3px;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease;
}

.xattendo-day-tile:hover {
    background-color: #161922;
    border-color: rgba(56, 189, 248, 0.42);
}

.xattendo-day-tile.selected {
    background-color: rgba(56, 189, 248, 0.14);
    border-color: #38BDF8;
}

.xattendo-day-tile.off {
    background-color: #07080B;
    border-color: rgba(255, 255, 255, 0.05);
    color: #52525B;
}

.xattendo-day-tile.off.selected {
    border-color: #FFD60A;
}

.xattendo-day-tile-name {
    font-size: 10px;
    font-weight: 600;
    color: #8E8E93;
}

.xattendo-day-tile-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #F5F5F7;
}

.xattendo-day-tile.off .xattendo-day-tile-val {
    color: #52525B;
}

.xattendo-day-tile.done {
    background-color: rgba(48, 209, 88, 0.10);
    border-color: rgba(48, 209, 88, 0.34);
}

.xattendo-day-tile.done .xattendo-day-tile-val {
    color: #30D158;
}

.xattendo-day-tile.done .xattendo-day-tile-dot {
    color: #30D158;
}

.xattendo-day-tile.today {
    border-color: #38BDF8;
}

.xattendo-day-tile.today .xattendo-day-tile-name {
    color: #38BDF8;
    font-weight: 700;
}

.xattendo-day-tile-dot {
    font-size: 9px;
    color: #38BDF8;
}

.xattendo-goals-summary-card {
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 12px;
    padding: 8px 10px;
}

.xattendo-goals-summary-card.ok {
    border-color: rgba(48, 209, 88, 0.38);
}

.xattendo-goals-summary-card.warning {
    background-color: rgba(255, 214, 10, 0.10);
    border-color: rgba(255, 214, 10, 0.38);
}

.xattendo-bonus-strip {
    background-color: rgba(56, 189, 248, 0.10);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 10px;
    padding: 6px 9px;
    font-size: 11px;
    color: #7DD3FC;
}

.xattendo-goals-error {
    font-size: 11px;
    font-weight: 600;
    color: #FF453A;
}

/* Home Locked Time Pill */
.xattendo-locked-pill {
    background-color: rgba(255, 214, 10, 0.12);
    border: 1px solid rgba(255, 214, 10, 0.38);
    border-radius: 999px;
    padding: 2px 9px;
    color: #FFD60A;
}

.xattendo-locked-pill-text {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #FFD60A;
}

"""
