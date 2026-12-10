"""A hook for tests/unit/test_hooks.py: appends what it was given to HOOK_LOG; exits 2 (refusing) with a reason when
the payload's args has "refuse"."""

import json
import os
import sys

p = json.load(sys.stdin)
with open(os.environ["HOOK_LOG"], "a") as f:
    f.write(os.environ.get("KUROOTO_HOOK", "") + " " + json.dumps(p, sort_keys=True) + "\n")
if (p.get("args") or {}).get("refuse"):
    print("Refused by the test hook: no writes there.")
    sys.exit(2)
