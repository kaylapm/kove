"""Entry point for Kove Guard AI desktop application."""

from __future__ import annotations

import os

# Suppress verbose TFLite / MediaPipe C++ stderr logs before importing CV/AI modules.
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("ABSL_MIN_LOG_LEVEL", "2")

import argparse
import faulthandler
from pathlib import Path
import signal
import sys
import threading
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from kove_guard.app import KoveGuardApp
from kove_guard.theme import APP_STYLESHEET


def _install_crash_logging() -> None:
    """Persist unhandled Python & native crash details to %APPDATA%\\KoveGuard\\crash.log."""
    appdata = os.environ.get("APPDATA")
    log_dir = (Path(appdata) / "KoveGuard") if appdata else (Path.home() / ".kove_guard")
    log_path = log_dir / "crash.log"

    def _write_exception(prefix: str, exc_type, exc_value, exc_tb) -> None:
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(f"\n=== {prefix} ===\n{text}\n")
        except OSError:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = lambda et, ev, tb: _write_exception("Unhandled Exception", et, ev, tb)
    threading.excepthook = lambda args: _write_exception(
        f"Thread Exception ({args.thread.name})",
        args.exc_type,
        args.exc_value,
        args.exc_traceback,
    )

    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = log_path.open("a", encoding="utf-8")
        faulthandler.enable(file=fh, all_threads=True)
    except OSError:
        try:
            faulthandler.enable(all_threads=True)
        except Exception:
            pass


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Kove Guard AI — On-device Privacy Guard")
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Buka langsung pada tab Live Monitor saat startup",
    )
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Mulai dalam mode Living Notch ringkas di atas layar",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Inisialisasi UI tanpa membuka webcam lalu keluar dengan exit code 0",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if not args.smoke_test:
        _install_crash_logging()

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName("Kove Guard AI")
    qt_app.setQuitOnLastWindowClosed(False)
    qt_app.setStyleSheet(APP_STYLESHEET)

    controller = KoveGuardApp(
        qt_app=qt_app,
        open_preview=args.preview,
        minimized=args.minimized,
        smoke_test=args.smoke_test,
    )

    def _handle_sigint(_signum, _frame) -> None:
        QTimer.singleShot(0, controller.shutdown)

    signal.signal(signal.SIGINT, _handle_sigint)
    # Periodic wakeup allows Python to process Ctrl+C promptly inside Qt's C++ event loop.
    sigint_heartbeat = QTimer()
    sigint_heartbeat.start(250)
    sigint_heartbeat.timeout.connect(lambda: None)

    if args.smoke_test:
        QTimer.singleShot(300, controller.shutdown)

    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
