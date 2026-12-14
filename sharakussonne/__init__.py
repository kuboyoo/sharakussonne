"""sharakussonne: a neural-network AI for Carcassonne (base game, two players)."""

from .network import LITE, MODEL, Network
from .player import Analysis, Candidate, Player
from .predict import Feature, Prediction

__all__ = ["LITE", "MODEL", "Analysis", "Candidate", "Feature", "Network", "Player", "Prediction"]
__version__ = "1.0.0"
