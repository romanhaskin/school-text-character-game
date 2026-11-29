from PyQt6.QtCore import QThread, Qt
from PyQt6.QtGui import QFont, QTextCursor
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
                             QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from GUI.qt_console import QtConsole

_STYLE = """
QPlainTextEdit, QLineEdit { background:#111; color:#ddd; border:1px solid #333; }
"""


class ShellThread(QThread):
    def __init__(self, shell):
        super().__init__()
        self._shell = shell

    def run(self):
        self._shell.run()


class MainWindow(QMainWindow):
    def __init__(self, shell, console: QtConsole, data_manager):
        super().__init__()
        self.setWindowTitle("Text Character Game")
        self.resize(900, 560)
        self.setStyleSheet(_STYLE)
        self.console = console
        self.data = data_manager

        mono = QFont("monospace")
        mono.setStyleHint(QFont.StyleHint.Monospace)

        #terminal output + prompt
        self.output = QPlainTextEdit(readOnly=True)
        self.output.setFont(mono)
        self.output.setMaximumBlockCount(5000)
        self._prompt = QtConsole.MAIN_PROMPT
        self.input = QLineEdit()
        self.input.setFont(mono)
        self.input.setEnabled(False)

        #prompt window
        self.prompt_label = QLabel(self._prompt.strip())
        self.prompt_label.setFont(mono)
        input_row = QHBoxLayout()
        input_row.addWidget(self.prompt_label)
        input_row.addWidget(self.input, 1)

        left = QVBoxLayout()
        left.addWidget(self.output, 1)
        left.addLayout(input_row)

        #save/load
        self.saves = QComboBox(editable=True)
        self.saves.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.saves.lineEdit().setPlaceholderText("save name")
        self.save_btn = QPushButton("Save")
        self.load_btn = QPushButton("Load")
        self.refresh_btn = QPushButton("Refresh")
        right = QVBoxLayout()
        right.addWidget(QLabel("Saves"))
        right.addWidget(self.saves)
        right.addWidget(self.save_btn)
        right.addWidget(self.load_btn)
        right.addWidget(self.refresh_btn)
        right.addStretch(1)
        side = QWidget()
        side.setLayout(right)
        side.setFixedWidth(200)

        root = QHBoxLayout()
        root.addLayout(left, 1)
        root.addWidget(side)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

        self._set_idle(False)
        console.logged.connect(self._append)
        console.echoed.connect(lambda t: self._append(f"{self._prompt}{t}"))
        console.waiting.connect(self._on_waiting)
        self.input.returnPressed.connect(self._send)
        self.save_btn.clicked.connect(self._save)
        self.load_btn.clicked.connect(self._load)
        self.refresh_btn.clicked.connect(self.refresh_saves)

        self.refresh_saves()
        self.thread = ShellThread(shell)
        self.thread.finished.connect(self.close)
        self.thread.start()

    #helpers
    def _append(self, text: str) -> None:
        self.output.appendPlainText(text)
        self.output.moveCursor(QTextCursor.MoveOperation.End)

    def _set_idle(self, idle: bool) -> None:
        for w in (self.save_btn, self.load_btn):
            w.setEnabled(idle)

    def _on_waiting(self, prompt: str) -> None:
        self._prompt = prompt if prompt.endswith(" ") else prompt + " "
        self.prompt_label.setText(self._prompt.strip())
        self.input.setEnabled(True)
        self.input.setFocus()
        idle = prompt == QtConsole.MAIN_PROMPT
        self._set_idle(idle)
        if idle:
            self.refresh_saves()

    def refresh_saves(self) -> None:
        current = self.saves.currentText()
        self.saves.clear()
        base = self.data.base_dir
        names = sorted(p.stem for p in base.glob("*.json")) if base.is_dir() else []
        self.saves.addItems(names)
        self.saves.setCurrentText(current)

    def _send(self) -> None:
        text = self.input.text()
        self.input.clear()
        self.console.submit(text)

    def _save(self) -> None:
        name = self.saves.currentText().strip()
        if name:
            self._set_idle(False)
            self.console.submit("save", name)

    def _load(self) -> None:
        name = self.saves.currentText().strip()
        if name:
            self._set_idle(False)
            self.console.submit("load", "local", name)

    def closeEvent(self, event):
        self.console.close()
        self.thread.wait(2000)
        super().closeEvent(event)
