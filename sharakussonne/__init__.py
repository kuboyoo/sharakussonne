"""sharakussonne: a neural-network AI for Carcassonne (base game, two players)."""

from .network import LITE, MODEL, Network
from .player import Analysis, Candidate, Player

__all__ = ["LITE", "MODEL", "Analysis", "Candidate", "Network", "Player"]
__version__ = "1.0.0"
