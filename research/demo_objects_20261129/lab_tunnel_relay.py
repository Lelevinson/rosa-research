"""Laptop-side relay: WSL 127.0.0.1:11439 -> lab Ollama (127.0.0.1:11439 on the lab) through Windows ssh.exe (key login, BatchMode).
Every connection opens its own `ssh.exe -W` stdio forward, so a dropped SSH session only affects that connection and the next one reconnects (auto-reconnect).
WSL has no SSH key; ssh.exe (Windows, via interop) holds the key. Nothing is exposed beyond WSL loopback. LABEL: demonstration only, not for the paper.
usage: python lab_tunnel_relay.py [listen_port=11439] [lab_port=11439]"""
import socket
import subprocess
import sys
import threading

LISTEN = int(sys.argv[1]) if len(sys.argv) > 1 else 11439
LAB = int(sys.argv[2]) if len(sys.argv) > 2 else 11439
SSH = ['ssh.exe', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-o', 'ServerAliveInterval=20', '-W', '127.0.0.1:%d' % LAB, 'lab-rosa']


def pump_in(conn, proc):
    try:
        while True:
            data = conn.recv(65536)
            if not data:
                break
            proc.stdin.write(data)
            proc.stdin.flush()
    except Exception:
        pass
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass


def handle(conn):
    proc = subprocess.Popen(SSH, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    threading.Thread(target=pump_in, args=(conn, proc), daemon=True).start()
    try:
        while True:
            data = proc.stdout.read1(65536)
            if not data:
                break
            conn.sendall(data)
    except Exception:
        pass
    finally:
        try:
            conn.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        conn.close()
        proc.kill()


def main():
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', LISTEN))
    server.listen(32)
    print('relay listening on 127.0.0.1:%d -> lab 127.0.0.1:%d' % (LISTEN, LAB), flush=True)
    while True:
        conn, _ = server.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == '__main__':
    main()
