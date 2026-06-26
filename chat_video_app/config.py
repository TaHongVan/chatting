from __future__ import annotations

import os
import re
from pathlib import Path


def load_local_env(base_dir: Path) -> None:
    env_path = base_dir / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        powershell_match = re.match(r'^\$env:([A-Za-z_][A-Za-z0-9_]*)\s*=\s*["\']?(.*?)["\']?$', line)
        plain_match = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*["\']?(.*?)["\']?$', line)
        match = powershell_match or plain_match
        if not match:
            continue

        key, value = match.groups()
        os.environ.setdefault(key, value)
