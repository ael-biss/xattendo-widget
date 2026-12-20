"""Dynamic Island hover cards and settings progressive disclosure rows."""

HOVER_AND_DISCLOSURE_CSS = b"""/* Dynamic Island Hover Cards */
.xattendo-hover-card {
    background-color: #111318;
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.038) 0%, rgba(255, 255, 255, 0.0) 40%);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 18px;
    padding: 13px 15px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07);
    transition: background-color 180ms ease,
                border-color 180ms ease,
                box-shadow 180ms ease;
}

.xattendo-hover-card.hovered {
    background-color: #171A21;
    border-color: rgba(56, 189, 248, 0.38);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12),
                0 6px 16px rgba(0, 0, 0, 0.36);
}

.xattendo-hover-card.peek {
    background-color: #161A22;
    border-color: rgba(56, 189, 248, 0.48);
    box-shadow: inset 0 1px 0 rgba(56, 189, 248, 0.20),
                0 0 14px rgba(56, 189, 248, 0.14);
}

.xattendo-card-bottom-row {
    min-height: 24px;
}

.xattendo-card-primary-val {
    font-size: 14.5px;
    font-weight: 400;
    color: #F5F5F7;
}

.xattendo-card-meta {
    font-size: 11.5px;
    font-weight: 600;
    color: #D4D4D8;
}

.xattendo-card-meta.accent {
    color: #38BDF8;
}

.xattendo-card-meta.done {
    color: #30D158;
}

.xattendo-live-status {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 700;
    color: #30D158;
}

.xattendo-live-status.locked {
    color: #FFD60A;
}

.xattendo-live-status.idle {
    color: #8E8E93;
}

.xattendo-hover-badge-green {
    background-color: rgba(48, 209, 88, 0.14);
    border: 1px solid rgba(48, 209, 88, 0.38);
    color: #30D158;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-hover-badge-blue {
    background-color: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.38);
    color: #38BDF8;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-hover-badge-amber {
    background-color: rgba(255, 214, 10, 0.14);
    border: 1px solid rgba(255, 214, 10, 0.40);
    color: #FFD60A;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 700;
}

/* Settings Progressive Disclosure Rows & Controls */
.xattendo-disclosure-btn {
    background-image: none;
    background-color: #090A0D;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 7px 11px;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease;
}

.xattendo-disclosure-btn:hover {
    background-color: #13151B;
    border-color: rgba(255, 255, 255, 0.16);
}

.xattendo-disclosure-btn.expanded {
    background-color: rgba(56, 189, 248, 0.10);
    border-color: rgba(56, 189, 248, 0.42);
}

.xattendo-disclosure-title {
    font-size: 12px;
    font-weight: 600;
    color: #F5F5F7;
}

.xattendo-disclosure-btn.expanded .xattendo-disclosure-title {
    color: #38BDF8;
}

.xattendo-disclosure-summary {
    font-size: 11px;
    color: #8E8E93;
}

.xattendo-disclosure-chevron {
    font-size: 13px;
    font-weight: 700;
    color: #8E8E93;
}

.xattendo-disclosure-btn.expanded .xattendo-disclosure-chevron {
    color: #38BDF8;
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
    transition: border-color 160ms ease;
}

.xattendo-color-circle:hover {
    border-color: #8E8E93;
}

.xattendo-color-circle.active {
    border-color: #F5F5F7;
}

.xattendo-badge-on {
    font-size: 11px;
    font-weight: 700;
    color: #30D158;
}

.xattendo-settings-footer {
    background-color: #08090C;
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 0px 0px 25px 25px;
    padding: 10px 14px;
}
"""
