`usage_error()` is called but never defined in ptwebcp.py.

Call site: puren_tonbo/tools/ptwebcp.py:233 (missing search path).

Impact: NameError at runtime instead of a usage message.

Context: the same bug existed in ptgrep.py:355,363 and ptig.py:1632 and was fixed in commit a4bf239 ("ptgrep: define usage_error(), called but never defined") by adding a module-level usage_error(message) to ptgrep.py plus a USAGE constant. ptig picks it up through its existing `from puren_tonbo.tools import ptgrep` import. ptwebcp.py was deliberately left out of that change's scope.

Fix: import ptgrep in ptwebcp.py and call ptgrep.usage_error(msg), or add a local definition.

Spawned from the ptgrep search-scope work (2026-11-24). Also listed in .planning/codebase/CONCERNS.md.