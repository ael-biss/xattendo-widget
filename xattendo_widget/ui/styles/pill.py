"""Base typography, transparent window, and pill state styles."""

PILL_CSS = b"""
* {
    font-family: "JetBrains Mono", "JetBrainsMono Nerd Font", "Noto Sans Arabic", "Ubuntu", "DejaVu Sans", monospace, sans-serif;
}

window.xattendo-transparent {
    background-color: transparent;
}

window.xattendo-window {
    background-color: #0B1220;
    color: #E8EEF8;
}

/* Floating / Top-Bar Pill */
.xattendo-pill {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 999px;
    padding: 5px 13px;
    color: #E8EEF8;
}

.xattendo-pill:hover,
.xattendo-pill.xattendo-pill-hover {
    background-color: #142036;
    border-color: #4FB3FF;
}

.xattendo-pill.top-bar-mode {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 999px;
    padding: 2px 11px;
}

.xattendo-pill.top-bar-mode:hover,
.xattendo-pill.top-bar-mode.xattendo-pill-hover {
    background-color: #142036;
    border-color: #4FB3FF;
}

/* Period Target Reached (Mint / Emerald Green) */
.xattendo-pill.goal-reached {
    background-color: #10301F;
    border: 1px solid #3D9268;
}

.xattendo-pill.goal-reached:hover,
.xattendo-pill.goal-reached.xattendo-pill-hover {
    background-color: #143C27;
    border-color: #ACF0C9;
}

/* Locked / Warning (Gold) */
.xattendo-pill.locked-mode {
    background-color: #221B0D;
    border: 1px solid #8D7027;
}

.xattendo-pill.locked-mode:hover,
.xattendo-pill.locked-mode.xattendo-pill-hover {
    background-color: #2E2411;
    border-color: #FBD876;
}

/* Off Day (Muted Gold) */
.xattendo-pill.off-day-mode {
    background-color: #142036;
    border: 1px solid #2A6FA3;
}

/* Update Available / Required */
.xattendo-pill.update-required {
    background-color: #102438;
    border: 1px solid #4FB3FF;
}

.xattendo-pill.update-required:hover,
.xattendo-pill.update-required.xattendo-pill-hover {
    background-color: #14304B;
    border-color: #4FB3FF;
}

.xattendo-pill.update-required .xattendo-pill-name,
.xattendo-pill.update-required .xattendo-pill-eta {
    color: #4FB3FF;
}

/* Pre-Lock Idle Flash Warning */
.xattendo-pill.idle-warning,
.xattendo-pill.top-bar-mode.idle-warning,
.xattendo-pill.goal-reached.idle-warning,
.xattendo-pill.update-required.idle-warning {
    background-color: #2a1215;
    border: 1px solid #ef4444;
}

.xattendo-pill.idle-warning.idle-flash-on,
.xattendo-pill.top-bar-mode.idle-warning.idle-flash-on,
.xattendo-pill.goal-reached.idle-warning.idle-flash-on,
.xattendo-pill.update-required.idle-warning.idle-flash-on {
    background-color: #dc2626;
    border: 1px solid #fecaca;
}

.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-time,
.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-name,
.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-eta,
.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-sep {
    color: #ffffff;
}

.xattendo-pill-name {
    font-weight: 700;
    font-size: 12.5px;
    color: #4FB3FF;
}

.xattendo-pill.top-bar-mode .xattendo-pill-name {
    font-size: 11.5px;
}

.xattendo-pill.goal-reached .xattendo-pill-name {
    color: #ACF0C9;
}

.xattendo-pill.locked-mode .xattendo-pill-name {
    color: #FBD876;
}

.xattendo-pill.off-day-mode .xattendo-pill-name {
    color: #DEEAAA;
}

.xattendo-pill-sep {
    color: #223049;
    font-size: 11px;
}

.xattendo-pill-time {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-weight: 700;
    font-size: 12.5px;
    color: #E8EEF8;
}

.xattendo-pill.top-bar-mode .xattendo-pill-time {
    font-size: 11.5px;
}

.xattendo-pill-eta {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-weight: 600;
    font-size: 11px;
    color: #4FB3FF;
    margin-left: 2px;
}

.xattendo-pill.top-bar-mode .xattendo-pill-eta {
    font-size: 10.5px;
}

.xattendo-pill.goal-reached .xattendo-pill-eta {
    color: #ACF0C9;
}

"""
