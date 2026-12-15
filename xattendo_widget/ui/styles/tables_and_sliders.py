"""History tables, author credit card, sliders, and color swatches."""

TABLES_AND_SLIDERS_CSS = b"""/* History & Period Tables */
.xattendo-sched-header {
    background-color: #121B2D;
    border-bottom: 1px solid #223049;
    padding: 8px 10px;
    border-radius: 10px 10px 0 0;
}

.xattendo-sched-th {
    font-size: 11.5px;
    font-weight: 700;
    color: #4FB3FF;
}

.xattendo-sched-row {
    padding: 6px 10px;
    border-radius: 8px;
}

.xattendo-sched-row-alt {
    background-color: #121B2D;
}

.xattendo-sched-row-today {
    background-color: #102438;
    border: 1px solid #2A6FA3;
}

.xattendo-sched-cell {
    font-size: 12px;
    color: #E8EEF8;
}

.xattendo-sched-cell-mono {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    color: #E8EEF8;
}

/* Author / GitHub Credit Card */
.xattendo-author-card {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 12px;
    padding: 10px 12px;
}

.xattendo-author-name {
    font-size: 13px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-author-badge {
    font-size: 10.5px;
    font-weight: 700;
    color: #4FB3FF;
    background-color: #142036;
    border: 1px solid #2A6FA3;
    border-radius: 999px;
    padding: 1px 8px;
}

.xattendo-author-sub {
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-github-btn {
    background-image: none;
    background-color: #142036;
    color: #E8EEF8;
    border: 1px solid #223049;
    border-radius: 10px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-github-btn:hover {
    background-color: #1B2B47;
    border-color: #4FB3FF;
    color: #FFFFFF;
}

/* Sliders & Color Swatches */
scale trough {
    background-color: #223049;
    border: none;
    border-radius: 999px;
    min-height: 6px;
}

scale highlight {
    background-color: #4FB3FF;
    border: none;
    border-radius: 999px;
    min-height: 6px;
}

scale slider {
    background-image: none;
    background-color: #E8EEF8;
    border: 1px solid #4FB3FF;
    border-radius: 999px;
    min-width: 14px;
    min-height: 14px;
    margin: -4px 0;
    box-shadow: none;
}

.xattendo-color-swatch {
    background-image: none;
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 4px 6px;
    min-height: 26px;
    min-width: 26px;
    box-shadow: none;
}

.xattendo-color-swatch:hover {
    background-color: #142036;
    border-color: #9AA9C0;
}

.xattendo-color-swatch.active {
    background-color: #102438;
    border-color: #4FB3FF;
}

"""
