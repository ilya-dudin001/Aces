"""Глобальные константы игры."""
import os
import sys

TITLE = "Асы Неба: 1944"

# Внутреннее разрешение (масштабируется в окно без сглаживания)
W, H = 640, 360
FPS = 60

# Игровое поле (вертикальная колонка по центру экрана)
FIELD_X = 136
FIELD_W = 368
FIELD_R = FIELD_X + FIELD_W
FIELD_H = H


def resource_dir():
    """Каталог ресурсов (работает и в PyInstaller-сборке)."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def save_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    path = os.path.join(base, "AcesOfTheSky1944")
    os.makedirs(path, exist_ok=True)
    return path
