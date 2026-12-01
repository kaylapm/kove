"""Qt widget and real event-loop animation tests for LivingNotchWindow."""

from PySide6.QtCore import QSize, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from kove_guard.app import _is_foreground_fullscreen
from kove_guard.config import AppConfig
from kove_guard.decision import GuardState
from kove_guard.notch_window import LivingNotchWindow, WatchingEyesWidget
from kove_guard.overlay import ScreenBlurOverlay


def test_is_foreground_fullscreen_returns_bool() -> None:
    assert isinstance(_is_foreground_fullscreen(), bool)


def test_watching_eyes_and_living_notch_transitions() -> None:
    app = QApplication.instance() or QApplication([])
    _ = app

    eyes = WatchingEyesWidget()
    for state, cam, side in (
        (GuardState.SAFE, "ACTIVE", None),
        (GuardState.WARNING, "ACTIVE", "left"),
        (GuardState.THREAT, "ACTIVE", "right"),
        (GuardState.SAFE, "SLEEPING", None),
        (GuardState.PAUSED, "PAUSED", None),
    ):
        eyes.set_visual_state(state, cam, side)
        eyes.trigger_wake_pulse()
        eyes.repaint()

    notch = LivingNotchWindow(AppConfig())
    saved_configs: list[AppConfig] = []
    notch.config_saved.connect(saved_configs.append)

    notch.update_status(GuardState.SAFE, "ACTIVE", True, False, 1, 0, None)
    notch.update_status(GuardState.SAFE, "ACTIVE", True, False, 1, 0, None)
    notch.update_power_telemetry(2.0, "Adaptif · Eco 2 FPS")
    notch.update_power_telemetry(2.0, "Adaptif · Eco 2 FPS")

    notch.expand(1)
    assert notch.is_expanded() is True
    notch.select_tab(0)
    notch.select_tab(2)
    notch._on_power_mode_selected("interval")
    notch._on_posture_pitch_selected("sensitive")
    assert saved_configs and saved_configs[-1].power_mode == "interval"
    assert saved_configs[-1].posture_max_pitch_deg == 7.5

    notch.collapse()
    assert notch.is_expanded() is False
    notch.prepare_for_quit()


def test_living_notch_event_loop_expand_and_collapse() -> None:
    app = QApplication.instance() or QApplication([])
    notch = LivingNotchWindow(AppConfig())
    notch.show()
    notch._hover_poll_timer.stop()

    results: dict[str, object] = {}

    def _check_standby() -> None:
        results["standby_size"] = notch.size()
        results["standby_eyes"] = notch._eyes.isVisible()
        results["standby_name"] = notch._name_lbl.isVisible()
        results["standby_dot"] = notch._status_dot.isVisible()
        results["standby_status"] = notch._status_lbl.isVisible()
        # Trigger posture alert while collapsed
        notch.update_status(GuardState.SAFE, "ACTIVE", True, False, 1, 0, None, posture_alert=True)

    def _check_posture_alert() -> None:
        results["alert_size"] = notch.size()
        results["alert_status_vis"] = notch._status_lbl.isVisible()
        results["alert_status_text"] = notch._status_lbl.text()
        notch._hovered = True
        notch._on_hover_open()

    def _check_expanded() -> None:
        results["expanded_size"] = notch.size()
        results["expanded_body"] = notch._body.isVisible()
        results["expanded_ctrls"] = notch._header_controls.isVisible()
        results["expanded_header_y"] = notch._header.y()
        notch._hovered = False
        notch.collapse()

    def _check_collapsed_with_clear() -> None:
        # Clear posture alert after collapse -> returns to 76x34 eyes-only
        notch.update_status(GuardState.SAFE, "ACTIVE", True, False, 1, 0, None, posture_alert=False)

    def _check_collapsed() -> None:
        results["collapsed_size"] = notch.size()
        results["collapsed_body"] = notch._body.isVisible()
        results["collapsed_ctrls"] = notch._header_controls.isVisible()
        results["collapsed_name"] = notch._name_lbl.isVisible()
        results["collapsed_status"] = notch._status_lbl.isVisible()
        notch.prepare_for_quit()
        app.quit()

    QTimer.singleShot(20, _check_standby)
    QTimer.singleShot(300, _check_posture_alert)
    QTimer.singleShot(620, _check_expanded)
    QTimer.singleShot(960, _check_collapsed_with_clear)
    QTimer.singleShot(1260, _check_collapsed)
    QTimer.singleShot(3000, app.quit)  # safety timeout
    app.exec()

    assert results["standby_size"] == QSize(112, 30)
    assert results["standby_eyes"] is True
    assert results["standby_name"] is False
    assert results["standby_dot"] is False
    assert results["standby_status"] is False

    assert results["alert_size"] == QSize(236, 34)
    assert results["alert_status_vis"] is True
    assert results["alert_status_text"] == "Tegakkan kepala"

    assert results["expanded_size"] == QSize(440, 396)
    assert results["expanded_body"] is True
    assert results["expanded_ctrls"] is True
    assert results["expanded_header_y"] == 0

    assert results["collapsed_size"] == QSize(112, 30)
    assert results["collapsed_body"] is False
    assert results["collapsed_ctrls"] is False
    assert results["collapsed_name"] is False
    assert results["collapsed_status"] is False
    assert not notch.mask().isEmpty()


def test_hover_expand_works_when_sleeping_and_paused() -> None:
    app = QApplication.instance() or QApplication([])
    _ = app
    notch = LivingNotchWindow(AppConfig())

    for state, cam_status, enabled in (
        (GuardState.PAUSED, "PAUSED", False),
        (GuardState.SAFE, "SLEEPING", True),
    ):
        notch.update_status(state, cam_status, enabled, False, 0, 0, None)
        notch._hovered = True
        notch._on_hover_open()
        assert notch.is_expanded() is True
        notch.collapse(from_user_click=True)
        assert notch.is_expanded() is False
        assert notch._suppress_hover_until_leave is True
        # While suppressed before cursor leaves, hover-open will not re-trigger
        notch._on_hover_open()
        assert notch.is_expanded() is False
        notch._suppress_hover_until_leave = False

    notch.prepare_for_quit()


def test_privacy_overlay_glassmorph_paints_cleanly() -> None:
    app = QApplication.instance() or QApplication([])
    _ = app
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return
    overlay = ScreenBlurOverlay(screen, AppConfig(privacy_mode="blur"))
    overlay.resize(960, 540)
    overlay.show()
    for mode in ("blur", "dark"):
        overlay.apply_config(AppConfig(privacy_mode=mode))
        for side in ("left", "right", None):
            overlay._threat_side = side
            overlay.repaint()
    overlay.hide_overlay(immediate=True)
    overlay.close()


def test_peek_bar_mode_shrinks_to_indicator_line_and_restores() -> None:
    app = QApplication.instance() or QApplication([])
    notch = LivingNotchWindow(AppConfig())
    notch.show()
    notch._hover_poll_timer.stop()

    results: dict[str, object] = {}

    def _to_peek() -> None:
        notch.set_peek_bar(True)

    def _check_peek() -> None:
        results["peek_size"] = notch.size()
        results["peek_mask_empty"] = notch.mask().isEmpty()
        results["peek_header_vis"] = notch._header.isVisible()
        notch.set_peek_bar(False)

    def _check_restored() -> None:
        results["restored_size"] = notch.size()
        results["restored_header_vis"] = notch._header.isVisible()
        notch.prepare_for_quit()
        app.quit()

    QTimer.singleShot(20, _to_peek)
    QTimer.singleShot(280, _check_peek)
    QTimer.singleShot(560, _check_restored)
    QTimer.singleShot(2000, app.quit)
    app.exec()

    assert results["peek_size"] == QSize(58, 5)
    assert results["peek_mask_empty"] is False
    assert results["peek_header_vis"] is False
    assert results["restored_size"] == QSize(112, 30)
    assert results["restored_header_vis"] is True
