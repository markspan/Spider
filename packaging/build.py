"""Build a standalone spider3d with Nuitka, the same way on every platform.

Run from the project folder, with Nuitka, PySide6 and numpy installed::

    python packaging/build.py

Windows gets ``dist/Spider3D.exe`` (one file); macOS gets
``dist/Spider3D.app``.  The GitHub workflow runs this script.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / 'dist'
NAME = 'Spider3D'
# The executable inside the macOS bundle.  It sits next to the package's data
# folder 'spider3d', and macOS ignores case, so it must not be called Spider3D.
MAC_EXECUTABLE = 'Spider3DApp'


def version():
    """The version from pyproject.toml."""
    for line in (ROOT / 'pyproject.toml').read_text().splitlines():
        if line.startswith('version'):
            return line.split('=', 1)[1].strip().strip('"')
    raise SystemExit('no version in pyproject.toml')


def nuitka_command(output_dir):
    """The Nuitka command line for this platform."""
    command = [
        sys.executable, '-m', 'nuitka', str(ROOT / 'packaging' / 'launch.py'),
        '--mode=app',               # one file; an app bundle on macOS
        '--enable-plugin=pyside6',
        '--include-package=spider3d',
        '--include-package-data=spider3d',   # the GLSL shaders
        '--nofollow-import-to=pytest,tests',
        f'--output-dir={output_dir}',
        f'--output-filename={MAC_EXECUTABLE if sys.platform == "darwin" else NAME}',
        f'--product-name={NAME}',
        f'--product-version={version()}',
        f'--file-version={version()}',
        '--assume-yes-for-downloads',
    ]
    if sys.platform == 'win32':
        command += ['--msvc=latest', '--windows-console-mode=attach']
    elif sys.platform == 'darwin':
        command += [f'--macos-app-name={NAME}', '--macos-app-mode=gui']
    return command


def main():
    """Build in a temporary folder, then move the program into ``dist``.

    Nuitka's scratch folders stay out of the project, where OneDrive or a
    virus scanner can lock them and make the clean-up fail.
    """
    work = Path(tempfile.mkdtemp(prefix='spider3d-nuitka-'))
    try:
        environment = dict(os.environ, PYTHONPATH=str(ROOT))
        subprocess.run(nuitka_command(work), check=True, env=environment)
        if sys.platform == 'darwin':
            found = list(work.glob('*.app'))
            target = DIST / f'{NAME}.app'
        else:
            found = list(work.glob(NAME + ('.exe' if sys.platform == 'win32' else '')))
            target = DIST / found[0].name if found else None
        if len(found) != 1:
            raise SystemExit(f'expected one program in {work}, found {found}')
        DIST.mkdir(exist_ok=True)
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        shutil.move(str(found[0]), str(target))
        print(f'built {target}')
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    main()
