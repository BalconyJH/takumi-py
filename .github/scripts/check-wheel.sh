#!/bin/sh
# Run the same checks on native runners and inside the musllinux container.
set -eu
python_version=$(cat .python-version)
python .github/scripts/verify-distributions.py dist --wheel-only --math \
  --expected-version "${EXPECTED_VERSION:?}" --python "$python_version" --uv uv
python .github/scripts/test-wheel.py dist --python "$python_version" --uv uv \
  --junit-xml reports/regressions.xml
