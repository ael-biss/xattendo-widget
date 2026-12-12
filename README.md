# Xattendo Desktop Widget

A 100% standalone, always-on-top desktop & GNOME Top Bar widget for **42 Logtime** and **1337 Attendo** — built to live right in your top bar with zero local web servers and zero GNOME Shell extensions.

## Why I Built This

This project was inspired by the [xattendo](https://github.com/mohamednasih/attendo) web app created by my friend **Mohamed Nasih**.

Most of my day is spent inside the terminal and VS Code, so opening a browser tab just to check my logtime, daily goal, or Attendo hours created constant context-switching cost. I wanted something close, instant, and distraction-free — always visible in the GNOME top bar and one click away.

---

## Screenshots

<p align="center">
  <img src="docs/screenshots/pill.png" alt="GNOME Top Bar Pill with Daily Goal ETA" />
</p>

<p align="center">
  <img src="docs/screenshots/overview.png" alt="Xattendo Overview Popup" width="360" />
  &nbsp;&nbsp;
  <img src="docs/screenshots/overview_hover.png" alt="Hover-Interactive Overview Card" width="360" />
</p>

<p align="center">
  <img src="docs/screenshots/settings.png" alt="Unified 4-Tab Settings (Goals)" width="390" />
  &nbsp;&nbsp;
  <img src="docs/screenshots/guide.png" alt="First-Time Quick Guide" width="430" />
</p>

---

## Install

### Quick Install (Recommended)

```bash
curl -fsSL https://raw.githubusercontent.com/ael-biss/xattendo-widget/main/install.sh | bash
```

Downloads the latest `xattendo-widget.pyz` release to `~/.local/bin/xattendo-widget`, enables login autostart in `~/.config/autostart/xattendo-desktop-widget.desktop`, adds the app launcher at `~/.local/share/applications/xattendo-desktop-widget.desktop`, and starts the widget immediately.

### Install From Source

```bash
git clone https://github.com/ael-biss/xattendo-widget.git
cd xattendo-widget
make install
```

### Uninstall

```bash
make uninstall
```

---

## How to Use

### 1. Top-Bar Pill & Controls
- **Left-click** the pill to open the **Overview** popup (with unified inline **Settings** in the bottom bar `Overview | Settings`).
- **Drag** left/right in the top bar (or anywhere in floating mode) to reposition it, and click the **Pin** icon in the popup header to lock its position.
- **Right-click** the pill (or click **Settings** in the popup) to open inline **Settings** — click anywhere outside Overview (or press `Esc`) to dismiss.
- **Pill colors**:
  - **Blue**: Active session, tracking normally (`02:06:11 → 12:18`).
  - **Amber**: Workstation locked (`Locked | 02:06:11`).
  - **Green**: Daily goal reached (`Done | 05:10:00 ✓ 12:18`).
  - **Red pulse**: Pre-lock idle flash warning before `ft_lock` auto-lock kicks in.
  - **Update badge (`↑ vX.Y.Z`)**: A new release is ready to install.

### 2. Hover-Interactive Overview & Daily Goals
- **Today Strip**: Prominently shows the current weekday, date, and your exact period day (`Saturday, Dec 12 · Day 4 of 7`).
- **Hover-Interactive Cards**: Clean at-a-glance cards for **Today's active time**, **Attendo period**, and **1337 Attendo · this week** (numbered `1–7` bar) — hover any card to reveal live `HH:MM:SS`, remaining time, `Done at HH:MM` finish ETA, daily pace, or weekday labels.
- **Per-Day Goals & Off Days**: Customize daily targets per weekday or mark recurring/one-off off days in **Settings → Goals**; remaining period hours automatically rebalance across working days.

### 3. Pre-Lock Idle Warning
- **Idle Flash & Screen Overlay**: Flashes the top-bar pill red before `ft_lock` auto-lock kicks in, with an optional movable and resizable **Screen Overlay** (visible even over fullscreen videos) and opt-in **Alert Sound** under **Settings → Alerts**.

### 4. Link 42 Intra & 1337 Attendo (Any Browser)
- **Automatic Cookie Sync**: Reads signed-in sessions from **Brave**, **Firefox**, **Chrome**, **Chromium**, **Vivaldi**, **Opera**, **Edge**, **Zen Browser**, **LibreWolf**, **Floorp**, and **Waterfox** (pure-Python decryption, zero `pip` dependencies).
- **Universal 1-Click Sign-In**: Using another browser or want instant linking? Click **Sign in (Attendo & 42 Intra)** in Settings (or `Link ↗` on the cards) to sign in once inside the built-in window and sync both accounts automatically.

### 5. First-Time Quick Guide & Automatic Updates
- **Quick Guide**: Launches automatically on your first run to walk you through each feature in 4 simple steps, and can be reopened anytime from **Settings → About → Quick Guide**.
- **In-Home Updates**: Receives instant SSE push notifications as soon as a new release is published (with automatic 3-minute non-rate-limited fallback checks), prompting right inside the widget Home card for a 1-click update and restart.
- **Multilingual UI**: Supports **English**, **Français**, and **العربية** (full RTL layout).

---

## Developer Commands

```bash
make test          # Run automated unit tests
make build         # Build bytecode-only dist/xattendo-widget.pyz (0 .py source files)
make install       # Build & install locally to ~/.local/bin/xattendo-widget + autostart
make uninstall     # Remove installed app, extracted assets, and autostart
make run           # Run directly from source
make stop          # Stop running widget
make sim-active    # Simulate active session + linked Intra & Attendo
make sim-locked    # Simulate locked workstation (amber)
make sim-done      # Simulate period target reached (green)
make sim-unlinked  # Simulate local session with unlinked Intra & Attendo
make sim-update    # Simulate forced in-home update screen
make sim-idle      # Simulate pre-lock idle flash warning
make clear-cookies # Clear saved tokens + built-in WebKit cookies & restart sync
```


## Issues & Feedback

Found a bug or have a feature idea? Please open an issue on GitHub:
https://github.com/ael-biss/xattendo-widget/issues

## Credits

- Inspired by [xattendo](https://github.com/mohamednasih/attendo) by **Mohamed Nasih**.
