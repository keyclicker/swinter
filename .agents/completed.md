# Completed

Finished issues, newest first. Moved here from `issues.md`.

## SW-2 Choose the stack and the source format

Done 2026-11-30. Outcome in `general-plan.md`, "Stack".

Tried on Inter Roman: `fontc` 2.0.1 from `.glyphspackage`, from UFO +
designspace and from `.fontra`; `ufoLib2` 0.19.1 and `glyphsLib`
6.17.2 round trips; `fontspector` 1.9; `diffenator3` 1.1.4. UFO +
designspace won: the only format where both compiling and scripted
writing work today.

## SW-1 Start the repo from an Inter snapshot

Done 2026-11-30, commit `4f5f496`.

One root commit holding the tree of `rsms/inter@353b61b9f`, unchanged.
Inter's history (1,955 commits, 552 MB) and its 76 tags are left out:
the snapshot packs to about 10 MB. Upstream fixes can still be
cherry-picked from a temporary `upstream` remote.
