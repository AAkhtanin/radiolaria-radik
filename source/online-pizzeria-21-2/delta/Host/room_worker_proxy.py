"""Entry point in one role relay. Only its own directory's Unix socket is mounted."""
import contextlib
import os
import select
import signal
import socket
import subprocess
import threading

SOCKET = '/radik-directory/directory.sock'

def forward(conn, slots):
    try:
        with conn, socket.socket(socket.AF_UNIX) as upstream:
            upstream.settimeout(8)
            upstream.connect(SOCKET)
            for peer in (conn, upstream):
                peer.settimeout(15)
            while True:
                ready, _, _ = select.select([conn, upstream], [], [], 30)
                if not ready:
                    return
                for peer in ready:
                    packet = peer.recv(65536)
                    if not packet:
                        return
                    (upstream if peer is conn else conn).sendall(packet)
    except OSError:
        pass
    finally:
        slots.release()

def main():
    os.makedirs('/run/sshd', mode=0o755, exist_ok=True)
    slots = threading.BoundedSemaphore(8)
    with socket.create_server(('127.0.0.1', 29443), backlog=8) as listener:
        listener.settimeout(.75)
        ssh = subprocess.Popen(['/usr/sbin/sshd', '-D', '-e', '-f', '/enrollment/sshd_config'])
        def terminate(*_):
            ssh.terminate()
        signal.signal(signal.SIGTERM, terminate)
        try:
            while ssh.poll() is None:
                try:
                    conn, _ = listener.accept()
                except socket.timeout:
                    continue
                if slots.acquire(blocking=False):
                    threading.Thread(target=forward, args=(conn, slots), daemon=True).start()
                else:
                    conn.close()
            return ssh.returncode
        finally:
            with contextlib.suppress(ProcessLookupError):
                ssh.terminate()
            ssh.wait(timeout=10)

if __name__ == '__main__':
    raise SystemExit(main())
