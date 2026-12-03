from __future__ import annotations

import pytest

from sra.platform.impact import CodeIndex
from sra.world.world import World, build_world


@pytest.fixture(scope="session")
def world() -> World:
    return build_world(11, "dev")


@pytest.fixture(scope="session")
def index(world: World) -> CodeIndex:
    return CodeIndex(world.codebase.files, list(world.catalog))
