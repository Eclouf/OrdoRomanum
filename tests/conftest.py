# -*- encoding:utf-8 -*-
import os

import pytest

# Interface testée sans ouvrir de fenêtre ; à définir avant l'import de toga
os.environ.setdefault('TOGA_BACKEND', 'toga_dummy')


@pytest.fixture(scope='session')
def ordination():
    from controllers.Ordinarium import Ordination
    return Ordination()


@pytest.fixture(scope='session')
def ordo_1955():
    from controllers.Ordo1955 import Ordo1955
    return Ordo1955()
