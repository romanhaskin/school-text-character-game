import sys

from PyQt6.QtWidgets import QApplication

from GUI.qt_console import QtConsole
from GUI.window import MainWindow


def run_gui(build_shell, data_manager) -> int:
    app = QApplication(sys.argv)
    console = QtConsole()
    window = MainWindow(build_shell(console), console, data_manager)
    window.show()
    return app.exec()
