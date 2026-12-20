"""Chrome layout builder (header, tab bar, stack, footer) for SettingsPanel."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from typing import Callable, Dict, List, Optional, Set, Tuple

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_COLOR,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_PERIOD_TARGET_HOURS,
    DEFAULT_SOUND_PRESET,
)
from xattendo_widget.models import (
    LinkedAccountsState,
    LocalTrackerSnapshot,
    PeriodDaySlot,
)
from xattendo_widget.ui.ring_widget import HeaderIcon


def init_panel_state(panel) -> None:
    panel._host_open_cb: Optional[
        Callable[[Optional[LinkedAccountsState], Optional[LocalTrackerSnapshot]], None]
    ] = None
    panel._host_close_cb: Optional[Callable[[], None]] = None
    panel._host_visible_cb: Optional[Callable[[], bool]] = None
    panel._host_contains_cb: Optional[Callable[[int, int], bool]] = None

    panel._active_tab: str = "general"
    panel._tab_buttons: Dict[str, Gtk.Button] = {}
    panel._lang_buttons: Dict[str, Gtk.Button] = {}
    panel._preset_buttons: Dict[str, Gtk.Button] = {}
    panel._mode_buttons: Dict[str, Gtk.Button] = {}
    panel._browser_buttons: Dict[str, Gtk.Button] = {}
    panel._period_day_buttons: Dict[Optional[int], Gtk.Button] = {}
    panel._goal_slot_tiles: List[
        Tuple[Gtk.Button, Gtk.Label, Gtk.Label, Gtk.Label, Gtk.Label]
    ] = []
    panel._goal_mode_buttons: Dict[str, Gtk.Button] = {}
    panel._weekly_off_buttons: Dict[int, Gtk.Button] = {}
    panel._overlay_size_preset_buttons: Dict[str, Gtk.Button] = {}
    panel._overlay_pos_buttons: Dict[str, Gtk.Button] = {}
    panel._overlay_color_buttons: Dict[str, Gtk.Button] = {}
    panel._disclosures: List[Tuple[Gtk.Button, Gtk.Label, Gtk.Revealer]] = []

    panel._draft_mode: str = "hms"
    panel._draft_browser: str = "auto"
    panel._draft_period_start_weekday: Optional[int] = None
    panel._draft_period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS
    panel._draft_manual_enabled: bool = False
    panel._draft_default_target_min: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES
    panel._draft_date_targets: Dict[str, int] = {}
    panel._draft_day_targets: Dict[int, int] = {}
    panel._draft_off_weekdays: Set[int] = set()
    panel._draft_skipped_dates: List[str] = []
    panel._draft_unskipped_dates: List[str] = []
    panel._selected_goal_date: Optional[str] = None
    panel._current_goal_slots: List[PeriodDaySlot] = []
    panel._draft_overlay_color: str = DEFAULT_IDLE_OVERLAY_COLOR
    panel._draft_overlay_pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X
    panel._draft_overlay_pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y
    panel._draft_sound_preset: str = DEFAULT_SOUND_PRESET
    panel._syncing_idle_time: bool = False
    panel._syncing_day_controls: bool = False
    panel._goals_transient_warning: str = ""

    panel._color_dialog_open: bool = False
    panel._date_dialog_open: bool = False
    panel._linked_state: Optional[LinkedAccountsState] = None
    panel._local_snapshot: Optional[LocalTrackerSnapshot] = None
    panel._pending_update_url: str = ""
    panel._pending_update_ver: str = ""


def build_settings_chrome(panel) -> None:
    # Top Header ([X] Widget Settings + dynamic tab subtitle)
    header_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    header_wrap.set_border_width(12)

    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    badge_x = Gtk.Label(label="X")
    badge_x.get_style_context().add_class("xattendo-badge-x")
    badge_x.set_valign(Gtk.Align.CENTER)
    header.pack_start(badge_x, False, False, 0)

    title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    panel.header_title_lbl = Gtk.Label(xalign=0)
    panel.header_title_lbl.get_style_context().add_class("xattendo-title")
    panel.header_sub_lbl = Gtk.Label(xalign=0)
    panel.header_sub_lbl.get_style_context().add_class("xattendo-subtitle")
    title_col.pack_start(panel.header_title_lbl, False, False, 0)
    title_col.pack_start(panel.header_sub_lbl, False, False, 0)
    header.pack_start(title_col, True, True, 0)

    panel.back_icon_btn = Gtk.Button(label="←")
    panel.back_icon_btn.get_style_context().add_class("xattendo-header-icon-btn")
    panel.back_icon_btn.set_valign(Gtk.Align.CENTER)
    panel.back_icon_btn.connect("clicked", panel._on_cancel_clicked)
    header.pack_end(panel.back_icon_btn, False, False, 0)

    header_wrap.pack_start(header, False, False, 0)
    panel.pack_start(header_wrap, False, False, 0)

    # 4-Tab Bar: General | Goals | Alerts | About
    tab_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
    tab_bar.set_homogeneous(True)
    tab_bar.get_style_context().add_class("xattendo-settings-tabs")
    for tab_id in ("general", "goals", "alerts", "about"):
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-settings-tab-btn")
        btn.connect("clicked", lambda _b, tid=tab_id: panel._switch_tab(tid))
        tab_bar.pack_start(btn, True, True, 0)
        panel._tab_buttons[tab_id] = btn
    panel.pack_start(tab_bar, False, False, 0)

    # Scrollable Tab Stack
    scrolled = Gtk.ScrolledWindow()
    scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scrolled.set_propagate_natural_height(True)
    scrolled.set_min_content_height(300)
    scrolled.set_max_content_height(460)
    scrolled.set_vexpand(True)
    panel.pack_start(scrolled, True, True, 0)

    panel.settings_stack = Gtk.Stack()
    panel.settings_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
    panel.settings_stack.set_transition_duration(160)
    panel.settings_stack.set_vhomogeneous(False)
    panel.settings_stack.add_named(panel._build_general_tab(), "general")
    panel.settings_stack.add_named(panel._build_goals_tab(), "goals")
    panel.settings_stack.add_named(panel._build_alerts_tab(), "alerts")
    panel.settings_stack.add_named(panel._build_about_tab(), "about")
    scrolled.add(panel.settings_stack)

    # Action Footer: Cancel / Save
    footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    footer.get_style_context().add_class("xattendo-settings-footer")

    panel.cancel_btn = Gtk.Button()
    panel.cancel_btn.get_style_context().add_class("xattendo-btn")
    panel.cancel_btn.connect("clicked", panel._on_cancel_clicked)

    panel.save_btn = Gtk.Button()
    panel.save_btn.get_style_context().add_class("xattendo-btn-primary")
    panel.save_btn.connect("clicked", panel._on_save_clicked)

    footer.pack_end(panel.save_btn, False, False, 0)
    footer.pack_end(panel.cancel_btn, False, False, 0)
    panel.pack_end(footer, False, False, 0)
