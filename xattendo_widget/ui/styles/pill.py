"""Pure Apple Dynamic Island base typography, transparent window, and obsidian pill styles."""

PILL_CSS = b"""
* {
    font-family: "SF Pro Display", "Inter", "JetBrains Mono", "JetBrainsMono Nerd Font", "Noto Sans Arabic", "Ubuntu", "DejaVu Sans", sans-serif;
}

window.xattendo-transparent {
    background-color: transparent;
}

window.xattendo-window {
    background-color: #050507;
    color: #F5F5F7;
}

/* Floating / Top-Bar Dynamic Island Pill */
.xattendo-pill {
    background-color: #000000;
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.08) 0%, rgba(255, 255, 255, 0.015) 28%, rgba(0, 0, 0, 0.0) 100%);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 999px;
    padding: 5px 14px;
    margin: 6px 9px 9px 9px;
    color: #F5F5F7;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16),
                0 6px 18px rgba(0, 0, 0, 0.62),
                0 2px 6px rgba(0, 0, 0, 0.44);
    transition: background-color 220ms ease,
                border-color 220ms ease,
                padding 240ms cubic-bezier(0.22, 1.0, 0.36, 1.0),
                box-shadow 220ms ease;
}

.xattendo-pill:hover,
.xattendo-pill.xattendo-pill-hover {
    background-color: #07080B;
    border-color: rgba(56, 189, 248, 0.55);
    padding: 5px 18px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22),
                0 8px 22px rgba(0, 0, 0, 0.72),
                0 0 12px rgba(56, 189, 248, 0.24);
}

.xattendo-pill.island-expanded {
    background-color: #050609;
    border-color: rgba(56, 189, 248, 0.62);
    padding: 5px 17px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22),
                0 8px 22px rgba(0, 0, 0, 0.72),
                0 0 14px rgba(56, 189, 248, 0.28);
}

.xattendo-pill.top-bar-mode {
    background-color: #000000;
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.09) 0%, rgba(255, 255, 255, 0.01) 35%, rgba(0, 0, 0, 0.0) 100%);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 999px;
    padding: 2px 12px;
    margin: 0px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16);
}

.xattendo-pill.top-bar-mode:hover,
.xattendo-pill.top-bar-mode.xattendo-pill-hover {
    background-color: #080A0E;
    border-color: rgba(56, 189, 248, 0.60);
    padding: 2px 15px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.24);
}

.xattendo-pill.top-bar-mode.island-expanded {
    background-color: #080A0E;
    border-color: rgba(56, 189, 248, 0.68);
    padding: 2px 15px;
    box-shadow: inset 0 1px 0 rgba(56, 189, 248, 0.35);
}

/* Period Target Reached (Dynamic Island Emerald) */
.xattendo-pill.goal-reached {
    background-color: #021208;
    border: 1px solid rgba(48, 209, 88, 0.55);
    box-shadow: inset 0 1px 0 rgba(172, 240, 201, 0.22),
                0 6px 18px rgba(0, 0, 0, 0.62),
                0 0 10px rgba(48, 209, 88, 0.16);
}

.xattendo-pill.top-bar-mode.goal-reached {
    box-shadow: inset 0 1px 0 rgba(48, 209, 88, 0.32);
}

.xattendo-pill.goal-reached:hover,
.xattendo-pill.goal-reached.xattendo-pill-hover {
    background-color: #051B0E;
    border-color: #30D158;
}

/* Locked / Warning (Dynamic Island Amber Gold) */
.xattendo-pill.locked-mode {
    background-color: #140F02;
    border: 1px solid rgba(255, 214, 10, 0.48);
    box-shadow: inset 0 1px 0 rgba(255, 214, 10, 0.20),
                0 6px 18px rgba(0, 0, 0, 0.62);
}

.xattendo-pill.top-bar-mode.locked-mode {
    box-shadow: inset 0 1px 0 rgba(255, 214, 10, 0.26);
}

.xattendo-pill.locked-mode:hover,
.xattendo-pill.locked-mode.xattendo-pill-hover {
    background-color: #1C1504;
    border-color: #FFD60A;
}

/* Off Day (Obsidian Soft Gold) */
.xattendo-pill.off-day-mode {
    background-color: #090A0F;
    border: 1px solid rgba(253, 230, 138, 0.38);
}

/* Update Available / Required */
.xattendo-pill.update-required {
    background-color: #03111E;
    border: 1px solid rgba(56, 189, 248, 0.72);
    box-shadow: inset 0 1px 0 rgba(56, 189, 248, 0.28),
                0 0 14px rgba(56, 189, 248, 0.24);
}

.xattendo-pill.top-bar-mode.update-required {
    box-shadow: inset 0 1px 0 rgba(56, 189, 248, 0.35);
}

.xattendo-pill.update-required:hover,
.xattendo-pill.update-required.xattendo-pill-hover {
    background-color: #061A2E;
    border-color: #38BDF8;
}

.xattendo-pill.update-required .xattendo-pill-name,
.xattendo-pill.update-required .xattendo-pill-eta {
    color: #38BDF8;
}

/* Dynamic Island Live Event Pulses */
.xattendo-pill.island-pulse {
    padding: 5px 20px;
}

.xattendo-pill.top-bar-mode.island-pulse {
    padding: 2px 17px;
}

.xattendo-pill.island-pulse-cyan {
    background-color: #041320;
    border-color: #38BDF8;
    box-shadow: inset 0 1px 0 rgba(56, 189, 248, 0.42),
                0 8px 24px rgba(0, 0, 0, 0.72),
                0 0 18px rgba(56, 189, 248, 0.42);
}

.xattendo-pill.top-bar-mode.island-pulse-cyan {
    box-shadow: inset 0 0 10px rgba(56, 189, 248, 0.40);
}

.xattendo-pill.island-pulse-green {
    background-color: #031B0C;
    border-color: #30D158;
    box-shadow: inset 0 1px 0 rgba(48, 209, 88, 0.45),
                0 8px 24px rgba(0, 0, 0, 0.72),
                0 0 20px rgba(48, 209, 88, 0.45);
}

.xattendo-pill.top-bar-mode.island-pulse-green {
    box-shadow: inset 0 0 10px rgba(48, 209, 88, 0.42);
}

.xattendo-pill.island-pulse-amber {
    background-color: #1D1503;
    border-color: #FFD60A;
    box-shadow: inset 0 1px 0 rgba(255, 214, 10, 0.42),
                0 8px 24px rgba(0, 0, 0, 0.72),
                0 0 18px rgba(255, 214, 10, 0.36);
}

.xattendo-pill.top-bar-mode.island-pulse-amber {
    box-shadow: inset 0 0 10px rgba(255, 214, 10, 0.38);
}

/* Pre-Lock Idle Flash Warning */
.xattendo-pill.idle-warning,
.xattendo-pill.top-bar-mode.idle-warning,
.xattendo-pill.goal-reached.idle-warning,
.xattendo-pill.update-required.idle-warning {
    background-color: #210709;
    border: 1px solid #FF453A;
    box-shadow: inset 0 1px 0 rgba(255, 69, 58, 0.35),
                0 0 16px rgba(255, 69, 58, 0.38);
}

.xattendo-pill.top-bar-mode.idle-warning {
    box-shadow: inset 0 0 10px rgba(255, 69, 58, 0.42);
}

.xattendo-pill.idle-warning.idle-flash-on,
.xattendo-pill.top-bar-mode.idle-warning.idle-flash-on,
.xattendo-pill.goal-reached.idle-warning.idle-flash-on,
.xattendo-pill.update-required.idle-warning.idle-flash-on {
    background-color: #D70015;
    border: 1px solid #FF9F9A;
    padding: 5px 18px;
}

.xattendo-pill.top-bar-mode.idle-warning.idle-flash-on {
    padding: 2px 15px;
}

.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-time,
.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-name,
.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-eta,
.xattendo-pill.idle-warning.idle-flash-on .xattendo-pill-sep {
    color: #FFFFFF;
}

.xattendo-pill-name {
    font-weight: 700;
    font-size: 12px;
    color: #38BDF8;
    transition: color 200ms ease;
}

.xattendo-pill.top-bar-mode .xattendo-pill-name {
    font-size: 11px;
}

.xattendo-pill.goal-reached .xattendo-pill-name {
    color: #30D158;
}

.xattendo-pill.locked-mode .xattendo-pill-name {
    color: #FFD60A;
}

.xattendo-pill.off-day-mode .xattendo-pill-name {
    color: #FDE68A;
}

.xattendo-pill-sep {
    color: rgba(255, 255, 255, 0.22);
    font-size: 11px;
}

.xattendo-pill-time {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-weight: 700;
    font-size: 12.5px;
    color: #F5F5F7;
}

.xattendo-pill.top-bar-mode .xattendo-pill-time {
    font-size: 11.5px;
}

.xattendo-pill-eta {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-weight: 600;
    font-size: 11px;
    color: #38BDF8;
    margin-left: 2px;
    transition: color 200ms ease;
}

.xattendo-pill.top-bar-mode .xattendo-pill-eta {
    font-size: 10.5px;
}

.xattendo-pill.goal-reached .xattendo-pill-eta {
    color: #30D158;
}

.xattendo-pill-dev {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-weight: 800;
    font-size: 8.5px;
    letter-spacing: 0.6px;
    color: #FFB340;
    background-color: rgba(255, 159, 10, 0.18);
    border: 1px solid rgba(255, 159, 10, 0.48);
    border-radius: 999px;
    padding: 0px 5px;
    margin-left: 2px;
}

.xattendo-pill.top-bar-mode .xattendo-pill-dev {
    font-size: 8px;
    padding: 0px 4px;
}

"""
