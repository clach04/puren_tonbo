`usage_error()` is called but never defined in three tools.

Call sites:
- puren_tonbo/tools/ptgrep.py:355, :363 (missing search term / path)
- puren_tonbo/tools/ptig.py:1632 (missing search path)
- puren_tonbo/tools/ptwebcp.py:233 (missing search path)

Impact: NameError at runtime instead of a usage message.

Fix applied in ptgrep.py: module-level `usage_error(message)` that prints the message plus USAGE and exits 2. ptig.py imports it via the existing `from puren_tonbo.tools import ptgrep`. Also hoisted the usage string to a module-level USAGE constant (main() had a local `usage` shadowing it, which would have made a module-level `usage` read as a NameError).

NOT fixed: ptwebcp.py:233 still calls an undefined usage_error. Left out of scope for that change; needs the same one-line import or a local definition.

Spawned from the ptgrep search-scope work (2026-11-24). Also listed in .planning/codebase/CONCERNS.md.