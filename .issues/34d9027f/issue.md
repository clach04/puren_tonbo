Import-time crash when an exe exists but is not executable.

Symptom: `import puren_tonbo` fails entirely with PermissionError, so no tool runs.

Repro (live on this box, 2026-11-24):
    python3 -c "import puren_tonbo"
    PermissionError: [Errno 13] Permission denied: 'kr'

Cause: /usr/share/X11/xkb/symbols/kr (an X11 keyboard-layout file, mode 644, not a binary) is on PATH. GenericExe.exe_version_check() runs `kr --version` at import time (puren_tonbo/__init__.py:612) and catches only FileNotFoundError, so PermissionError escapes. Same pattern in AgeExe.exe_version_check() (~:1010).

Fix applied: catch OSError alongside FileNotFoundError in both exe_version_check() methods, log at debug. Verified: import now succeeds and the 173-test suite passes (101 skipped, missing optional deps).

Spawned from the ptgrep search-scope work (2026-11-24). Also listed in .planning/codebase/CONCERNS.md as a known bug.