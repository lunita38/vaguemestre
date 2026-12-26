"""Fixtures communes."""

import pytest
from aioimaplib import IMAP4
from pytest_homeassistant_custom_component.common import mock_component

from custom_components.vaguemestre import gmail as module_gmail

from .faux_gmail import FauxGmail

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def no_frontend(hass):
    """Le paquet du frontend n'est pas installé pour les tests."""
    mock_component(hass, "frontend")
    hass.data.setdefault("frontend_extra_module_url", set())
    yield


@pytest.fixture
async def faux_gmail(socket_enabled, monkeypatch):
    async with FauxGmail() as serveur:
        monkeypatch.setattr(
            module_gmail.Gmail.__init__,
            "__defaults__",
            (lambda: IMAP4("127.0.0.1", serveur.port, timeout=5),),
        )
        yield serveur
