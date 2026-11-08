"""Асы Неба: 1944 — точка входа."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    from aces.app import App
    from aces.scenes.menu import TitleScene
    app = App()
    app.run(TitleScene)


if __name__ == "__main__":
    main()
