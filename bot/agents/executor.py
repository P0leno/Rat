# Remka Executor Module

import sys
import subprocess
import os

def run(cmd):
    try:
        # Anti-debug check
        if sys.gettrace() is not None:
            return "Debugging detected"
            
        proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.PIPE)
        stdout, stderr = proc.communicate(timeout=30)
        
        try:
            return stdout.decode('cp866') + stderr.decode('cp866')
        except:
            return stdout.decode('utf-8', errors='ignore') + stderr.decode('utf-8', errors='ignore')
            
    except subprocess.TimeoutExpired:
        proc.kill()
        return "Timeout"
    except Exception as e:
        return str(e)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(run(" ".join(sys.argv[1:])))
