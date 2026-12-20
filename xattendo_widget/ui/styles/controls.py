"""Dynamic Island progress bars, buttons, switches, inputs, and controls."""

CONTROLS_CSS = b"""/* Progress Bars */
progressbar.xattendo-progress trough {
    background-color: rgba(255, 255, 255, 0.11);
    border: none;
    border-radius: 999px;
    min-height: 7px;
}

progressbar.xattendo-progress progress {
    background-color: #38BDF8;
    border: none;
    border-radius: 999px;
    min-height: 7px;
}

progressbar.xattendo-progress.complete progress {
    background-color: #30D158;
}

/* Icon & Close Buttons */
.xattendo-icon-btn {
    background-image: none;
    background-color: rgba(255, 255, 255, 0.07);
    color: #D4D4D8;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    padding: 2px 7px;
    min-height: 24px;
    min-width: 24px;
    font-size: 12px;
    font-weight: 700;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease, color 180ms ease;
}

.xattendo-icon-btn:hover {
    background-color: rgba(255, 255, 255, 0.14);
    border-color: rgba(56, 189, 248, 0.55);
    color: #38BDF8;
}

.xattendo-link-btn {
    background-image: none;
    background-color: rgba(56, 189, 248, 0.12);
    color: #38BDF8;
    border: 1px solid rgba(56, 189, 248, 0.38);
    border-radius: 999px;
    padding: 2px 9px;
    min-height: 22px;
    font-size: 11px;
    font-weight: 700;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease, color 180ms ease;
}

.xattendo-link-btn:hover {
    background-color: rgba(56, 189, 248, 0.24);
    border-color: #38BDF8;
    color: #FFFFFF;
}

/* Segmented Tabs */
.xattendo-tab-btn {
    background-image: none;
    background-color: #111318;
    color: #8E8E93;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 999px;
    padding: 5px 10px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease, color 180ms ease;
}

.xattendo-tab-btn:hover {
    background-color: #191C24;
    color: #F5F5F7;
}

.xattendo-tab-btn.active {
    background-color: rgba(56, 189, 248, 0.16);
    border-color: rgba(56, 189, 248, 0.55);
    color: #F5F5F7;
}

/* Inputs & Switches */
entry,
spinbutton,
spinbutton entry {
    background-image: none;
    background-color: #090A0D;
    color: #F5F5F7;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 10px;
    padding: 4px 8px;
    box-shadow: none;
    font-size: 12.5px;
    transition: border-color 180ms ease;
}

spinbutton {
    padding: 0;
}

spinbutton entry {
    border: none;
    border-radius: 10px 0 0 10px;
}

spinbutton button {
    background-image: none;
    background-color: #14161D;
    color: #F5F5F7;
    border: none;
    border-left: 1px solid rgba(255, 255, 255, 0.09);
    box-shadow: none;
    padding: 4px 8px;
    transition: background-color 160ms ease, color 160ms ease;
}

spinbutton button:hover {
    background-color: #1E212B;
    color: #38BDF8;
}

entry:focus,
spinbutton:focus {
    border-color: #38BDF8;
}

switch {
    background-color: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    color: transparent;
    min-width: 42px;
    min-height: 22px;
    transition: background-color 200ms ease, border-color 200ms ease;
}

switch:checked {
    background-color: #30D158;
    border-color: rgba(48, 209, 88, 0.85);
}

switch slider {
    background-color: #FFFFFF;
    border-radius: 999px;
    min-width: 16px;
    min-height: 16px;
    margin: 2px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.45);
}

/* Action Buttons */
.xattendo-btn {
    background-image: none;
    background-color: rgba(255, 255, 255, 0.08);
    color: #F5F5F7;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease, color 180ms ease;
}

.xattendo-btn:hover {
    background-color: rgba(255, 255, 255, 0.15);
    border-color: rgba(255, 255, 255, 0.24);
    color: #FFFFFF;
}

.xattendo-btn-primary {
    background-image: none;
    background-color: #0A84FF;
    color: #FFFFFF;
    border: 1px solid rgba(56, 189, 248, 0.65);
    border-radius: 999px;
    padding: 5px 14px;
    font-size: 11.5px;
    font-weight: 700;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.24);
    transition: background-color 180ms ease, border-color 180ms ease;
}

.xattendo-btn-primary:hover {
    background-color: #2695FF;
    border-color: #7DD3FC;
}

.xattendo-btn-primary:disabled {
    background-color: #181A20;
    border-color: rgba(255, 255, 255, 0.08);
    color: #52525B;
}

.xattendo-offday-btn {
    background-image: none;
    background-color: #111318;
    color: #8E8E93;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 10px;
    padding: 5px 4px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
    transition: background-color 180ms ease, border-color 180ms ease, color 180ms ease;
}

.xattendo-offday-btn:hover {
    background-color: #1A1D25;
    border-color: rgba(255, 255, 255, 0.18);
    color: #F5F5F7;
}

.xattendo-offday-btn.active {
    background-color: rgba(255, 214, 10, 0.15);
    border-color: #FFD60A;
    color: #FFD60A;
}

.xattendo-btn-danger:hover {
    background-color: rgba(255, 69, 58, 0.20);
    border-color: #FF453A;
    color: #FCA5A5;
}

.xattendo-account-row {
    padding: 5px 2px;
}

.xattendo-account-dot {
    font-size: 11px;
    color: #8E8E93;
}

.xattendo-account-dot.linked {
    color: #30D158;
}

.xattendo-account-state {
    font-size: 11px;
    font-weight: 600;
    color: #8E8E93;
}

.xattendo-account-state.linked {
    color: #30D158;
}

.xattendo-btn-sync {
    background-image: none;
    background-color: #F5F5F7;
    color: #000000;
    border: 1px solid #F5F5F7;
    border-radius: 999px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 700;
    box-shadow: none;
    transition: background-color 180ms ease;
}

.xattendo-btn-sync:hover {
    background-color: #FFFFFF;
    border-color: #FFFFFF;
}

.xattendo-btn-danger-text {
    color: #FF453A;
}

.xattendo-expander-btn {
    background-image: none;
    background-color: transparent;
    color: #8E8E93;
    border: none;
    border-radius: 8px;
    padding: 4px 2px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-expander-btn:hover {
    color: #F5F5F7;
}

combobox button {
    background-image: none;
    background-color: #090A0D;
    color: #F5F5F7;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 12px;
    box-shadow: none;
    transition: border-color 180ms ease;
}

combobox button:hover {
    border-color: #38BDF8;
}

.xattendo-btn-pinned {
    background-color: rgba(56, 189, 248, 0.16);
    border-color: #38BDF8;
    color: #38BDF8;
}

"""
