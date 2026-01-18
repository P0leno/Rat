# Remka Collector Module
# Dependencies: sqlite3, shutil

import sys
import os
import sqlite3
import shutil
import base64
import json
import socket
import platform

def get_sysinfo():
    info = {
        "hostname": socket.gethostname(),
        "ip": socket.gethostbyname(socket.gethostname()),
        "os": platform.platform(),
        "cpu": platform.processor()
    }
    return json.dumps(info, indent=4)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "--sysinfo":
            print(get_sysinfo())
