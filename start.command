#!/bin/sh
# Double-click on macOS, or run ./start.command on Linux.
cd "$(dirname "$0")" || exit 1
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "Python 3.10 or newer is needed. Get it from https://www.python.org/downloads/"
  exit 1
fi
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
.venv/bin/python -c 'import PIL' 2>/dev/null || .venv/bin/python -m pip install -q -r requirements.txt || exit 1
exec .venv/bin/python -m local_meta_export "$@"
