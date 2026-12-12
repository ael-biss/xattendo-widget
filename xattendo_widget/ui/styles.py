"""Centralized deep-navy & sky-blue/mint/gold GTK3 stylesheet and icon helpers."""

import os
from typing import Optional

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gdk, GdkPixbuf, Gtk

from xattendo_widget.constants import ALERT_ICON_PATH, DEFAULT_ICON_PATH, DONE_ICON_PATH

APP_CSS = b"""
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

/* Popup & Card Surfaces */
.xattendo-card {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 16px;
    padding: 0px;
    color: #E8EEF8;
}

.xattendo-card-body {
    padding: 15px 15px 12px 15px;
}

.xattendo-panel {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 13px 14px;
}

.xattendo-inset-card {
    background-color: #0B1220;
    border: 1px solid #1E2A40;
    border-radius: 10px;
    padding: 9px 11px;
}

.xattendo-section {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 12px;
    padding: 12px 13px;
}

.xattendo-mini-card {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 13px 14px;
}

.xattendo-badge-42 {
    background-color: #E8EEF8;
    color: #0B1220;
    font-weight: 900;
    font-size: 13.5px;
    border-radius: 10px;
    padding: 7px 9px;
}

.xattendo-title {
    font-weight: 700;
    font-size: 15px;
    color: #E8EEF8;
}

.xattendo-version-tag {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 9.5px;
    font-weight: 600;
    color: #9AA9C0;
    background-color: #142036;
    border: 1px solid #223049;
    border-radius: 6px;
    padding: 1px 6px;
}

.xattendo-subtitle {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-section-title {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.6px;
    color: #9AA9C0;
}

.xattendo-panel-label {
    font-size: 11.5px;
    font-weight: 500;
    color: #9AA9C0;
}

.xattendo-field-label {
    font-size: 12.5px;
    font-weight: 600;
    color: #E8EEF8;
}

.xattendo-hint {
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-pace-text {
    font-size: 11.5px;
    color: #9AA9C0;
}

.xattendo-big-metric {
    font-size: 21px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-header-icon-btn {
    background-image: none;
    background-color: #142036;
    color: #C9D6EA;
    border: 1px solid #223049;
    border-radius: 9px;
    padding: 0px;
    min-height: 30px;
    min-width: 30px;
    font-size: 13px;
    box-shadow: none;
}

.xattendo-header-icon-btn:hover {
    background-color: #1A2B46;
    border-color: #2A6FA3;
    color: #E8EEF8;
}

.xattendo-header-icon-btn.pinned {
    color: #4FB3FF;
    background-color: #122840;
    border-color: #2A6FA3;
}

.xattendo-bottom-nav {
    background-color: #0B1220;
    border-top: 1px solid #1C293D;
    border-radius: 0px 0px 15px 15px;
}

.xattendo-nav-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-top: 2px solid transparent;
    border-radius: 0px;
    padding: 11px 8px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-nav-btn:hover {
    color: #E8EEF8;
}

.xattendo-nav-btn.active {
    color: #4FB3FF;
    border-top: 2px solid #4FB3FF;
}

/* Header Status Pill */
.xattendo-status-pill {
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.3px;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid #223049;
    background-color: #142036;
    color: #9AA9C0;
}

.xattendo-status-pill.status-active {
    background-color: #10301F;
    border-color: #255A3E;
    color: #ACF0C9;
}

.xattendo-status-pill.status-locked {
    background-color: #241D0B;
    border-color: #6B531A;
    color: #FBD876;
}

/* Hero Attendance Card */
.xattendo-hero-card {
    background-color: #121B2D;
    border: 1px solid #2A6FA3;
    border-radius: 14px;
    padding: 13px;
}

.xattendo-hero-card.goal-reached {
    background-color: #10241D;
    border-color: #3D9268;
}

.xattendo-hero-card.locked-mode {
    background-color: #20190C;
    border-color: #7D6120;
}

.xattendo-hero-clock {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 34px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-eta-badge {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    color: #4FB3FF;
    border-radius: 8px;
    padding: 4px 10px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-eta-badge.done {
    background-color: #10301F;
    border-color: #3D9268;
    color: #ACF0C9;
}

.xattendo-eta-badge.off-day {
    background-color: #241D0B;
    border-color: #6B531A;
    color: #FBD876;
}

/* Universal Web Login Window */
.xattendo-login-bar {
    background-color: #0B1220;
    border-bottom: 1px solid #223049;
    padding: 10px 14px;
}

.xattendo-login-pill {
    font-size: 11px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 999px;
    background-color: #142036;
    border: 1px solid #223049;
    color: #9AA9C0;
}

.xattendo-login-pill.linked {
    background-color: #10301F;
    border-color: #3D9268;
    color: #ACF0C9;
}

/* First-Time Onboarding / Quick Guide */
.xattendo-guide-card {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 18px;
}

.xattendo-guide-preview {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 11px;
    padding: 14px;
}

.xattendo-guide-heading {
    font-size: 17px;
    font-weight: 800;
    color: #E8EEF8;
}

.xattendo-guide-bullet {
    font-size: 12.5px;
    color: #C9D6EA;
}

.xattendo-guide-bullet-dot {
    font-size: 12px;
    font-weight: 800;
    color: #4FB3FF;
}

.xattendo-step-dot {
    min-width: 8px;
    min-height: 8px;
    border-radius: 999px;
    background-color: #223049;
}

.xattendo-step-dot.active {
    min-width: 22px;
    background-color: #4FB3FF;
}

/* In-Home Forced Update & Optional Banner */
.xattendo-update-card {
    background-color: #121B2D;
    border: 1px solid #2A6FA3;
    border-radius: 12px;
    padding: 18px 16px;
}

.xattendo-update-version-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #4FB3FF;
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 999px;
    padding: 3px 10px;
}

.xattendo-update-notes {
    font-size: 11.5px;
    color: #C9D6EA;
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 8px 10px;
}

.xattendo-update-error {
    font-size: 11.5px;
    font-weight: 600;
    color: #f85149;
}

.xattendo-update-banner {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 10px;
    padding: 8px 10px;
}

/* Current Day Strip */
.xattendo-today-strip {
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 2px 2px;
}

.xattendo-today-dot {
    color: #4FB3FF;
    font-size: 10px;
}

.xattendo-today-dot.done {
    color: #ACF0C9;
}

.xattendo-today-dot.off-day {
    color: #FBD876;
}

.xattendo-today-date {
    font-size: 13px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-day-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #4FB3FF;
    background-color: #142036;
    border: 1px solid #223049;
    border-radius: 999px;
    padding: 3px 10px;
}

.xattendo-day-pill.done {
    color: #ACF0C9;
    background-color: #10301F;
    border-color: #3D9268;
}

.xattendo-day-pill.off-day {
    color: #FBD876;
    background-color: #241D0B;
    border-color: #6B531A;
}

.xattendo-decimal-badge {
    background-color: #142036;
    color: #4FB3FF;
    border: 1px solid #2A6FA3;
    border-radius: 6px;
    padding: 2px 7px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-pct-pill {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 700;
    color: #4FB3FF;
}

.xattendo-daily-row {
    margin-top: 2px;
    margin-bottom: 2px;
}

.xattendo-hero-divider {
    background-color: #223049;
    min-height: 1px;
}

.xattendo-stat-label {
    font-size: 10.5px;
    color: #9AA9C0;
}

.xattendo-stat-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12.5px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-stat-green {
    color: #ACF0C9;
}

.xattendo-stat-amber {
    color: #FBD876;
}

.xattendo-stat-cyan {
    color: #4FB3FF;
}

.xattendo-stat-goal {
    color: #DEEAAA;
}

.xattendo-mini-clock {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 13.5px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-mono-sm {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 600;
    color: #E8EEF8;
}

/* Progress Bars */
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

/* History & Period Tables */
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

/* 4-Tab Settings Layout */
.xattendo-settings-tabs {
    border-bottom: 1px solid #1E2B42;
    background-color: #0B1220;
}

.xattendo-settings-tab-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 8px 6px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-settings-tab-btn:hover {
    color: #E8EEF8;
}

.xattendo-settings-tab-btn.active {
    color: #4FB3FF;
    border-bottom: 2px solid #4FB3FF;
}

.xattendo-segmented {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 9px;
    padding: 2px;
}

.xattendo-seg-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
}

.xattendo-seg-btn:hover {
    color: #E8EEF8;
}

.xattendo-seg-btn.active {
    background-color: #4FB3FF;
    color: #0B1220;
    font-weight: 700;
}

.xattendo-stepper {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 8px;
    padding: 1px 3px;
}

.xattendo-stepper-btn {
    background-image: none;
    background-color: transparent;
    color: #9AA9C0;
    border: none;
    border-radius: 6px;
    padding: 2px 7px;
    min-width: 22px;
    min-height: 22px;
    font-size: 13px;
    font-weight: 700;
    box-shadow: none;
}

.xattendo-stepper-btn:hover {
    background-color: #142036;
    color: #4FB3FF;
}

.xattendo-stepper-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    font-weight: 700;
    color: #E8EEF8;
    padding: 0 6px;
}

.xattendo-day-tile {
    background-image: none;
    background-color: #0B1220;
    color: #E8EEF8;
    border: 1px solid #1E2A40;
    border-radius: 9px;
    padding: 6px 3px;
    box-shadow: none;
}

.xattendo-day-tile:hover {
    background-color: #142036;
    border-color: #2A6FA3;
}

.xattendo-day-tile.selected {
    background-color: #122840;
    border-color: #4FB3FF;
}

.xattendo-day-tile.off {
    background-color: #0B1220;
    border-color: #1A2334;
    color: #64748B;
}

.xattendo-day-tile.off.selected {
    border-color: #FBD876;
}

.xattendo-day-tile-name {
    font-size: 10px;
    font-weight: 600;
    color: #9AA9C0;
}

.xattendo-day-tile-val {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #E8EEF8;
}

.xattendo-day-tile.off .xattendo-day-tile-val {
    color: #64748B;
}

.xattendo-day-tile.done {
    background-color: #0F241A;
    border-color: #255A3E;
}

.xattendo-day-tile.done .xattendo-day-tile-val {
    color: #ACF0C9;
}

.xattendo-day-tile.done .xattendo-day-tile-dot {
    color: #6EE7B7;
}

.xattendo-day-tile.today {
    border-color: #4FB3FF;
}

.xattendo-day-tile.today .xattendo-day-tile-name {
    color: #4FB3FF;
    font-weight: 700;
}

.xattendo-day-tile-dot {
    font-size: 9px;
    color: #4FB3FF;
}

.xattendo-goals-summary-card {
    background-color: #0B1220;
    border: 1px solid #223049;
    border-radius: 9px;
    padding: 8px 10px;
}

.xattendo-goals-summary-card.ok {
    border-color: #255A3E;
}

.xattendo-goals-summary-card.warning {
    background-color: #241D0B;
    border-color: #6B531A;
}

.xattendo-bonus-strip {
    background-color: #102438;
    border: 1px solid #2A6FA3;
    border-radius: 8px;
    padding: 6px 9px;
    font-size: 11px;
    color: #93C5FD;
}

.xattendo-goals-error {
    font-size: 11px;
    font-weight: 600;
    color: #f87171;
}

/* Home Locked Time Pill */
.xattendo-locked-pill {
    background-color: #241D0B;
    border: 1px solid #6B531A;
    border-radius: 7px;
    padding: 2px 8px;
    color: #FBD876;
}

.xattendo-locked-pill-text {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #FBD876;
}

/* Goals Tab Makeover */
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

/* Popup Hover Cards */
.xattendo-hover-card {
    background-color: #121B2D;
    border: 1px solid #223049;
    border-radius: 14px;
    padding: 13px 15px;
}

.xattendo-hover-card.hovered {
    background-color: #152136;
    border-color: #2E4668;
}

.xattendo-hover-card.peek {
    background-color: #152136;
    border-color: #3A7CB8;
}

.xattendo-card-bottom-row {
    min-height: 24px;
}

.xattendo-card-primary-val {
    font-size: 14.5px;
    font-weight: 400;
    color: #E8EEF8;
}

.xattendo-card-meta {
    font-size: 11.5px;
    font-weight: 600;
    color: #C9D6EA;
}

.xattendo-card-meta.accent {
    color: #4FB3FF;
}

.xattendo-card-meta.done {
    color: #ACF0C9;
}

.xattendo-live-status {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 700;
    color: #4ADE80;
}

.xattendo-live-status.locked {
    color: #FBD876;
}

.xattendo-live-status.idle {
    color: #9AA9C0;
}

.xattendo-hover-badge-green {
    background-color: #10301F;
    border: 1px solid #255A3E;
    color: #4ADE80;
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-hover-badge-blue {
    background-color: #102438;
    border: 1px solid #1E4468;
    color: #4FB3FF;
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 700;
}

.xattendo-hover-badge-amber {
    background-color: #241D0B;
    border: 1px solid #6B531A;
    color: #FBD876;
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 700;
}

/* Settings Progressive Disclosure Rows & Controls */
.xattendo-disclosure-btn {
    background-image: none;
    background-color: #0B1220;
    border: 1px solid #1E2A40;
    border-radius: 9px;
    padding: 7px 11px;
    box-shadow: none;
}

.xattendo-disclosure-btn:hover {
    background-color: #0F1A2E;
    border-color: #2A4365;
}

.xattendo-disclosure-btn.expanded {
    background-color: #102438;
    border-color: #2A6FA3;
}

.xattendo-disclosure-title {
    font-size: 12px;
    font-weight: 600;
    color: #E8EEF8;
}

.xattendo-disclosure-btn.expanded .xattendo-disclosure-title {
    color: #4FB3FF;
}

.xattendo-disclosure-summary {
    font-size: 11px;
    color: #9AA9C0;
}

.xattendo-disclosure-chevron {
    font-size: 13px;
    font-weight: 700;
    color: #9AA9C0;
}

.xattendo-disclosure-btn.expanded .xattendo-disclosure-chevron {
    color: #4FB3FF;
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
}

.xattendo-color-circle:hover {
    border-color: #9AA9C0;
}

.xattendo-color-circle.active {
    border-color: #E8EEF8;
}

.xattendo-badge-on {
    font-size: 11px;
    font-weight: 700;
    color: #4ADE80;
}

.xattendo-settings-footer {
    background-color: #0E1626;
    border-top: 1px solid #1C293D;
    padding: 9px 14px;
}
"""


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(APP_CSS)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


def enable_rgba(window: Gtk.Window) -> None:
    window.set_app_paintable(True)
    screen = window.get_screen()
    visual = screen.get_rgba_visual()
    if visual is not None and screen.is_composited():
        window.set_visual(visual)


def load_state_icon(size: int, state: str = 'normal') -> Optional[GdkPixbuf.Pixbuf]:
    if state == 'done':
        path = DONE_ICON_PATH
    elif state == 'alert':
        path = ALERT_ICON_PATH
    else:
        path = DEFAULT_ICON_PATH
    if os.path.exists(path):
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
        except Exception:
            pass
    return None


def apply_rtl_layout(root: Gtk.Widget, rtl: bool, ltr_widgets=()) -> None:
    """Recursively apply RTL or LTR direction across a GTK3 widget tree."""
    direction = Gtk.TextDirection.RTL if rtl else Gtk.TextDirection.LTR
    Gtk.Widget.set_default_direction(direction)
    ltr_set = set(ltr_widgets)

    def _walk(widget: Gtk.Widget) -> None:
        if widget in ltr_set:
            widget.set_direction(Gtk.TextDirection.LTR)
            return
        widget.set_direction(direction)
        if isinstance(widget, Gtk.Label) and widget.get_line_wrap():
            widget.set_justify(Gtk.Justification.RIGHT if rtl else Gtk.Justification.LEFT)
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                _walk(child)

    _walk(root)
    root.queue_resize()
