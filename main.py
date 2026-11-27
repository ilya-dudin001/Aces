"""Асы Неба: 1944 — точка входа."""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _report_crash():
    """Пишет отчёт о сбое в %APPDATA%\\AcesOfTheSky1944\\crash.log и показывает окно на Windows."""
    text = traceback.format_exc()
    path = "crash.log"
    try:
        from aces.config import save_dir
        path = os.path.join(save_dir(), "crash.log")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass
    print(text, file=sys.stderr)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None, "Игра аварийно завершилась.\n\nОтчёт сохранён:\n" + path + "\n\n" + text[-900:],
                "Асы Неба: 1944 — ошибка", 0x10)
        except Exception:
            pass


def main():
    try:
        from aces.app import App
        from aces.scenes.menu import TitleScene
        app = App()
        app.run(TitleScene)
    except SystemExit:
        raise
    except Exception:
        _report_crash()
        sys.exit(1)


if __name__ == "__main__":
    main()
