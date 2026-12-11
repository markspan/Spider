"""Entry script for the Nuitka build (see .github/workflows/build.yml).

Nuitka compiles a script, not ``python -m spider3d``; this does the same.
"""
import sys

from spider3d.app import main

if __name__ == '__main__':
    sys.exit(main())
