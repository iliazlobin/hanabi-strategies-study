"""Player state management for Hanabi game."""
from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple

from card import Card, Color


@dataclass
class CardKnowledge:
    """What a player knows about one of their own cards."""
    known_color: Optional[Color] = None
    known_number: Optional[int] = None
    possible_colors: Set[Color] = field(default_factory=lambda: set(Color))
    possible_numbers: Set[int] = field(default_factory=lambda: {1, 2, 3, 4, 5})
    # Track if this card was the primary target of a hint (for ordering conventions)
    is_primary_hint_target: bool = False
    
    def apply_hint_color(self, color: Color, matches: bool) -> None:
        """Update knowledge based on a color hint."""
        if matches:
            self.known_color = color
            self.possible_colors = {color}
        else:
            self.possible_colors.discard(color)
    
    def apply_hint_number(self, number: int, matches: bool) -> None:
        """Update knowledge based on a number hint."""
        if matches:
            self.known_number = number
            self.possible_numbers = {number}
        else:
            self.possible_numbers.discard(number)


@dataclass
class Player:
    """A player in Hanabi."""
    id: int
    hand: List[Card] = field(default_factory=list)
    knowledge: List[CardKnowledge] = field(default_factory=list)
    
    def add_card(self, card: Card) -> None:
        """Add a card to the player's hand."""
        self.hand.append(card)
        self.knowledge.append(CardKnowledge())
    
    def remove_card(self, index: int) -> Card:
        """Remove and return a card from the hand."""
        card = self.hand.pop(index)
        self.knowledge.pop(index)
        return card
    
    def receive_hint_color(self, color: Color) -> List[int]:
        """Receive a color hint. Returns indices of matching cards."""
        matching = []
        for i, card in enumerate(self.hand):
            matches = card.color == color
            self.knowledge[i].apply_hint_color(color, matches)
            if matches:
                matching.append(i)
        return matching
    
    def receive_hint_number(self, number: int) -> List[int]:
        """Receive a number hint. Returns indices of matching cards."""
        matching = []
        for i, card in enumerate(self.hand):
            matches = card.number == number
            self.knowledge[i].apply_hint_number(number, matches)
            if matches:
                matching.append(i)
        return matching
    
    def hand_size(self) -> int:
        """Return current hand size."""
        return len(self.hand)
