r"""Windows build and isolated smoke test. Run .build-env\Scripts\python.exe build_windows.py"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parent
BUILD = BASE / ".build"
EXE = BASE / "dist" / "0.4.0" / "LyraRGB.exe"


def main():
    if sys.platform != "win32":
        raise SystemExit("Build this Windows package on Windows.")
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lyra-tests-") as temp:
        env = dict(os.environ, LOCALAPPDATA=temp, APPDATA=temp, XDG_CONFIG_HOME=temp)
        subprocess.run([sys.executable, "lyra.pyw", "--test"], cwd=BASE,
                       env=env, check=True, timeout=45)
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--onefile", "--windowed",
            "--name", "LyraRGB", "--noconfirm", "--noupx", "--log-level", "WARN",
            "--specpath", str(BUILD), "--workpath", str(BUILD / "work"),
            "--distpath", str(EXE.parent), str(BASE / "lyra.pyw")
        ], cwd=BASE, check=True)
        subprocess.run([str(EXE), "--test"], cwd=temp, env=env, check=True,
                       timeout=45, creationflags=subprocess.CREATE_NO_WINDOW)
    print("Packaged GUI smoke test OK")
    print(EXE, EXE.stat().st_size, "bytes")
    print("SHA256", hashlib.sha256(EXE.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()


