# Contributing

Use the Yerux version listed in the README and run `bash check.sh`, which refuses another version (set
`YERUX_VERSION` to test one on purpose). Add a test for the behavior you change. A drawing change adds or updates a
golden image; read [Testing](docs/testing.md) first, because a changed golden needs a person to look at the picture.

Rules the code keeps: integer arithmetic only, every arithmetic overflow and every index checked (never removed
to go faster), every input size capped in `limits.yx` before memory is reserved, and a doc comment on every public
name (`python3 tools/check_docs.py`). Changing the public API means regenerating `docs/API.txt`:
`bash tools/api.sh > docs/API.txt`.

CI runs the same command with Yerux 3.2.7. Set the repository variable `YERUX_VERSION` to test another release.
