from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
FAILS: list[str] = []

def check(ok: bool, msg: str) -> bool:
    print(('  ok    ' if ok else '  FAIL  ') + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok

def ps(command: str) -> str:
    env = {k: v for (k, v) in os.environ.items() if k.upper() != 'PSMODULEPATH'}
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', command], capture_output=True, text=True, timeout=180, env=env)
    return ((r.stdout or '').strip() + ('\n' + r.stderr.strip() if r.returncode and r.stderr else '')).strip()

def signature(path: Path) -> tuple[str, str]:
    status = ps(f"(Get-AuthenticodeSignature -LiteralPath '{path}').Status.ToString()").strip()
    subject = ps(f"(Get-AuthenticodeSignature -LiteralPath '{path}').SignerCertificate.Subject").strip()
    return (status or '?', subject)

def file_version(path: Path) -> str:
    return ps(f"(Get-Item -LiteralPath '{path}').VersionInfo.ProductVersion").strip()

def check_signed(path: Path, label: str) -> None:
    (status, subject) = signature(path)
    check(status == 'Valid' and 'Kerr & Company LLC' in subject, f'{label}: signature {status}, signer {subject[:70]!r}')

def install_dirs() -> list[Path]:
    return [Path(os.environ.get('LOCALAPPDATA', '')) / 'Docket', Path(os.environ.get('ProgramFiles', 'C:\\Program Files')) / 'Docket']

def find_install() -> Path | None:
    for d in install_dirs():
        if (d / 'docket.exe').is_file():
            return d
    return None

def install(setup: Path) -> Path | None:
    rc = subprocess.run([str(setup), '/S'], timeout=900).returncode
    check(rc == 0, f'{setup.name} /S exits 0 (got {rc})')
    folder = find_install()
    check(folder is not None, 'an installed docket.exe in %LOCALAPPDATA%\\Docket or %ProgramFiles%\\Docket')
    return folder

def all_exes(folder: Path) -> list[Path]:
    return sorted((p for p in folder.rglob('docket.exe')))

def record_install(folder: Path, tag: str) -> bool:
    print(f'  [{tag}] install folder: {folder}')
    for exe in all_exes(folder):
        print(f'  [{tag}]   {exe.relative_to(folder)}  version {file_version(exe)!r}')
    entries = ps("Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*','HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*' -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -match 'Docket|Check Engine' } | ForEach-Object { '{0} | {1} | {2}' -f $_.DisplayName, $_.DisplayVersion, $_.Publisher }")
    print(f"  [{tag}] uninstall entries: {entries or 'none found'}")
    links = ps("Get-ChildItem -Recurse -Filter *.lnk -Path $env:APPDATA\\Microsoft\\Windows\\'Start Menu', $env:ProgramData\\Microsoft\\Windows\\'Start Menu' -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'Docket|Check Engine' } | ForEach-Object { $_.FullName }")
    print(f"  [{tag}] start-menu shortcuts: {links or 'none found'}")
    desktop = ps("Get-ChildItem -Filter *.lnk -Path ([Environment]::GetFolderPath('Desktop')), ([Environment]::GetFolderPath('CommonDesktopDirectory')) -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'Docket|Check Engine' } | ForEach-Object { $_.FullName }")
    print(f"  [{tag}] desktop shortcuts: {desktop or 'none found'}")
    if tag != 'new':
        return True
    display = ps("(Get-ItemProperty -LiteralPath 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Docket' -ErrorAction SilentlyContinue).DisplayName")
    target = ps('$shell = New-Object -ComObject WScript.Shell; $shell.CreateShortcut("$env:APPDATA\\Microsoft\\Windows\\Start Menu\\Programs\\Check Engine SEO.lnk").TargetPath')
    errors = renamed_install_errors(folder, entries.splitlines(), links.splitlines(), display, target, desktop.splitlines())
    for error in errors:
        check(False, error)
    if not errors:
        check(True, 'one Check Engine SEO uninstall entry and Start menu shortcut, pointing at the same docket.exe, and no desktop Docket shortcut')
    return not errors

def renamed_install_errors(folder: Path, entries: list[str], links: list[str], display: str, target: str, desktop: list[str] | None=None) -> list[str]:
    errors = []
    if desktop is not None and any((Path(p).name.casefold() == 'docket.lnk' for p in desktop)):
        errors.append(f'a desktop Docket shortcut was left behind after the update, found {desktop}')
    if len(entries) != 1 or entries[0].split(' | ')[0] != 'Check Engine SEO':
        errors.append(f'expected one Check Engine SEO uninstall entry, found {entries}')
    if display != 'Check Engine SEO':
        errors.append('the HKCU Uninstall\\Docket key must display Check Engine SEO')
    if len(links) != 1 or Path(links[0]).name != 'Check Engine SEO.lnk':
        errors.append(f'expected one Check Engine SEO Start menu shortcut and no Docket shortcut, found {links}')
    if target.casefold() != str(folder / 'docket.exe').casefold():
        errors.append(f"the Check Engine SEO shortcut must point at {folder / 'docket.exe'}, found {target}")
    return errors

def run(argv: list[str], timeout: int=90) -> subprocess.CompletedProcess:
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)

def mcp_initialize(argv: list[str], label: str) -> None:
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    box: dict = {}

    def reader() -> None:
        try:
            box['line'] = proc.stdout.readline()
        except Exception as exc:
            box['err'] = str(exc)
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    try:
        init = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 'rename-verify', 'version': '0'}}}
        proc.stdin.write(json.dumps(init) + '\n')
        proc.stdin.flush()
        t.join(60)
        line = box.get('line', '')
        try:
            info = json.loads(line).get('result', {}).get('serverInfo', {})
        except Exception:
            info = {}
        check(info.get('name') == 'docket', f'{label}: initialize answered with serverInfo {info or repr(line[:120])}')
    finally:
        proc.kill()

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--from-setup', type=Path, required=True)
    ap.add_argument('--from-version', required=True)
    ap.add_argument('--to-setup', type=Path, required=True)
    ap.add_argument('--to-version', required=True)
    a = ap.parse_args()
    print('1. signatures of the two installers')
    check_signed(a.from_setup, f'published {a.from_version} installer')
    check_signed(a.to_setup, f'renamed {a.to_version} installer')
    print(f'2. install the published {a.from_version} silently')
    folder = install(a.from_setup)
    if folder is None:
        return 1
    record_install(folder, 'old')
    old_versions = {file_version(p) for p in all_exes(folder)}
    check(any((v.startswith(a.from_version) for v in old_versions)), f'the old install reports {a.from_version} (saw {sorted(old_versions)})')
    print(f'3. install the renamed {a.to_version} over it')
    folder2 = install(a.to_setup)
    if folder2 is None:
        return 1
    check(folder2 == folder, f'the same folder was updated in place ({folder2} vs {folder})')
    record_install(folder2, 'new')
    for exe in all_exes(folder2):
        v = file_version(exe)
        if v:
            check(v.startswith(a.to_version), f'{exe.relative_to(folder2)} reports {v!r} (want {a.to_version})')
        else:
            print(f"  note  {exe.relative_to(folder2)} has no version resource (the published build's engine exe has none either); its version is read from `docket version` below")
        check_signed(exe, str(exe.relative_to(folder2)))
    print('4. the checkengine launcher, and the docket command unchanged')
    launchers = sorted(folder2.rglob('checkengine.cmd'))
    if check(bool(launchers), f'checkengine.cmd exists in the install tree ({[str(p.relative_to(folder2)) for p in launchers]})'):
        cmd = launchers[0]
        engine = cmd.parent / 'docket.exe'
        check(engine.is_file(), "the launcher sits next to the engine's docket.exe")
        for (label, argv) in (('checkengine.cmd version', ['cmd', '/c', str(cmd), 'version']), ('docket.exe version', [str(engine), 'version'])):
            r = run(argv)
            out = (r.stdout + r.stderr).strip()
            check(r.returncode == 0 and a.to_version in out, f'{label} exits 0 and names {a.to_version}: {out[:120]!r}')
        r = run(['cmd', '/c', str(cmd), '--help'])
        print('  help (first lines):', ' | '.join((r.stdout + r.stderr).strip().splitlines()[:3])[:200])
        print('5. MCP initialize through both commands')
        mcp_initialize(['cmd', '/c', str(cmd), 'mcp'], 'checkengine.cmd mcp')
        mcp_initialize([str(engine), 'mcp'], 'docket.exe mcp')
    print('RESULT:', 'FAIL' if FAILS else 'ok', '-', len(FAILS), 'failed check(s)')
    return 1 if FAILS else 0
if __name__ == '__main__':
    sys.exit(main())
