# -*- encoding:utf-8 -*-
import os

import pytest

# La fenêtre se teste sans s'ouvrir à l'écran ; à définir avant la création de l'application Qt
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


@pytest.fixture(scope='session')
def ordination():
    from controllers.Ordinarium import Ordination
    return Ordination()


@pytest.fixture(scope='session')
def ordo_1906():
    from controllers.Ordo1906 import Ordo1906
    return Ordo1906()


@pytest.fixture(scope='session')
def ordo_1939():
    from controllers.Ordo1939 import Ordo1939
    return Ordo1939()


@pytest.fixture(scope='session')
def ordo_1954():
    from controllers.Ordo1954 import Ordo1954
    return Ordo1954()


@pytest.fixture(scope='session')
def ordo_1955():
    from controllers.Ordo1955 import Ordo1955
    return Ordo1955()
