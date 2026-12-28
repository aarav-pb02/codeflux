"""Internal CLI launcher. Wait for parent job containment before launching children."""
import json
import os
import signal
import subprocess
import sys
import threading


def main():
    value = json.loads(sys.stdin.buffer.readline())
    child = subprocess.Popen(value['command'], stdin=subprocess.PIPE, stdout=sys.stdout.buffer, stderr=sys.stderr.buffer)

    def parent_closed():
        if not os.read(sys.stdin.fileno(), 1) and child.poll() is None:
            if os.name == 'nt':
                child.kill()  # The parent's Windows Job closes and kills the complete tree.
            else:
                os.killpg(os.getpgrp(), signal.SIGKILL)
    threading.Thread(target=parent_closed, daemon=True).start()
    try:
        child.stdin.write(value['input'].encode('utf-8')); child.stdin.close()
    except BrokenPipeError:
        pass
    return child.wait()


if __name__ == '__main__':
    sys.exit(main())
