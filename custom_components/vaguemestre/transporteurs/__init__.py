"""Les transporteurs reconnus. Pour en ajouter un : une ligne dans `autres.py`, ou un fichier ici.

L'ordre compte : le premier dont l'expéditeur correspond l'emporte.
"""

from .autres import AUTRES
from .base import Texte, Transporteur
from .colis_prive import ColisPrive
from .dpd import Dpd
from .gls import Gls
from .gofo import Gofo
from .laposte import LaPoste
from .mondial_relay import MondialRelay

TRANSPORTEURS: dict[str, Transporteur] = {
    t.cle: t for t in (Gofo(), Dpd(), LaPoste(), ColisPrive(), MondialRelay(), Gls(), *AUTRES)
}

__all__ = ["TRANSPORTEURS", "Texte", "Transporteur"]
