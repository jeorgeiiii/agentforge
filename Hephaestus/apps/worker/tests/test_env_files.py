"""The worker image runs from /app; finding .env files must not look above the filesystem root."""
from pathlib import Path

import main


def test_env_paths_in_a_shallow_container_folder():
    assert main.env_paths(Path("/app")) == (Path("/app/.env"),)


def test_env_paths_in_the_repo():
    assert main.env_paths(Path("/repo/apps/worker")) == (Path("/repo/.env"), Path("/repo/apps/worker/.env"))
