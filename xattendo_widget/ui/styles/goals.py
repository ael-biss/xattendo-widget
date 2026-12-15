"""Goals tab period summary, day slots, and validation styles."""

GOALS_CSS = b"""/* Goals Tab Makeover */
.xattendo-attendo-min-pill {
    background-color: #241D0B;
    border: 1px solid #6B531A;
    color: #FBD876;
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 10.5px;
    font-weight: 700;
}

.xattendo-day-tile-wd {
    font-size: 9.5px;
    font-weight: 600;
    color: #9AA9C0;
}

.xattendo-day-tile-num {
    font-size: 13px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-day-tile-tag {
    font-size: 9px;
    font-weight: 600;
    color: #9AA9C0;
}

.xattendo-day-tile.done {
    background-color: #0D1626;
    border-color: #1A2A3D;
}

.xattendo-day-tile.done .xattendo-day-tile-num,
.xattendo-day-tile.done .xattendo-day-tile-val {
    color: #9AA9C0;
}

.xattendo-day-tile.done .xattendo-day-tile-tag {
    color: #6EE7B7;
}

.xattendo-day-tile.today {
    background-color: #102438;
    border-color: #4FB3FF;
}

.xattendo-day-tile.today .xattendo-day-tile-wd,
.xattendo-day-tile.today .xattendo-day-tile-val,
.xattendo-day-tile.today .xattendo-day-tile-tag {
    color: #4FB3FF;
}

.xattendo-day-tile.pinned {
    background-color: #241D0B;
    border-color: #D4A13E;
}

.xattendo-day-tile.pinned .xattendo-day-tile-wd,
.xattendo-day-tile.pinned .xattendo-day-tile-num,
.xattendo-day-tile.pinned .xattendo-day-tile-val,
.xattendo-day-tile.pinned .xattendo-day-tile-tag {
    color: #FBD876;
}

.xattendo-day-tile.off .xattendo-day-tile-num,
.xattendo-day-tile.off .xattendo-day-tile-wd {
    color: #64748B;
}

.xattendo-bonus-bar {
    background-color: #0B1220;
    border: 1px solid #1E2A40;
    border-radius: 9px;
    padding: 7px 10px;
}

.xattendo-bonus-pill {
    background-color: #241D0B;
    border: 1px solid #6B531A;
    color: #FBD876;
    border-radius: 999px;
    padding: 1px 8px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
}

.xattendo-day-editor-card {
    background-color: #0B1220;
    border: 1px solid #2A6FA3;
    border-radius: 10px;
    padding: 10px 11px;
}

.xattendo-day-editor-card.pinned {
    border-color: #8D7027;
}

.xattendo-rebalance-banner {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 8px;
    padding: 6px 10px;
    color: #4FB3FF;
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
    background-color: #10301F;
    border: 1px solid #255A3E;
    color: #ACF0C9;
}

.xattendo-summary-pill.error {
    background-color: #2A1215;
    border: 1px solid #7F1D1D;
    color: #FCA5A5;
}

.xattendo-summary-metric {
    background-color: #0B1220;
    border: 1px solid #1E2A40;
    border-radius: 9px;
    padding: 7px 9px;
}

.xattendo-summary-metric-lbl {
    font-size: 10px;
    font-weight: 500;
    color: #9AA9C0;
}

.xattendo-summary-metric-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 13px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-summary-metric-val.accent {
    color: #4FB3FF;
}

.xattendo-planned-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #ACF0C9;
}

.xattendo-planned-val.error {
    color: #F87171;
}

.xattendo-goals-error-card {
    background-color: #2A1215;
    border: 1px solid #7F1D1D;
    border-radius: 9px;
    padding: 8px 11px;
    color: #FCA5A5;
    font-size: 11px;
    font-weight: 600;
}

.xattendo-goals-warn-card {
    background-color: #241D0B;
    border: 1px solid #6B531A;
    border-radius: 9px;
    padding: 8px 11px;
    color: #FBD876;
    font-size: 11px;
    font-weight: 600;
}

.xattendo-date-chip {
    background-image: none;
    background-color: #142036;
    color: #E8EEF8;
    border: 1px solid #223049;
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-date-chip:hover {
    border-color: #f85149;
    color: #fca5a5;
}

.xattendo-date-add-btn {
    background-image: none;
    background-color: #102438;
    color: #4FB3FF;
    border: 1px solid #2A6FA3;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-date-add-btn:hover {
    background-color: #16324E;
}

.xattendo-period-summary-bar {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 9px;
    padding: 7px 11px;
    color: #4FB3FF;
    font-size: 11.5px;
    font-weight: 600;
}

.xattendo-period-summary-bar.warning {
    background-color: #241D0B;
    border-color: #6B531A;
    color: #FBD876;
}

.xattendo-goals-warning {
    font-size: 11px;
    font-weight: 600;
    color: #FBD876;
}

.xattendo-flat-link {
    background-image: none;
    background-color: transparent;
    color: #4FB3FF;
    border: none;
    padding: 2px 4px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-flat-link:hover {
    color: #82C9FF;
}

.xattendo-flat-muted {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    padding: 2px 4px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-flat-muted:hover {
    color: #E8EEF8;
}

.xattendo-badge-x {
    background-color: #E8EEF8;
    color: #0B1220;
    font-weight: 900;
    font-size: 13px;
    border-radius: 8px;
    padding: 5px 9px;
}

"""
