# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Line protocol to the rig firmware (rig/firmware/rig_fw), over a serial port
or a pipe to the host-side simulator. Standard library only.

Every command ends with exactly one `OK ...` or `ERR ...` line. Sample lines
(`D t_us z raw hall contact phase`) and notes (`# ...`) may come before it.
"""
from __future__ import annotations

import os
import select
import subprocess
import termios
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIM = HERE.parent / "firmware" / "sim" / "build" / "rig_sim"


class RigError(RuntimeError):
    pass


@dataclass
class Sample:
    t_us: int       # firmware micros(), wraps at 2^32
    z: int          # stage position, microsteps, + down
    raw: int        # HX711 counts
    hall: int       # 12-bit ADC counts
    contact: int    # 1 = switch contacts closed
    phase: int      # 0 down, 1 dwell, 2 up, 9 free stream

    @classmethod
    def parse(cls, line: str) -> "Sample":
        f = line.split()
        return cls(int(f[1]), int(f[2]), int(f[3]), int(f[4]), int(f[5]), int(f[6]))


def kv(reply: str) -> dict[str, str]:
    """`OK a=1 b="x y"` -> {"a": "1", "b": "x y"}."""
    out: dict[str, str] = {}
    body = reply.split(" ", 1)[1] if " " in reply else ""
    key, val, quoted, buf = None, None, False, ""
    for ch in body + " ":
        if ch == '"':
            quoted = not quoted
            continue
        if ch == " " and not quoted:
            if "=" in buf:
                k, v = buf.split("=", 1)
                out[k] = v
            elif buf:
                out[buf] = ""
            buf = ""
        else:
            buf += ch
    return out


class Rig:
    def __init__(self, rfd: int, wfd: int, proc: subprocess.Popen | None = None):
        self.rfd, self.wfd, self.proc = rfd, wfd, proc
        self.buf = b""
        self.notes: list[str] = []

    # -- transport ---------------------------------------------------------
    @classmethod
    def open(cls, port: str, baud: int = 115200, settle_s: float = 2.0) -> "Rig":
        fd = os.open(port, os.O_RDWR | os.O_NOCTTY)
        attr = termios.tcgetattr(fd)
        speed = getattr(termios, f"B{baud}")
        attr[0] = 0                                   # iflag
        attr[1] = 0                                   # oflag
        attr[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attr[3] = 0                                   # lflag: raw
        attr[4] = attr[5] = speed
        attr[6][termios.VMIN] = 0
        attr[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, attr)
        rig = cls(fd, fd)
        time.sleep(settle_s)                          # boards that reset on open
        termios.tcflush(fd, termios.TCIFLUSH)
        rig.stop_stream()
        return rig

    @classmethod
    def sim(cls, world: str = "topre") -> "Rig":
        if not SIM.exists():
            raise RigError(f"simulator not built: run `make -C {SIM.parent.parent}`")
        p = subprocess.Popen([str(SIM), world], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return cls(p.stdout.fileno(), p.stdin.fileno(), p)

    def close(self) -> None:
        if self.proc:
            self.proc.stdin.close()
            self.proc.wait(5)
        else:
            os.close(self.rfd)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def write(self, text: str) -> None:
        os.write(self.wfd, (text + "\n").encode())

    def readline(self, timeout: float) -> str | None:
        end = time.monotonic() + timeout
        while b"\n" not in self.buf:
            left = end - time.monotonic()
            if left <= 0:
                return None
            r, _, _ = select.select([self.rfd], [], [], left)
            if r:
                chunk = os.read(self.rfd, 4096)
                if not chunk:
                    raise RigError("rig closed the connection")
                self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode(errors="replace").strip()

    # -- protocol ----------------------------------------------------------
    def cmd(self, text: str, timeout: float = 30.0, on_sample=None, quiet_timeout: float | None = None
            ) -> tuple[str, list[Sample]]:
        """Send one command; return (OK line, samples). Raises RigError on ERR
        or when nothing arrives for `timeout` seconds."""
        self.write(text)
        samples: list[Sample] = []
        while True:
            line = self.readline(timeout)
            if line is None:
                self.write("STOP")
                raise RigError(f"no reply to {text!r} within {timeout:.0f} s (sent STOP)")
            if not line:
                continue
            if line.startswith("D "):
                s = Sample.parse(line)
                samples.append(s)
                if on_sample:
                    on_sample(s)
            elif line.startswith("#"):
                self.notes.append(line)
            elif line.startswith("OK"):
                return line, samples
            elif line.startswith("ERR"):
                raise RigError(f"{text!r}: {line}")

    def stop_stream(self) -> None:
        self.write("STREAM 0")
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            line = self.readline(0.2)
            if line and line.startswith(("OK", "ERR")):
                break
        self.buf = b""

    def info(self) -> dict[str, str]:
        return kv(self.cmd("INFO")[0])

    def mean(self, n: int = 40, tare: bool = False) -> tuple[float, float]:
        r = kv(self.cmd(f"{'TARE' if tare else 'MEAN'} {n}", timeout=n * 0.2 + 5)[0])
        return float(r["mean"]), float(r["sd"])

    def move(self, z: int, v: float, timeout: float = 120.0) -> int:
        return int(kv(self.cmd(f"MOVE {int(z)} {int(v)}", timeout=timeout)[0])["pos"])
