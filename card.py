"""Card representation for Hanabi game."""

from dataclasses import dataclass
from enum import Enum
from typing import List


class Color(Enum):
    """Card colors in Hanabi."""

    RED = "red"
    BLUE = "blue"
    GREEN = "green"
    YELLOW = "yellow"
    WHITE = "white"


@dataclass
class Card:
    """A single Hanabi card."""

    color: Color
    number: int  # 1-5

    def __repr__(self) -> str:
        return f"{self.color.value[0].upper()}{self.number}"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Card):
            return False
        return self.color == other.color and self.number == other.number

    def __hash__(self) -> int:
        return hash((self.color, self.number))


# Card distribution: number -> count per color
CARD_COUNTS = {
    1: 3,  # Three 1s per color
    2: 2,  # Two 2s per color
    3: 2,  # Two 3s per color
    4: 2,  # Two 4s per color
    5: 1,  # One 5 per color
}


def create_deck() -> List[Card]:
    """Create a full Hanabi deck (50 cards)."""
    deck = []
    for color in Color:
        for number, count in CARD_COUNTS.items():
            for _ in range(count):
                deck.append(Card(color=color, number=number))
    return deck
