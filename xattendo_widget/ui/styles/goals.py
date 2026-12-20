"""Dynamic Island goals tab period summary, day slots, and validation styles."""

GOALS_CSS = b"""/* Goals Tab Makeover */
.xattendo-attendo-min-pill {
    background-color: rgba(255, 214, 10, 0.14);
    border: 1px solid rgba(255, 214, 10, 0.38);
    color: #FFD60A;
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 10.5px;
    font-weight: 700;
}

.xattendo-day-tile-wd {
    font-size: 9.5px;
    font-weight: 600;
    color: #8E8E93;
}

.xattendo-day-tile-num {
    font-size: 13px;
    font-weight: 800;
    color: #F5F5F7;
}

.xattendo-day-tile-tag {
    font-size: 9px;
    font-weight: 600;
    color: #8E8E93;
}

.xattendo-day-tile.done {
    background-color: #0D1014;
    border-color: rgba(255, 255, 255, 0.08);
}

.xattendo-day-tile.done .xattendo-day-tile-num,
.xattendo-day-tile.done .xattendo-day-tile-val {
    color: #8E8E93;
}

.xattendo-day-tile.done .xattendo-day-tile-tag {
    color: #30D158;
}

.xattendo-day-tile.today {
    background-color: rgba(56, 189, 248, 0.14);
    border-color: #38BDF8;
}

.xattendo-day-tile.today .xattendo-day-tile-wd,
.xattendo-day-tile.today .xattendo-day-tile-val,
.xattendo-day-tile.today .xattendo-day-tile-tag {
    color: #38BDF8;
}

.xattendo-day-tile.pinned {
    background-color: rgba(255, 214, 10, 0.12);
    border-color: #FFD60A;
}

.xattendo-day-tile.pinned .xattendo-day-tile-wd,
.xattendo-day-tile.pinned .xattendo-day-tile-num,
.xattendo-day-tile.pinned .xattendo-day-tile-val,
.xattendo-day-tile.pinned .xattendo-day-tile-tag {
    color: #FFD60A;
}

.xattendo-day-tile.off .xattendo-day-tile-num,
.xattendo-day-tile.off .xattendo-day-tile-wd {
    color: #52525B;
}

.xattendo-bonus-bar {
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 7px 10px;
}

.xattendo-bonus-pill {
    background-color: rgba(255, 214, 10, 0.14);
    border: 1px solid rgba(255, 214, 10, 0.38);
    color: #FFD60A;
    border-radius: 999px;
    padding: 1px 8px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
}

.xattendo-day-editor-card {
    background-color: #090A0D;
    border: 1px solid rgba(56, 189, 248, 0.42);
    border-radius: 14px;
    padding: 10px 11px;
}

.xattendo-day-editor-card.pinned {
    border-color: rgba(255, 214, 10, 0.50);
}

.xattendo-rebalance-banner {
    background-color: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 10px;
    padding: 6px 10px;
    color: #38BDF8;
    font-size: 11px;
    font-weight: 600;
}

.xattendo-summary-pill {
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 10.5px;
    font-weight: 700;
}

.xattendo-summary-pill.ok {
    background-color: rgba(48, 209, 88, 0.14);
    border: 1px solid rgba(48, 209, 88, 0.38);
    color: #30D158;
}

.xattendo-summary-pill.error {
    background-color: rgba(255, 69, 58, 0.16);
    border: 1px solid rgba(255, 69, 58, 0.45);
    color: #FF453A;
}

.xattendo-summary-metric {
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 7px 9px;
}

.xattendo-summary-metric-lbl {
    font-size: 10px;
    font-weight: 500;
    color: #8E8E93;
}

.xattendo-summary-metric-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 13px;
    font-weight: 800;
    color: #F5F5F7;
}

.xattendo-summary-metric-val.accent {
    color: #38BDF8;
}

.xattendo-planned-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #30D158;
}

.xattendo-planned-val.error {
    color: #FF453A;
}

.xattendo-goals-error-card {
    background-color: rgba(255, 69, 58, 0.14);
    border: 1px solid rgba(255, 69, 58, 0.44);
    border-radius: 12px;
    padding: 8px 11px;
    color: #FCA5A5;
    font-size: 11px;
    font-weight: 600;
}

.xattendo-goals-warn-card {
    background-color: rgba(255, 214, 10, 0.12);
    border: 1px solid rgba(255, 214, 10, 0.38);
    border-radius: 12px;
    padding: 8px 11px;
    color: #FFD60A;
    font-size: 11px;
    font-weight: 600;
}

.xattendo-date-chip {
    background-image: none;
    background-color: rgba(255, 255, 255, 0.07);
    color: #F5F5F7;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
    transition: border-color 160ms ease, color 160ms ease;
}

.xattendo-date-chip:hover {
    border-color: #FF453A;
    color: #FCA5A5;
}

.xattendo-date-add-btn {
    background-image: none;
    background-color: rgba(56, 189, 248, 0.14);
    color: #38BDF8;
    border: 1px solid rgba(56, 189, 248, 0.40);
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-date-add-btn:hover {
    background-color: rgba(56, 189, 248, 0.24);
}

.xattendo-period-summary-bar {
    background-color: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 12px;
    padding: 7px 11px;
    color: #38BDF8;
    font-size: 11.5px;
    font-weight: 600;
}

.xattendo-period-summary-bar.warning {
    background-color: rgba(255, 214, 10, 0.12);
    border-color: rgba(255, 214, 10, 0.38);
    color: #FFD60A;
}

.xattendo-goals-warning {
    font-size: 11px;
    font-weight: 600;
    color: #FFD60A;
}

.xattendo-flat-link {
    background-image: none;
    background-color: transparent;
    color: #38BDF8;
    border: none;
    padding: 2px 4px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-flat-link:hover {
    color: #7DD3FC;
}

.xattendo-flat-muted {
    background-image: none;
    background-color: transparent;
    color: #8E8E93;
    border: none;
    padding: 2px 4px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-flat-muted:hover {
    color: #F5F5F7;
}

.xattendo-badge-x {
    background-color: #F5F5F7;
    color: #000000;
    font-weight: 900;
    font-size: 13px;
    border-radius: 10px;
    padding: 5px 9px;
}

"""
