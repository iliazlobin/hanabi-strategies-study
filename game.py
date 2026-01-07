"""Hanabi game state management."""

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

from card import Card, Color, create_deck
from player import Player


class ActionType(Enum):
    """Types of actions a player can take."""

    PLAY = "play"
    DISCARD = "discard"
    HINT_COLOR = "hint_color"
    HINT_NUMBER = "hint_number"


@dataclass
class Action:
    """An action taken by a player."""

    action_type: ActionType
    # For PLAY/DISCARD: card index in hand
    card_index: Optional[int] = None
    # For HINT: target player id
    target_player: Optional[int] = None
    # For HINT_COLOR
    hint_color: Optional[Color] = None
    # For HINT_NUMBER
    hint_number: Optional[int] = None
    # For HINT: which card index is the "first" target (for ordering conventions)
    # Number hints: first card = playable, others = info
    # Color hints: first card = discardable, others = info
    primary_target_index: Optional[int] = None


@dataclass
class TurnResult:
    """Result of a player's turn."""

    success: bool
    next_player_id: int
    action: Action
    # Additional info
    card_played: Optional[Card] = None
    card_discarded: Optional[Card] = None
    hint_matched_indices: Optional[List[int]] = None
    game_over: bool = False
    final_score: Optional[int] = None
    message: str = ""


@dataclass
class GameState:
    """Observable game state (what any player can see)."""

    current_player: int
    info_tokens: int
    fuse_tokens: int
    stacks: Dict[Color, int]  # color -> highest played number (0 if empty)
    discard_pile: List[Card]
    deck_size: int
    other_hands: Dict[int, List[Card]]  # player_id -> their hand (not current player)
    own_knowledge: List[dict]  # what current player knows about their cards
    turns_remaining: Optional[int]  # None if deck not empty, else countdown


class HanabiGame:
    """Main Hanabi game controller."""

    MAX_INFO_TOKENS = 8
    MAX_FUSE_TOKENS = 3
    CARDS_PER_PLAYER = {2: 5, 3: 5, 4: 4, 5: 4}  # players -> cards each

    def __init__(self, num_players: int = 5, seed: Optional[int] = None):
        """Initialize a new Hanabi game.

        Args:
            num_players: Number of players (2-5)
            seed: Random seed for deck shuffle (for reproducibility)
        """
        if not 2 <= num_players <= 5:
            raise ValueError("Number of players must be between 2 and 5")

        self.num_players = num_players
        self.cards_per_player = self.CARDS_PER_PLAYER[num_players]

        # Initialize tokens
        self.info_tokens = self.MAX_INFO_TOKENS
        self.fuse_tokens = self.MAX_FUSE_TOKENS

        # Initialize stacks (one per color, starts at 0)
        self.stacks: Dict[Color, int] = {color: 0 for color in Color}

        # Initialize deck and shuffle
        self.deck = create_deck()
        if seed is not None:
            random.seed(seed)
        random.shuffle(self.deck)

        # Discard pile
        self.discard_pile: List[Card] = []

        # Initialize players and deal cards
        self.players: List[Player] = []
        for i in range(num_players):
            player = Player(id=i)
            self.players.append(player)

        # Deal initial hands
        for _ in range(self.cards_per_player):
            for player in self.players:
                if self.deck:
                    player.add_card(self.deck.pop())

        # Game state
        self.current_player_idx = 0
        self.game_over = False
        self.turns_remaining: Optional[int] = None  # Set when deck empties

    def get_state(self, for_player: Optional[int] = None) -> GameState:
        """Get the current observable game state.

        Args:
            for_player: If specified, get state from this player's perspective
                       (they can't see their own cards)
        """
        if for_player is None:
            for_player = self.current_player_idx

        # Other players' hands (visible)
        other_hands = {}
        for p in self.players:
            if p.id != for_player:
                other_hands[p.id] = list(p.hand)

        # Current player's knowledge about their own cards
        own_knowledge = []
        player = self.players[for_player]
        for k in player.knowledge:
            own_knowledge.append(
                {
                    "known_color": k.known_color.value if k.known_color else None,
                    "known_number": k.known_number,
                    "possible_colors": [c.value for c in k.possible_colors],
                    "possible_numbers": list(k.possible_numbers),
                }
            )

        return GameState(
            current_player=self.current_player_idx,
            info_tokens=self.info_tokens,
            fuse_tokens=self.fuse_tokens,
            stacks={c: v for c, v in self.stacks.items()},
            discard_pile=list(self.discard_pile),
            deck_size=len(self.deck),
            other_hands=other_hands,
            own_knowledge=own_knowledge,
            turns_remaining=self.turns_remaining,
        )

    def get_score(self) -> int:
        """Calculate current score based on correctly played cards.

        Scoring:
        - Each correctly played card adds +1 point
        - Maximum score is 25 points (5 colors × 5 cards each)
        - Score = sum of all stack heights

        Example:
            Red: 1-2-3-4-5 = 5 points
            Blue: 1-2-3 = 3 points
            Green: 1-2-3-4 = 4 points
            Yellow: 1-2 = 2 points
            White: 1-2-3-4-5 = 5 points
            Total: 19 points
        """
        return sum(self.stacks.values())

    def is_playable(self, card: Card) -> bool:
        """Check if a card can be legally played."""
        return self.stacks[card.color] == card.number - 1

    def take_turn(self, action: Action) -> TurnResult:
        """Execute a player's turn.

        Args:
            action: The action to take

        Returns:
            TurnResult with outcome and next player info
        """
        if self.game_over:
            return TurnResult(
                success=False,
                next_player_id=self.current_player_idx,
                action=action,
                game_over=True,
                final_score=self.get_score(),
                message="Game is already over",
            )

        player = self.players[self.current_player_idx]
        result = TurnResult(
            success=True,
            next_player_id=(self.current_player_idx + 1) % self.num_players,
            action=action,
        )

        if action.action_type == ActionType.PLAY:
            result = self._handle_play(player, action, result)
        elif action.action_type == ActionType.DISCARD:
            result = self._handle_discard(player, action, result)
        elif action.action_type == ActionType.HINT_COLOR:
            result = self._handle_hint_color(player, action, result)
        elif action.action_type == ActionType.HINT_NUMBER:
            result = self._handle_hint_number(player, action, result)
        else:
            result.success = False
            result.message = f"Unknown action type: {action.action_type}"

        # Check for game over conditions
        if self.fuse_tokens <= 0:
            self.game_over = True
            result.game_over = True
            result.final_score = 0  # Explosion = 0 score
            result.message = "Game over: All fuse tokens lost!"
        elif self.get_score() == 25:
            self.game_over = True
            result.game_over = True
            result.final_score = 25
            result.message = "Perfect game! Score: 25"
        elif self.turns_remaining is not None:
            self.turns_remaining -= 1
            if self.turns_remaining <= 0:
                self.game_over = True
                result.game_over = True
                result.final_score = self.get_score()
                result.message = f"Game over: Final score {result.final_score}"

        # Advance to next player if game not over
        if not self.game_over:
            self.current_player_idx = result.next_player_id

        return result

    def _draw_card(self, player: Player) -> None:
        """Draw a card for a player if deck not empty."""
        if self.deck:
            player.add_card(self.deck.pop())
            # Check if deck just emptied
            # Set to num_players + 1 because it gets decremented at end of this turn
            if not self.deck and self.turns_remaining is None:
                self.turns_remaining = self.num_players + 1

    def _handle_play(
        self, player: Player, action: Action, result: TurnResult
    ) -> TurnResult:
        """Handle a play action."""
        if action.card_index is None or not 0 <= action.card_index < len(player.hand):
            result.success = False
            result.message = "Invalid card index for play"
            return result

        card = player.remove_card(action.card_index)
        result.card_played = card

        if self.is_playable(card):
            self.stacks[card.color] = card.number
            result.message = f"Played {card} successfully"
        else:
            self.discard_pile.append(card)
            self.fuse_tokens -= 1
            result.message = (
                f"Misplay! {card} cannot be played. Fuses: {self.fuse_tokens}"
            )

        self._draw_card(player)
        return result

    def _handle_discard(
        self, player: Player, action: Action, result: TurnResult
    ) -> TurnResult:
        """Handle a discard action."""
        if action.card_index is None or not 0 <= action.card_index < len(player.hand):
            result.success = False
            result.message = "Invalid card index for discard"
            return result

        card = player.remove_card(action.card_index)
        self.discard_pile.append(card)
        result.card_discarded = card

        # Regain info token
        if self.info_tokens < self.MAX_INFO_TOKENS:
            self.info_tokens += 1

        result.message = f"Discarded {card}. Info tokens: {self.info_tokens}"
        self._draw_card(player)
        return result

    def _handle_hint_color(
        self, player: Player, action: Action, result: TurnResult
    ) -> TurnResult:
        """Handle a color hint action."""
        if self.info_tokens <= 0:
            result.success = False
            result.message = "No info tokens available"
            return result

        if action.target_player is None or action.target_player == player.id:
            result.success = False
            result.message = "Invalid target player for hint"
            return result

        if action.hint_color is None:
            result.success = False
            result.message = "No color specified for hint"
            return result

        target = self.players[action.target_player]
        matching = target.receive_hint_color(action.hint_color)

        if not matching:
            result.success = False
            result.message = f"No {action.hint_color.value} cards in player {action.target_player}'s hand"
            return result

        # Mark primary target for ordering conventions
        # CRITICAL: Don't mark cards with number hints as primary for color hints
        # Number hints are for critical saves, not plays
        if action.primary_target_index is not None and action.primary_target_index in matching:
            knowledge = target.knowledge[action.primary_target_index]
            # Only set primary if card doesn't already have a number hint
            if knowledge.known_number is None:
                knowledge.is_primary_hint_target = True

        self.info_tokens -= 1
        result.hint_matched_indices = matching
        result.message = f"Hinted {action.hint_color.value} to player {action.target_player}: cards at {matching}"
        return result

    def _handle_hint_number(
        self, player: Player, action: Action, result: TurnResult
    ) -> TurnResult:
        """Handle a number hint action."""
        if self.info_tokens <= 0:
            result.success = False
            result.message = "No info tokens available"
            return result

        if action.target_player is None or action.target_player == player.id:
            result.success = False
            result.message = "Invalid target player for hint"
            return result

        if action.hint_number is None or not 1 <= action.hint_number <= 5:
            result.success = False
            result.message = "Invalid number for hint (must be 1-5)"
            return result

        target = self.players[action.target_player]
        matching = target.receive_hint_number(action.hint_number)

        if not matching:
            result.success = False
            result.message = (
                f"No {action.hint_number}s in player {action.target_player}'s hand"
            )
            return result

        # Mark primary target for ordering conventions
        if action.primary_target_index is not None and action.primary_target_index in matching:
            target.knowledge[action.primary_target_index].is_primary_hint_target = True

        self.info_tokens -= 1
        result.hint_matched_indices = matching
        result.message = f"Hinted {action.hint_number} to player {action.target_player}: cards at {matching}"
        return result
