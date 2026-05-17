import subprocess
import sys
import os

if __name__ == "__main__":
    app_path = os.path.join(os.path.dirname(__file__), 'app.py')
    print("Starting Secure File Management System...")
    subprocess.Popen([sys.executable, app_path])
    print("Server is running at http://127.0.0.1:5000")
