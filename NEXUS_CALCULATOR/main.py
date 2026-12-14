"""
NEXUS - Advanced Smart Calculator
Entry point.  Run with:   python main.py
"""
import logging
import sys


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    try:
        import customtkinter  # noqa: F401
    except ImportError:
        print("CustomTkinter is not installed.\nRun:  pip install -r requirements.txt")
        sys.exit(1)

    from gui.main_window import MainWindow

    MainWindow().mainloop()


if __name__ == "__main__":
    main()
