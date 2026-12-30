# -*- encoding:utf-8 -*-
import os

import pytest

# Interface testée sans ouvrir de fenêtre ; à définir avant l'import de toga
os.environ.setdefault('TOGA_BACKEND', 'toga_dummy')


@pytest.fixture(scope='session')
def ordination():
    from controllers.Ordinarium import Ordination
    return Ordination()
