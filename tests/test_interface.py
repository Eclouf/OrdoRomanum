# -*- encoding:utf-8 -*-
"""L'interface Toga actuelle démarre. Remplacée à l'étape 5."""
import pytest

pytest.importorskip('toga_dummy')


def test_demarrage():
    from views.GUI.app import TogaApp
    app = TogaApp('Ordo Romanum', 'com.eclouf.ordoromanum')
    page = app.pages['main']
    assert app.main_window.content is page.container
    page.show_fest_callback(None)
    assert page.label_fest.text
    page.go_to_settings_callback(None)
    assert app.main_window.content is app.pages['settings'].container
