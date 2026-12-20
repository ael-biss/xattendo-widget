"""Dynamic Island history tables, author credit card, sliders, and color swatches."""

TABLES_AND_SLIDERS_CSS = b"""/* History & Period Tables */
.xattendo-sched-header {
    background-color: #111318;
    border-bottom: 1px solid rgba(255, 255, 255, 0.09);
    padding: 8px 10px;
    border-radius: 14px 14px 0 0;
}

.xattendo-sched-th {
    font-size: 11.5px;
    font-weight: 700;
    color: #38BDF8;
}

.xattendo-sched-row {
    padding: 6px 10px;
    border-radius: 10px;
}

.xattendo-sched-row-alt {
    background-color: #111318;
}

.xattendo-sched-row-today {
    background-color: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.38);
}

.xattendo-sched-cell {
    font-size: 12px;
    color: #F5F5F7;
}

.xattendo-sched-cell-mono {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    color: #F5F5F7;
}

/* Author / GitHub Credit Card */
.xattendo-author-card {
    background-color: #111318;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 16px;
    padding: 10px 12px;
}

.xattendo-author-name {
    font-size: 13px;
    font-weight: 700;
    color: #F5F5F7;
}

.xattendo-author-badge {
    font-size: 10.5px;
    font-weight: 700;
    color: #38BDF8;
    background-color: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 999px;
    padding: 1px 8px;
}

.xattendo-author-sub {
    font-size: 11px;
    color: #8E8E93;
}

.xattendo-github-btn {
    background-image: none;
    background-color: rgba(255, 255, 255, 0.08);
    color: #F5F5F7;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 999px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease;
}

.xattendo-github-btn:hover {
    background-color: rgba(255, 255, 255, 0.15);
    border-color: #38BDF8;
    color: #FFFFFF;
}

/* Sliders & Color Swatches */
scale trough {
    background-color: rgba(255, 255, 255, 0.14);
    border: none;
    border-radius: 999px;
    min-height: 6px;
}

scale highlight {
    background-color: #38BDF8;
    border: none;
    border-radius: 999px;
    min-height: 6px;
}

scale slider {
    background-image: none;
    background-color: #FFFFFF;
    border: 1px solid rgba(56, 189, 248, 0.65);
    border-radius: 999px;
    min-width: 14px;
    min-height: 14px;
    margin: -4px 0;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.50);
}

.xattendo-color-swatch {
    background-image: none;
    background-color: #111318;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 10px;
    padding: 4px 6px;
    min-height: 26px;
    min-width: 26px;
    box-shadow: none;
    transition: background-color 160ms ease, border-color 160ms ease;
}

.xattendo-color-swatch:hover {
    background-color: #1A1D26;
    border-color: #8E8E93;
}

.xattendo-color-swatch.active {
    background-color: rgba(56, 189, 248, 0.14);
    border-color: #38BDF8;
}

"""
