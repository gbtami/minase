"""Check the exact engine and network pair that fishnet contributors receive."""

import queue
import subprocess
import sys
import threading
import time
from pathlib import Path


def main():
    binary, network = (Path(arg).resolve(strict=True) for arg in sys.argv[1:3])
    engine = subprocess.Popen(
        [str(binary), "--protocol", "usi"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    lines = queue.Queue()

    def read_output():
        for line in engine.stdout:
            lines.put(line.strip())
        lines.put(None)

    def send(command):
        print(">>", command)
        print(command, file=engine.stdin, flush=True)

    def wait_for(prefix):
        deadline = time.monotonic() + 60
        while True:
            line = lines.get(timeout=max(0, deadline - time.monotonic()))
            if line is None or line.startswith("info string error:"):
                raise RuntimeError(f"Minase failed while waiting for {prefix}: {line}")
            print("<<", line)
            if line.startswith(prefix):
                return line

    threading.Thread(target=read_output, daemon=True).start()
    try:
        send("usi")
        wait_for("usiok")
        send("setoption name RuleSet value lishogi")
        send(f"setoption name EvalFile value {network}")
        send("isready")
        wait_for("info string network_sha256 " + sys.argv[3])
        wait_for("readyok")
        send("usinewgame")
        send("position startpos")
        send("state")
        if not wait_for("state ").endswith(" status ongoing"):
            raise RuntimeError("Unexpected start position")
        send("go depth 1")
        if " score " not in wait_for("info depth 1 "):
            raise RuntimeError("Missing depth-one score")
        if wait_for("bestmove ").split()[1] in ("resign", "win", "(none)"):
            raise RuntimeError("Missing opening move")
        send("quit")
        if engine.wait(timeout=10):
            raise RuntimeError("Minase exited with an error")
    finally:
        if engine.poll() is None:
            engine.kill()
            engine.wait()


if __name__ == "__main__":
    main()
