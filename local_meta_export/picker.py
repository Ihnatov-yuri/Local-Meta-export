"""Open the normal file window of the operating system. Browsers hide file paths, so the app asks for them here."""

import shutil
import subprocess
import sys

from .media import QUIET

TITLE = "Choose all ZIP files of your export"

MAC = f'''
activate
set picked to choose file with prompt "{TITLE}" of type {{"zip", "public.zip-archive"}} default location (path to downloads folder) with multiple selections allowed
set out to ""
repeat with f in picked
  set out to out & POSIX path of f & linefeed
end repeat
return out'''

WINDOWS = f'''
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
$d = New-Object System.Windows.Forms.OpenFileDialog
$d.Title = "{TITLE}"; $d.Filter = "ZIP files (*.zip)|*.zip"; $d.Multiselect = $true
$d.InitialDirectory = Join-Path $env:USERPROFILE "Downloads"
$top = New-Object System.Windows.Forms.Form -Property @{{TopMost = $true}}
if ($d.ShowDialog($top) -eq "OK") {{ $d.FileNames }}'''


def command():
    if sys.platform == "darwin":
        return ["osascript", "-e", MAC]
    if sys.platform == "win32":
        return ["powershell", "-NoProfile", "-STA", "-Command", WINDOWS]
    if shutil.which("zenity"):
        return ["zenity", "--file-selection", "--multiple", "--separator=\n", f"--title={TITLE}", "--file-filter=ZIP files | *.zip"]
    if shutil.which("kdialog"):
        return ["kdialog", "--title", TITLE, "--multiple", "--separate-output", "--getopenfilename", ".", "*.zip"]
    return None


def choose_files():
    """The chosen paths. Empty when the window was closed."""
    out = subprocess.run(command(), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, **QUIET).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]
