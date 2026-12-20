"""Interactive first-time Onboarding & Quick Guide window."""

import datetime
from typing import Callable, Dict, List, Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from xattendo_widget.i18n import is_rtl, normalize_lang, tr
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.ui.onboarding_slides import (
    build_slide_0,
    build_slide_1,
    build_slide_2,
    build_slide_3,
)
from xattendo_widget.ui.styles import apply_rtl_layout, load_state_icon


class OnboardingWindow(Gtk.Window):
    """4-step visual walkthrough shown on first launch and reopenable from Settings."""

    TOTAL_STEPS = 4

    def __init__(
        self,
        config_service: ConfigService,
        on_open_web_login: Callable[[str], None],
        on_finished: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config_service = config_service
        self.on_open_web_login = on_open_web_login
        self.on_finished = on_finished

        self._step: int = 0
        self._lang_buttons: Dict[str, Gtk.Button] = {}
        self._step_dots: List[Gtk.Box] = []
        self._slide_titles: List[Gtk.Label] = []
        self._slide_subs: List[Gtk.Label] = []
        self._slide_bullets: List[List[Gtk.Label]] = []
        self._ltr_widgets: List[Gtk.Widget] = []

        self.set_default_size(520, 530)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("xattendo-window")

        self.connect("delete-event", self._on_delete)
        self.connect("key-press-event", self._on_key_press)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_border_width(18)
        self.add(root)

        # Header: Icon + Title + Step Counter + EN|FR|AR switcher
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        pixbuf = load_state_icon(24, "normal")
        if pixbuf:
            header.pack_start(Gtk.Image.new_from_pixbuf(pixbuf), False, False, 0)
        else:
            badge_42 = Gtk.Label(label="42")
            badge_42.get_style_context().add_class("xattendo-badge-42")
            header.pack_start(badge_42, False, False, 0)

        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.header_title_lbl = Gtk.Label(xalign=0)
        self.header_title_lbl.get_style_context().add_class("xattendo-title")
        self.step_counter_lbl = Gtk.Label(xalign=0)
        self.step_counter_lbl.get_style_context().add_class("xattendo-subtitle")
        title_col.pack_start(self.header_title_lbl, False, False, 0)
        title_col.pack_start(self.step_counter_lbl, False, False, 0)
        header.pack_start(title_col, True, True, 0)

        self.lang_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for code, short in (("en", "EN"), ("fr", "FR"), ("ar", "AR")):
            btn = Gtk.Button(label=short)
            btn.connect("clicked", lambda _b, c=code: self._on_language_selected(c))
            self.lang_row.pack_start(btn, False, False, 0)
            self._lang_buttons[code] = btn
        self._ltr_widgets.append(self.lang_row)
        header.pack_end(self.lang_row, False, False, 0)
        root.pack_start(header, False, False, 0)

        # Content Stack (4 slides)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(180)
        self.stack.set_vhomogeneous(True)
        self.stack.add_named(build_slide_0(self), "step-0")
        self.stack.add_named(build_slide_1(self), "step-1")
        self.stack.add_named(build_slide_2(self), "step-2")
        self.stack.add_named(build_slide_3(self), "step-3")
        root.pack_start(self.stack, True, True, 0)

        # Footer: Skip/Back  ---  Step Dots  ---  Next/Get Started
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.back_btn = Gtk.Button()
        self.back_btn.get_style_context().add_class("xattendo-btn")
        self.back_btn.connect("clicked", lambda *_: self._go_back())
        footer.pack_start(self.back_btn, False, False, 0)

        dots_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        dots_wrap.set_valign(Gtk.Align.CENTER)
        dots_wrap.set_halign(Gtk.Align.CENTER)
        for _ in range(self.TOTAL_STEPS):
            dot = Gtk.Box()
            dot.get_style_context().add_class("xattendo-step-dot")
            dots_wrap.pack_start(dot, False, False, 0)
            self._step_dots.append(dot)
        footer.pack_start(dots_wrap, True, True, 0)

        self.next_btn = Gtk.Button()
        self.next_btn.get_style_context().add_class("xattendo-btn-primary")
        self.next_btn.connect("clicked", lambda *_: self._go_next())
        footer.pack_end(self.next_btn, False, False, 0)
        root.pack_end(footer, False, False, 0)

        self.apply_language(self._lang())
        self._update_step_ui()

    @property
    def current_step(self) -> int:
        return self._step

    def _lang(self) -> str:
        return normalize_lang(self.config_service.config.language)

    def _on_language_selected(self, lang: str) -> None:
        norm = normalize_lang(lang)
        if self.config_service.config.language != norm:
            self.config_service.config.language = norm
            self.config_service.save(notify=True)
        self.apply_language(norm)

    def apply_language(self, lang: str) -> None:
        norm = normalize_lang(lang)
        apply_rtl_layout(self, is_rtl(norm), ltr_widgets=self._ltr_widgets)

        self.set_title(tr(norm, "guide_win_title"))
        self.header_title_lbl.set_text(tr(norm, "app_name"))
        self.slide_login_btn.set_label(tr(norm, "web_login_btn"))
        self.slide_calibration_lbl.set_text(tr(norm, "calibration_guide_note"))

        for code, btn in self._lang_buttons.items():
            ctx = btn.get_style_context()
            ctx.remove_class("xattendo-btn")
            ctx.remove_class("xattendo-btn-primary")
            ctx.add_class("xattendo-btn-primary" if code == norm else "xattendo-btn")

        slide_specs = [
            (
                "guide_s1_title",
                "guide_s1_sub",
                ("guide_s1_b1", "guide_s1_b2", "guide_s1_b3", "guide_s1_b4"),
            ),
            (
                "guide_s2_title",
                "guide_s2_sub",
                ("guide_s2_b1", "guide_s2_b2", "guide_s2_b3"),
            ),
            (
                "guide_s3_title",
                "guide_s3_sub",
                ("guide_s3_b1", "guide_s3_b2", "guide_s3_b3"),
            ),
            (
                "guide_s4_title",
                "guide_s4_sub",
                ("guide_s4_b1", "guide_s4_b2", "guide_s4_b3"),
            ),
        ]
        for idx, (t_key, s_key, b_keys) in enumerate(slide_specs):
            self._slide_titles[idx].set_text(tr(norm, t_key))
            self._slide_subs[idx].set_text(tr(norm, s_key))
            for b_idx, b_key in enumerate(b_keys):
                self._slide_bullets[idx][b_idx].set_text(tr(norm, b_key))

        self._update_step_ui()

    def _update_step_ui(self) -> None:
        norm = self._lang()
        self.stack.set_visible_child_name(f"step-{self._step}")
        self.step_counter_lbl.set_text(
            tr(
                norm,
                "guide_step_counter",
                current=self._step + 1,
                total=self.TOTAL_STEPS,
            )
        )
        self.back_btn.set_label(
            tr(norm, "guide_skip" if self._step == 0 else "guide_back")
        )
        self.next_btn.set_label(
            tr(
                norm,
                "guide_done" if self._step >= self.TOTAL_STEPS - 1 else "guide_next",
            )
        )
        for idx, dot in enumerate(self._step_dots):
            ctx = dot.get_style_context()
            if idx == self._step:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _go_back(self) -> None:
        if self._step == 0:
            self.complete_and_close()
            return
        self._step = max(0, self._step - 1)
        self._update_step_ui()

    def _go_next(self) -> None:
        if self._step >= self.TOTAL_STEPS - 1:
            self.complete_and_close()
            return
        self._step = min(self.TOTAL_STEPS - 1, self._step + 1)
        self._update_step_ui()

    def open_guide(self, step: int = 0, calibration_pending: bool = False) -> None:
        self._step = max(0, min(self.TOTAL_STEPS - 1, int(step)))
        self.apply_language(self._lang())
        self._update_step_ui()
        if calibration_pending:
            self.slide_calibration_box.show()
            self.slide_calibration_lbl.show()
        else:
            self.slide_calibration_box.hide()
        self.show_all()
        self.present_with_time(Gtk.get_current_event_time() or Gdk.CURRENT_TIME)

    def complete_and_close(self) -> None:
        self.config_service.config.onboarding_completed = True
        self.config_service.save(notify=False)
        self.hide()
        if self.on_finished:
            self.on_finished()

    def _on_delete(self, _widget, _event) -> bool:
        self.complete_and_close()
        return True

    def _on_key_press(self, _widget, event) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self.complete_and_close()
            return True
        return False
