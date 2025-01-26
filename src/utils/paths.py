import socket
from pathlib import Path

root_dir = Path(__file__).parent / ".." / ".."


def check_internet_connection() -> bool:
    try:
        host = socket.gethostbyname("1.1.1.1")
        s = socket.create_connection((host, 80), 2)
        s.close()
        return True
    except Exception:
        return False
