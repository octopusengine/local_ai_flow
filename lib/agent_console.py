"""Single-owner line editor for the agent console and idle inbox wakeups."""
import codecs
from contextlib import contextmanager
import os
import shutil
import sys
import time
import unicodedata


@contextmanager
def keyboard():
    if os.name == "nt":
        import msvcrt

        def read():
            if not msvcrt.kbhit():
                time.sleep(0.08)
                return ""
            key = msvcrt.getwch()
            if key in ("\x00", "\xe0"):
                return {"H": "up", "P": "down", "K": "left", "M": "right",
                        "G": "home", "O": "end", "S": "delete"}.get(msvcrt.getwch(), "")
            return key
        yield read
        return

    import select
    import termios
    import tty

    fd = sys.stdin.fileno()
    original = termios.tcgetattr(fd)
    decoder = codecs.getincrementaldecoder(sys.stdin.encoding or "utf-8")("replace")

    def read():
        if not select.select([fd], [], [], 0.1)[0]:
            return ""
        key = os.read(fd, 1)
        if not key:
            raise EOFError
        if key == b"\x1b":
            while len(key) < 10 and select.select([fd], [], [], 0.03)[0]:
                part = os.read(fd, 1)
                if not part:
                    break
                key += part
                if len(key) > 2 and 64 <= part[0] <= 126:
                    break
            return {b"[A": "up", b"[B": "down", b"[C": "right", b"[D": "left",
                    b"[H": "home", b"[F": "end", b"[3~": "delete"}.get(key[1:], "")
        return decoder.decode(key)

    try:
        tty.setcbreak(fd, termios.TCSANOW)
        yield read
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, original)


class AgentLine:
    def __init__(self):
        self.text = self.draft = ""
        self.cursor = self.index = 0
        self.history = []

    def edit(self, key):
        if key in ("\x03", "\x04", "\x1a"):
            raise EOFError
        if key in ("\r", "\n"):
            line = self.text
            if line.strip():
                self.history = (self.history + [line])[-100:]
            self.index = len(self.history)
            self.text = self.draft = ""
            self.cursor = 0
            return line
        if key in ("\b", "\x7f") and self.cursor:
            self.cursor -= 1
            self.text = self.text[:self.cursor] + self.text[self.cursor+1:]
        elif key == "delete":
            self.text = self.text[:self.cursor] + self.text[self.cursor+1:]
        elif key in ("home", "\x01"):
            self.cursor = 0
        elif key in ("end", "\x05"):
            self.cursor = len(self.text)
        elif key in ("left", "right"):
            self.cursor = min(len(self.text), max(0, self.cursor + (1 if key == "right" else -1)))
        elif key in ("up", "down"):
            if self.index == len(self.history):
                self.draft = self.text
            self.index = min(len(self.history), max(0, self.index + (1 if key == "down" else -1)))
            self.text = self.draft if self.index == len(self.history) else self.history[self.index]
            self.cursor = len(self.text)
        elif len(key) == 1 and key.isprintable():
            prefix = unicodedata.normalize("NFC", self.text[:self.cursor] + key)
            self.text = prefix + self.text[self.cursor:]
            self.cursor = len(prefix)
        return None

    def read(self, label, wake=None):
        # Editor redraws can contain deleted text. Only log the submitted line.
        screen = sys.__stdout__ if sys.__stdout__ and sys.__stdout__.isatty() else sys.stdout
        get_label = label if callable(label) else None
        if get_label:
            label = get_label()

        def redraw():
            width = max(1, shutil.get_terminal_size().columns - 10)
            start = max(0, self.cursor - width)
            shown = self.text[start:start+width]
            back = len(shown) - (self.cursor - start)
            print("\r\033[2K" + label + shown + (f"\033[{back}D" if back else ""),
                  end="", flush=True, file=screen)

        with keyboard() as read:
            redraw()
            while True:
                key = read()
                if key:
                    line = self.edit(key)
                    if line is not None:
                        print("\r\033[2K", end="", file=screen)
                        print(label + line, flush=True)
                        return line
                    redraw()
                elif wake is not None and wake.is_set():
                    print("\r\033[2K", end="", flush=True, file=screen)
                    return None
                elif get_label and (updated := get_label()) != label:
                    label = updated
                    redraw()
