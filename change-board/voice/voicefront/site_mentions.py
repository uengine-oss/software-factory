"""Resolve local names to candidates, never to action permissions."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def candidates(cfg, who, text):
    tool = os.environ.get("VOICE_SITE_DIRECTORY_TOOL")
    if not (cfg.direct_inbox and who == "access-key" and tool):
        return []
    try:
        path = Path(tool).resolve(strict=True)
        if not path.is_file() or path.name != 'site_directory.py':
            return []
        result = subprocess.run([sys.executable, "-I", "-B", str(path), "--query", "-"],
                                input=text, text=True, capture_output=True, timeout=4, check=True)
        rows = json.loads(result.stdout)
        if not isinstance(rows,list) or len(rows)>1000:
            return []
        return [dict(siteId=r['siteId'],siteName=r['siteName'][:160],customerName=r['customerName'][:160])
                for r in rows if re.fullmatch('ST-[0-9]{4}', r['siteId'])]
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return []
