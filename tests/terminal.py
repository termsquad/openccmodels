import os, pty, select, re, time, signal, fcntl, termios, struct

def start(*args):
    pid, fd = pty.fork()
    if not pid:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 44, 120, 0, 0))
        os.execvp("claude", ["claude", *args])
    return pid, fd

def read(fd, seconds):
    end = time.monotonic() + seconds
    data = b""
    while time.monotonic() < end:
        if select.select([fd], [], [], 0.1)[0]:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            data += chunk
    text = re.sub(rb'\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*?\x07)',b'',data)
    return ' '.join(text.decode("utf8", "ignore").split())

def stop(pid, fd):
    os.close(fd)
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
