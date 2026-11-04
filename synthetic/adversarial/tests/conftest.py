"""Session-wide v0.2 trees built from the committed catalogue, with temporary folders only."""

import pytest

from synthetic.adversarial.tests import support


@pytest.fixture(scope="session")
def cat():
    return support.catalogue()


@pytest.fixture(scope="session")
def built(cat):
    return support.build(cat)


@pytest.fixture(scope="session")
def generator(built):
    return built[0]


@pytest.fixture(scope="session")
def files(built):
    return built[1]


@pytest.fixture(scope="session")
def rendered(cat, files):
    return support.render(cat, files)
