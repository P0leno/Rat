# Remka Capture Module
# Dependencies: mss, pyaudio, wave

import sys
import os
import subprocess
import base64
import time

def install_dependencies():
    subprocess.check_call([sys.executable, "-m", "pip", "install", "mss", "pyaudio", "--quiet"])

def capture_screen():
    import mss
    import mss.tools
    
    with mss.mss() as sct:
        monitor = sct.monitors[0]
        output = os.path.join(os.environ["TEMP"], "monitor-1.png")
        sct.shot(mon=0, output=output)
        
        with open(output, "rb") as f:
            data = f.read()
        
        os.remove(output)
        return base64.b64encode(data).decode()

if __name__ == "__main__":
    try:
        import mss
    except ImportError:
        install_dependencies()
        
    if len(sys.argv) > 1:
        if sys.argv[1] == "--screenshot":
            print(capture_screen())
