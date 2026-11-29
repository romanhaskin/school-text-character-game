import queue

from PyQt6.QtCore import QObject, pyqtSignal

_CLOSE = object()


class QtConsole(QObject):
    logged = pyqtSignal(str)
    waiting = pyqtSignal(str)
    echoed = pyqtSignal(str)

    MAIN_PROMPT = ">"

    def __init__(self):
        super().__init__()
        self._lines: queue.Queue = queue.Queue()

    def console_log(self, message: str) -> None:
        self.logged.emit(str(message))

    def get_str(self, message: str) -> str:
        self.waiting.emit(message)
        line = self._lines.get()
        if line is _CLOSE:
            raise EOFError
        return line

    def get_int(self, message: str) -> int:
        msg = message
        while True:
            try:
                return int(self.get_str(msg))
            except ValueError:
                msg = "Please, enter a valid integer: "

    def submit(self, *lines: str) -> None:
        for line in lines:
            self.echoed.emit(line)
            self._lines.put(line)

    def close(self) -> None:
        self._lines.put(_CLOSE)
