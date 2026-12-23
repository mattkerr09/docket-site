from __future__ import annotations
from pathlib import Path
import re
PREFIXES = ('Check-Engine-SEO', 'Docket')
APP_NAMES = ('Check Engine SEO.app', 'Docket.app')
VERSIONED = re.compile('^(?:Check-Engine-SEO-|Docket-|docket-)(\\d+\\.\\d+\\.\\d+)[-.]')

def select_path(folder: Path, names) -> Path:
    names = tuple(names)
    for name in names:
        path = folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f'no matching artifact in {folder}: {names}')

def dmg_hashes(text: str, version: str, names: dict | None=None) -> dict[str, str]:
    found = {}
    for arch in ('arm64', 'x86_64'):
        for prefix in PREFIXES:
            filename = f'{prefix}-{version}-{arch}.dmg'
            matches = re.findall(f'^([0-9a-fA-F]{{64}})\\s+\\*?{re.escape(filename)}\\s*$', text, re.M)
            if matches:
                if len(matches) != 1:
                    raise ValueError(f'release SHA256SUMS {arch}: expected one line for {filename}')
                found[arch] = matches[0].lower()
                if names is not None:
                    names[arch] = filename
                break
        if arch not in found:
            raise ValueError(f'release SHA256SUMS {arch}: no matching DMG for {version}')
    return found

def installer_names(version: str) -> tuple[str, ...]:
    return (f'Check-Engine-SEO-{version}-x64-setup.exe', f'Check Engine SEO_{version}_x64-setup.exe', f'Docket-{version}-x64-setup.exe', f'Docket_{version}_x64-setup.exe')
