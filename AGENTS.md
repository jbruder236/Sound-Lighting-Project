# Git workflow

Keep GitHub updated after completing requested changes: commit the work and
push the current working branch to `origin`.

Prefer one cohesive commit per request, or up to a few commits when there are
distinct changes. Use descriptive commit subjects and bodies that explain the
resulting behavior and relevant validation. Avoid many small progress commits.

# Current hardware

The user confirmed on 2026-12-06 that only **strip 1** remains. It has 100
addressable LED groups and retains its existing **GPIO18 / physical pin 12**
connection. Use `--outputs pwm --count 100`. Strip 2 on GPIO13 is no longer
installed; dual-strip support is optional, not the current setup. Do not switch
the remaining strip back to the legacy GPIO21 output without a wiring change.
