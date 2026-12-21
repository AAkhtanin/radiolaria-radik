"""Attach one authorized stdio stream to the service, never a TCP listener."""
import os
import socket
import sys

if sys.argv[1:] or os.getuid()!=10001:
    raise SystemExit(2)
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
    sock.connect('/tmp/green-rc2-owner.sock')
    with sock.makefile('rb') as channel:
        while line := sys.stdin.buffer.readline(16385):
            if len(line)>16384 or not line.endswith(b'\n'):
                break
            sock.sendall(line)
            result = channel.readline(1048577)
            if not result or len(result)>1048576 or not result.endswith(b'\n'):
                break
            sys.stdout.buffer.write(result)
            sys.stdout.buffer.flush()
