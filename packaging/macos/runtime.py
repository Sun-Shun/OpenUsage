"""Configure the bundled trust store and Finder's executable search path."""

import os
import sys
from pathlib import Path

bundle = Path(sys._MEIPASS)
os.environ.setdefault("SSL_CERT_FILE", str(bundle / "cacert.pem"))
home = Path.home()
search_paths = ("/opt/homebrew/bin", "/usr/local/bin", home / ".local/bin", home / ".opencode/bin", home / ".cargo/bin")
os.environ["PATH"] = os.pathsep.join([*(str(path) for path in search_paths), os.environ.get("PATH", os.defpath)])
