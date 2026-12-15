"""Progress bars, icon buttons, tabs, inputs, and action buttons."""

CONTROLS_CSS = b"""/* Progress Bars */
progressbar.xattendo-progress trough {
    background-color: #223049;
    border: none;
    border-radius: 999px;
    min-height: 7px;
}

progressbar.xattendo-progress progress {
    background-color: #4FB3FF;
    border: none;
    border-radius: 999px;
    min-height: 7px;
}

progressbar.xattendo-progress.complete progress {
    background-color: #3D9268;
}

/* Icon & Close Buttons */
.xattendo-icon-btn {
    background-image: none;
    background-color: #142036;
    color: #C9D6EA;
    border: 1px solid #223049;
    border-radius: 7px;
    padding: 2px 7px;
    min-height: 24px;
    min-width: 24px;
    font-size: 12px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-icon-btn:hover {
    background-color: #1B2A45;
    border-color: #4FB3FF;
    color: #4FB3FF;
}

.xattendo-link-btn {
    background-image: none;
    background-color: #142036;
    color: #4FB3FF;
    border: 1px solid #2A6FA3;
    border-radius: 7px;
    padding: 2px 8px;
    min-height: 22px;
    font-size: 11px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-link-btn:hover {
    background-color: #1B3352;
    border-color: #4FB3FF;
    color: #E8EEF8;
}

/* Segmented Tabs */
.xattendo-tab-btn {
    background-image: none;
    background-color: #121B2D;
    color: #9AA9C0;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-tab-btn:hover {
    background-color: #142036;
    color: #E8EEF8;
}

.xattendo-tab-btn.active {
    background-color: #142942;
    border-color: #4FB3FF;
    color: #E8EEF8;
}

/* Inputs & Switches */
entry,
spinbutton,
spinbutton entry {
    background-image: none;
    background-color: #0B1220;
    color: #E8EEF8;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 4px 8px;
    box-shadow: none;
    font-size: 12.5px;
}

spinbutton {
    padding: 0;
}

spinbutton entry {
    border: none;
    border-radius: 8px 0 0 8px;
}

spinbutton button {
    background-image: none;
    background-color: #142036;
    color: #E8EEF8;
    border: none;
    border-left: 1px solid #223049;
    box-shadow: none;
    padding: 4px 8px;
}

spinbutton button:hover {
    background-color: #1D2E4C;
    color: #4FB3FF;
}

entry:focus,
spinbutton:focus {
    border-color: #4FB3FF;
}

switch {
    background-color: #223049;
    border: 1px solid #2E3F5E;
    border-radius: 999px;
    color: transparent;
    min-width: 42px;
    min-height: 22px;
}

switch:checked {
    background-color: #2A6FA3;
    border-color: #4FB3FF;
}

switch slider {
    background-color: #E8EEF8;
    border-radius: 999px;
    min-width: 16px;
    min-height: 16px;
    margin: 2px;
}

/* Action Buttons */
.xattendo-btn {
    background-image: none;
    background-color: #142036;
    color: #E8EEF8;
    border: 1px solid #223049;
    border-radius: 9px;
    padding: 5px 10px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-btn:hover {
    background-color: #1B2B47;
    border-color: #2A6FA3;
    color: #FFFFFF;
}

.xattendo-btn-primary {
    background-image: none;
    background-color: #2A6FA3;
    color: #FFFFFF;
    border: 1px solid #4FB3FF;
    border-radius: 9px;
    padding: 5px 10px;
    font-size: 11.5px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-btn-primary:hover {
    background-color: #3583BD;
}

.xattendo-btn-primary:disabled {
    background-color: #1A283D;
    border-color: #223049;
    color: #64748B;
}

.xattendo-offday-btn {
    background-image: none;
    background-color: #142036;
    color: #9AA9C0;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 5px 4px;
    font-size: 11px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-offday-btn:hover {
    background-color: #1B2B47;
    border-color: #2A6FA3;
    color: #E8EEF8;
}

.xattendo-offday-btn.active {
    background-color: #241D0B;
    border-color: #FBD876;
    color: #FBD876;
}

.xattendo-btn-danger:hover {
    background-color: #3b1820;
    border-color: #f85149;
    color: #fca5a5;
}

.xattendo-account-row {
    padding: 5px 2px;
}

.xattendo-account-dot {
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-account-dot.linked {
    color: #ACF0C9;
}

.xattendo-account-state {
    font-size: 11px;
    font-weight: 600;
    color: #9AA9C0;
}

.xattendo-account-state.linked {
    color: #ACF0C9;
}

.xattendo-btn-sync {
    background-image: none;
    background-color: #E8EEF8;
    color: #0B1220;
    border: 1px solid #E8EEF8;
    border-radius: 9px;
    padding: 7px 12px;
    font-size: 12px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-btn-sync:hover {
    background-color: #FFFFFF;
    border-color: #FFFFFF;
}

.xattendo-btn-danger-text {
    color: #f87171;
}

.xattendo-expander-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-radius: 6px;
    padding: 4px 2px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-expander-btn:hover {
    color: #E8EEF8;
}

combobox button {
    background-image: none;
    background-color: #0B1220;
    color: #E8EEF8;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 12px;
    box-shadow: none;
}

combobox button:hover {
    border-color: #4FB3FF;
}

.xattendo-btn-pinned {
    background-color: #102438;
    border-color: #4FB3FF;
    color: #4FB3FF;
}

"""
