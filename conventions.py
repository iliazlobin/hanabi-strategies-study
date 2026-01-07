"""Hanabi conventions for high-level play.

This module implements standard Hanabi conventions that enable
teams to score 16-20+ points consistently:

1. Chop Convention: The rightmost card without any hints is the "chop"
   - Players will discard their chop by default
   - Save hints protect critical cards on chop

2. Play Hints: When giving a hint about playable cards
   - Focus is on the card that should be played NOW
   - Complete knowledge for playable cards

3. Good Touch Principle: Every hinted card should be useful
   - Don't hint cards that will be discarded later
   - All touched cards should eventually be played

4. Card Counting: Track exact probabilities
   - What cards are possible based on deck/discard/visible
   - Make plays with 60-80% confidence in mid/late game
"""

from typing import Optional, Set, Tuple
from card import Card, Color, CARD_COUNTS
from game import HanabiGame


def get_chop_index(game: HanabiGame, player_id: int) -> Optional[int]:
    """Get the index of a player's chop (rightmost card without hints).
    
    The chop is the card that will be discarded next if no action is taken.
    Returns None if all cards have been hinted.
    """
    player = game.players[player_id]
    
    # Search from right to left for first card with no knowledge
    for idx in range(len(player.hand) - 1, -1, -1):
        knowledge = player.knowledge[idx]
        if knowledge.known_color is None and knowledge.known_number is None:
            return idx
    
    return None


def is_card_critical(game: HanabiGame, card: Card) -> bool:
    """Check if a card is critical (losing it would make perfect score impossible).
    
    Critical cards:
    - All 5s (only one copy each)
    - Last remaining copy of any card
    """
    if card.number == 5:
        return True
    
    # Count how many of this card are in discard pile
    discarded = sum(
        1 for c in game.discard_pile
        if c.color == card.color and c.number == card.number
    )
    
    total_copies = CARD_COUNTS[card.number]
    return discarded >= total_copies - 1  # Last copy


def is_card_playable_now(game: HanabiGame, card: Card) -> bool:
    """Check if a card can be played right now."""
    return game.stacks[card.color] == card.number - 1


def is_card_useful(game: HanabiGame, card: Card) -> bool:
    """Check if a card is useful (could be played eventually).
    
    A card is useless if:
    - It's already been played (stack is at or above this number)
    - It's needed but we've discarded all copies of the prerequisite
    """
    current_stack = game.stacks[card.color]
    
    # Already played this or higher
    if current_stack >= card.number:
        return False
    
    # Check if we can still reach this card
    for needed_num in range(current_stack + 1, card.number):
        discarded = sum(
            1 for c in game.discard_pile
            if c.color == card.color and c.number == needed_num
        )
        if discarded >= CARD_COUNTS[needed_num]:
            return False  # All prerequisites discarded
    
    return True


def count_remaining_copies(game: HanabiGame, color: Color, number: int) -> int:
    """Count how many copies of a specific card are still available.
    
    Available = Total - Discarded - Played
    """
    total = CARD_COUNTS[number]
    
    # Count discarded
    discarded = sum(
        1 for c in game.discard_pile
        if c.color == color and c.number == number
    )
    
    # Count played (if stack is at this number or higher, card was played)
    played = 1 if game.stacks[color] >= number else 0
    
    return total - discarded - played


def get_card_play_probability(game: HanabiGame, player_id: int, card_idx: int) -> float:
    """Calculate probability that a card is playable right now.
    
    Uses knowledge about the card and what's visible/discarded to compute
    the probability that this card matches what we need.
    
    This uses WEIGHTED probabilities based on how many copies remain.
    """
    player = game.players[player_id]
    knowledge = player.knowledge[card_idx]
    
    # Count what cards are possible given our knowledge
    # Use weighted count: card with 2 copies remaining is 2x more likely
    possible_weights: dict[Tuple[Color, int], int] = {}
    
    for color in Color:
        if knowledge.known_color is not None and color != knowledge.known_color:
            continue
        
        for number in range(1, 6):
            if knowledge.known_number is not None and number != knowledge.known_number:
                continue
            
            # Check if this color/number is still possible
            remaining = count_remaining_copies(game, color, number)
            
            # Subtract copies we can see in other players' hands
            seen_in_hands = 0
            for other_player in game.players:
                if other_player.id == player_id:
                    continue
                for other_card in other_player.hand:
                    if other_card.color == color and other_card.number == number:
                        seen_in_hands += 1
            
            # Weight by how many unseen copies exist
            unseen = remaining - seen_in_hands
            if unseen > 0:
                possible_weights[(color, number)] = unseen
    
    if not possible_weights:
        return 0.0
    
    total_weight = sum(possible_weights.values())
    
    # Count weighted probability of playable cards
    playable_weight = sum(
        weight for (color, number), weight in possible_weights.items()
        if game.stacks[color] == number - 1
    )
    
    return playable_weight / total_weight


def should_save_card(game: HanabiGame, player_id: int, card_idx: int) -> bool:
    """Determine if a specific card needs a save hint.
    
    Save if:
    - Card is critical AND on chop position
    - Card is critical AND player has no knowledge about it
    """
    player = game.players[player_id]
    card = player.hand[card_idx]
    knowledge = player.knowledge[card_idx]
    
    # Not critical, no need to save
    if not is_card_critical(game, card):
        return False
    


def get_next_playable_cards(game: HanabiGame) -> list[Tuple[Color, int]]:
    """Get all cards that are immediately playable right now."""
    playable = []
    for color in Color:
        next_number = game.stacks[color] + 1
        if next_number <= 5:
            playable.append((color, next_number))
    return playable


def count_cards_in_deck(game: HanabiGame) -> dict[Tuple[Color, int], int]:
    """Count how many of each card remain in the deck (not visible, not discarded)."""
    counts = {}
    
    # Start with total copies
    for color in Color:
        for number in range(1, 6):
            total = CARD_COUNTS[number]
            
            # Subtract discarded
            discarded = sum(
                1 for c in game.discard_pile
                if c.color == color and c.number == number
            )
            
            # Subtract played (in stacks)
            played = 1 if game.stacks[color] >= number else 0
            
            # Subtract visible in all players' hands
            visible = sum(
                1 for player in game.players
                for card in player.hand
                if card.color == color and card.number == number
            )
            
            in_deck = total - discarded - played - visible
            if in_deck > 0:
                counts[(color, number)] = in_deck
    
    return counts
    # Has some knowledge, probably safe
    if knowledge.known_color is not None or knowledge.known_number is not None:
        return False
    
    # Critical with no knowledge - needs save
    return True
