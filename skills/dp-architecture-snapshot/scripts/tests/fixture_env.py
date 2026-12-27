"""The environment of every git call and script run in the tests of this dir."""

from __future__ import annotations

import os
import tempfile

# The caller's git settings (identity, signing, hooks), a GIT_DIR set by a git hook, or a git repo above the temp dir
# must not reach the fixture repos or the script under test.
ENV = {
    **{name: value for name, value in os.environ.items() if not name.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CEILING_DIRECTORIES": tempfile.gettempdir(),
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "t@e",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "t@e",
    "PYTHONDONTWRITEBYTECODE": "1",
}
