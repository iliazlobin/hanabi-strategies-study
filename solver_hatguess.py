"""Enhanced Hat-Guessing Implementation for Hanabi.

Combines information-theoretic encoding with sophisticated inference and memory.

Core Improvements:
-----------------
1. Card Tracking: Monitor all played/discarded cards for inference
2. Multi-Priority System: Track multiple positions with detailed context
3. Smart Inference: Deduce playability from game state and probabilities
4. Strategic Decisions: Balance playing, hinting, and discarding intelligently
5. Rich Encoding: Prioritize critical and immediately playable cards

The encoding ensures each player can extract their own information while
maintaining enough context to make smart decisions even as game state evolves.
"""

from typing import Optional, Dict, List, Tuple, Set
from collections import defaultdict
from game import HanabiGame, Action, ActionType, Card
from card import Color, CARD_COUNTS
from solver import HanabiSolver


class CardInfo:
    """Detailed information about a card position."""
    def __init__(self, priority: int, reason: str, confidence: float = 1.0):
        self.priority = priority  # 0=play immediately, 1=play soon, 2=save, 3+=discard
        self.reason = reason  # Why this priority (for debugging)
        self.confidence = confidence  # How confident (0-1)
        self.learned_turn = 0


class HatGuessingSolver(HanabiSolver):
    """Enhanced hat-guessing solver with inference and memory."""
    
    MODULUS = 20  
    
    def __init__(self):
        super().__init__()
        # Enhanced position tracking with detailed context
        self.position_info: Dict[int, CardInfo] = {}
        self.last_hand_size = 5
        
        # Card tracking for inference
        self.played_cards: Dict[Color, List[int]] = defaultdict(list)  # color -> [numbers]
        self.discarded_cards: Dict[Color, List[int]] = defaultdict(list)
        self.turn_count = 0
        
        # Track visible cards to help with inference
        self.last_visible_cards: List[Card] = []
    
    def get_name(self) -> str:
        return "HatGuessingSolver"
    
    def decide_action(self, game: HanabiGame, player_idx: int) -> Action:
        """Decide action using enhanced hat-guessing with inference."""
        self.turn_count += 1
        player = game.players[player_idx]
        
        # Update card tracking from visible game state
        self._update_card_tracking(game)
        
        # Update hand knowledge if cards changed
        current_size = len([c for c in player.hand if c])
        if current_size != self.last_hand_size:
            self._update_position_info(game, player_idx)
        self.last_hand_size = current_size
        
        # Priority 1: Play immediately playable cards (priority 0, high confidence)
        immediate_play = self._find_immediate_play(game, player_idx)
        if immediate_play is not None:
            return Action(ActionType.PLAY, card_index=immediate_play)
        
        # Priority 2: Play inferred playable cards (deduce from complete knowledge)
        inferred_play = self._find_inferred_play(game, player_idx)
        if inferred_play is not None:
            return Action(ActionType.PLAY, card_index=inferred_play)
        
        # Priority 3: Always give encoded hint if tokens available
        if game.info_tokens > 0:
            hint = self._give_encoded_hint(game, player_idx)
            if hint:
                return hint
        
        # Priority 4: Discard safely when needed
        discard = self._find_safe_discard(game, player_idx)
        if discard is not None:
            return Action(ActionType.DISCARD, card_index=discard)
        
        # Last resort: discard rightmost (oldest card)
        for pos in range(len(player.hand) - 1, -1, -1):
            if player.hand[pos]:
                return Action(ActionType.DISCARD, card_index=pos)
        return Action(ActionType.DISCARD, card_index=0)
    
    
    def _update_card_tracking(self, game: HanabiGame):
        """Track played and discarded cards for inference."""
        # Update from stacks
        for color, stack_height in game.stacks.items():
            self.played_cards[color] = list(range(1, stack_height + 1))
        
        # Update from discard pile
        self.discarded_cards.clear()
        for card in game.discard_pile:
            self.discarded_cards[card.color].append(card.number)
    
    def _update_position_info(self, game: HanabiGame, player_idx: int):
        """Update position information when hand changes."""
        player = game.players[player_idx]
        new_info = {}
        for pos, card in enumerate(player.hand):
            if card and pos in self.position_info:
                new_info[pos] = self.position_info[pos]
        self.position_info = new_info
    
    def _find_immediate_play(self, game: HanabiGame, player_idx: int) -> Optional[int]:
        """Find cards marked as immediately playable with high confidence."""
        player = game.players[player_idx]
        
        # Create list to avoid modifying dict during iteration
        positions_to_check = list(self.position_info.items())
        positions_to_remove = []
        
        for pos, info in positions_to_check:
            if info.priority == 0 and info.confidence >= 0.8:
                # Verify card still exists and is actually playable
                if pos < len(player.hand) and player.hand[pos]:
                    card = player.hand[pos]
                    if game.stacks.get(card.color, 0) + 1 == card.number:
                        return pos
                    else:
                        # Info is stale - mark for removal
                        positions_to_remove.append(pos)
                else:
                    # Position no longer valid
                    positions_to_remove.append(pos)
        
        # Remove stale positions
        for pos in positions_to_remove:
            del self.position_info[pos]
        
        return None
    
    def _find_inferred_play(self, game: HanabiGame, player_idx: int) -> Optional[int]:
        """Deduce playable cards from game state and probabilities."""
        player = game.players[player_idx]
        
        # Check cards with secondary priority (priority 1) and good confidence
        for pos, info in sorted(self.position_info.items(), key=lambda x: x[1].priority):
            if info.priority == 1 and info.confidence >= 0.7:
                if pos < len(player.hand) and player.hand[pos]:
                    card = player.hand[pos]
                    if game.stacks.get(card.color, 0) + 1 == card.number:
                        return pos
        
        # Use knowledge system only for certain plays
        for pos in range(len(player.hand)):
            if player.hand[pos] and pos not in self.position_info:
                knowledge = player.knowledge[pos]
                card = player.hand[pos]
                
                # Only play if we know BOTH color and number
                if knowledge.known_color and knowledge.known_number:
                    if game.stacks.get(card.color, 0) + 1 == card.number:
                        return pos
        
        return None
    
    def _find_safe_discard(self, game: HanabiGame, player_idx: int) -> Optional[int]:
        """Find a safe card to discard (already played or duplicate)."""
        player = game.players[player_idx]
        
        # First priority: cards marked with very low priority
        if self.position_info:
            lowest_priority_pos = None
            lowest_priority_val = -1
            
            for pos, info in self.position_info.items():
                if info.priority > lowest_priority_val:
                    lowest_priority_val = info.priority
                    lowest_priority_pos = pos
            
            # Only discard if priority is genuinely low (3+)
            if lowest_priority_val >= 3 and lowest_priority_pos is not None:
                return lowest_priority_pos
        
        # Check for definitively safe discards
        for pos in range(len(player.hand) - 1, -1, -1):
            if player.hand[pos]:
                card = player.hand[pos]
                
                # Already played (stack is at this number or higher)
                if game.stacks.get(card.color, 0) >= card.number:
                    return pos
                
                # Duplicate visible in other hands
                if self._is_card_duplicate(game, player_idx, card):
                    return pos
        
        # Conservative: only discard oldest card if info tokens are getting full
        if game.info_tokens >= game.MAX_INFO_TOKENS - 2:
            # Discard rightmost (oldest) unknown card
            for pos in range(len(player.hand) - 1, -1, -1):
                if player.hand[pos] and pos not in self.position_info:
                    return pos
        
        return None
    
    def _is_card_duplicate(self, game: HanabiGame, player_idx: int, card: Card) -> bool:
        """Check if this card is visible in other players' hands."""
        count_in_others = 0
        total_count = CARD_COUNTS[card.number]
        
        for pidx, p in enumerate(game.players):
            if pidx != player_idx:
                for c in p.hand:
                    if c and c.color == card.color and c.number == card.number:
                        count_in_others += 1
        
        # If we see enough copies in others, this might be safe to discard
        return count_in_others >= total_count - 1
    
    def _give_strategic_hint(self, game: HanabiGame, hinter_idx: int) -> Optional[Action]:
        """Give hints prioritizing critical and immediately playable cards."""
        # Check if we have 5s that should be saved
        for target_idx in range(game.num_players):
            if target_idx == hinter_idx:
                continue
            
            five_pos = self._find_critical_five(game, target_idx)
            if five_pos is not None:
                card = game.players[target_idx].hand[five_pos]
                return Action(ActionType.HINT_NUMBER, target_player=target_idx,
                            hint_number=5, primary_target_index=five_pos)
        
        # Hint critical playable cards (last copies or chain enablers)
        for target_idx in range(game.num_players):
            if target_idx == hinter_idx:
                continue
            
            critical_play = self._find_critical_playable(game, target_idx)
            if critical_play is not None:
                card = game.players[target_idx].hand[critical_play]
                # Prefer color hints for plays (more specific)
                return Action(ActionType.HINT_COLOR, target_player=target_idx,
                            hint_color=card.color, primary_target_index=critical_play)
        
        # If someone has multiple playable cards, prioritize them
        best_target = None
        most_playable = 0
        
        for target_idx in range(game.num_players):
            if target_idx == hinter_idx:
                continue
            
            playable_count = self._count_playable_cards(game, target_idx)
            if playable_count > most_playable:
                most_playable = playable_count
                best_target = target_idx
        
        if best_target is not None and most_playable >= 2:
            # Hint the most useful playable card
            play_pos = self._find_playable_position(game, best_target)
            if play_pos is not None:
                card = game.players[best_target].hand[play_pos]
                return Action(ActionType.HINT_COLOR, target_player=best_target,
                            hint_color=card.color, primary_target_index=play_pos)
        
        # Otherwise, use encoded hint
        return self._give_encoded_hint(game, hinter_idx)
    
    def _find_critical_five(self, game: HanabiGame, player_idx: int) -> Optional[int]:
        """Find a 5 that's about to be discarded (chop position)."""
        hand = game.players[player_idx].hand
        # Check rightmost card (chop)
        for pos in range(len(hand) - 1, -1, -1):
            if hand[pos] and hand[pos].number == 5:
                # Only if this 5 is still needed
                if game.stacks.get(hand[pos].color, 0) < 5:
                    return pos
        return None
    
    def _count_playable_cards(self, game: HanabiGame, player_idx: int) -> int:
        """Count how many playable cards a player has."""
        hand = game.players[player_idx].hand
        count = 0
        for card in hand:
            if card and game.stacks.get(card.color, 0) + 1 == card.number:
                count += 1
        return count
    
    def _find_critical_playable(self, game: HanabiGame, player_idx: int) -> Optional[int]:
        """Find a playable card that's also critical (last copy or needed for chain)."""
        hand = game.players[player_idx].hand
        
        for pos, card in enumerate(hand):
            if card and game.stacks.get(card.color, 0) + 1 == card.number:
                # Check if it's the last copy
                if self._is_last_copy(game, card):
                    return pos
                # Or if it enables multiple plays
                if card.number <= 2:  # Low numbers enable chains
                    return pos
        
        return None
    
    def _is_last_copy(self, game: HanabiGame, card: Card) -> bool:
        """Check if this is the last remaining copy of this card."""
        discarded = self.discarded_cards[card.color].count(card.number)
        total = CARD_COUNTS[card.number]
        played = 1 if game.stacks.get(card.color, 0) >= card.number else 0
        
        return discarded + played >= total - 1
    
    
    def _process_direct_hint(self, game: HanabiGame, hint_action: Action, my_idx: int):
        """Process additional context when we receive a hint directly."""
        player = game.players[my_idx]
        
        # Mark all matching positions with appropriate priority
        if hint_action.action_type == ActionType.HINT_COLOR:
            for pos, card in enumerate(player.hand):
                if card and card.color == hint_action.hint_color:
                    if pos not in self.position_info:
                        # Secondary matches might be useful for later
                        priority = 1 if pos != hint_action.primary_target_index else 0
                        self.position_info[pos] = CardInfo(
                            priority=priority, reason="hint_match", confidence=0.7
                        )
        else:  # HINT_NUMBER
            for pos, card in enumerate(player.hand):
                if card and card.number == hint_action.hint_number:
                    if pos not in self.position_info:
                        priority = 1 if pos != hint_action.primary_target_index else 0
                        self.position_info[pos] = CardInfo(
                            priority=priority, reason="hint_match", confidence=0.7
                        )
    
    def _give_encoded_hint(self, game: HanabiGame, hinter_idx: int) -> Optional[Action]:
        """Give a hint encoding what each other player should do.
        
        Encoding:
        For each other player, assign a value:
        - 0 if they have a playable card at position 0
        - 1 if playable at position 1
        - 2 if playable at position 2
        - etc.
        - 10 if no playable card
        
        Sum these values mod MODULUS to get encoded value.
        Find a hint that produces this value.
        """
        encoded_sum = 0
        
        for pidx in range(game.num_players):
            if pidx == hinter_idx:
                continue
            
            # Find leftmost playable card position
            playable_pos = self._find_playable_position(game, pidx)
            value = playable_pos if playable_pos is not None else 10
            encoded_sum = (encoded_sum + value) % self.MODULUS
        
        # Find a hint that produces this encoded value
        return self._find_hint_with_value(game, hinter_idx, encoded_sum)
    
    def _find_playable_position(self, game: HanabiGame, player_idx: int) -> Optional[int]:
        """Find leftmost playable card position for a player."""
        hand = game.players[player_idx].hand
        for pos, card in enumerate(hand):
            if card and game.stacks.get(card.color, 0) + 1 == card.number:
                return pos
        return None
    
    def _find_hint_with_value(self, game: HanabiGame, hinter_idx: int,
                             target_value: int) -> Optional[Action]:
        """Find a hint that produces the target encoded value.
        
        Hint encoding: (target_player * 5 + color_or_number) mod MODULUS
        - Colors: 0-4
        - Numbers: 5-9 (for numbers 1-5, encoded as number+4)
        """
        for target_idx in range(game.num_players):
            if target_idx == hinter_idx:
                continue
            
            hand = game.players[target_idx].hand
            
            # Try colors
            for color_idx, color in enumerate([Color.RED, Color.YELLOW, Color.GREEN,
                                               Color.BLUE, Color.WHITE]):
                matching = [i for i, c in enumerate(hand) if c and c.color == color]
                if matching:
                    hint_val = (target_idx * 5 + color_idx) % self.MODULUS
                    if hint_val == target_value:
                        return Action(ActionType.HINT_COLOR, target_player=target_idx,
                                     hint_color=color, primary_target_index=matching[0])
            
            # Try numbers
            for num in range(1, 6):
                matching = [i for i, c in enumerate(hand) if c and c.number == num]
                if matching:
                    hint_val = (target_idx * 5 + (num + 4)) % self.MODULUS
                    if hint_val == target_value:
                        return Action(ActionType.HINT_NUMBER, target_player=target_idx,
                                     hint_number=num, primary_target_index=matching[0])
        
        # If can't find exact match, give any useful hint
        for target_idx in range(game.num_players):
            if target_idx == hinter_idx:
                continue
            playable_pos = self._find_playable_position(game, target_idx)
            if playable_pos is not None:
                card = game.players[target_idx].hand[playable_pos]
                return Action(ActionType.HINT_COLOR, target_player=target_idx,
                             hint_color=card.color, primary_target_index=playable_pos)
        
        return None
    
    def receive_hint(self, game: HanabiGame, hint_action: Action, hinter_idx: int,
                    my_idx: int):
        """Decode hint with enhanced context and confidence."""
        # Calculate hint value
        if hint_action.action_type == ActionType.HINT_COLOR:
            color_idx = [Color.RED, Color.YELLOW, Color.GREEN,
                        Color.BLUE, Color.WHITE].index(hint_action.hint_color)
            hint_value = (hint_action.target_player * 5 + color_idx) % self.MODULUS
        else:  # HINT_NUMBER
            hint_value = (hint_action.target_player * 5 + (hint_action.hint_number + 4)) % self.MODULUS
        
        # Calculate sum of other visible players
        visible_sum = 0
        for pidx in range(game.num_players):
            if pidx == my_idx or pidx == hinter_idx:
                continue
            
            playable_pos = self._find_playable_position(game, pidx)
            value = playable_pos if playable_pos is not None else 10
            visible_sum = (visible_sum + value) % self.MODULUS
        
        # Decode my position
        my_value = (hint_value - visible_sum) % self.MODULUS
        
        # Interpret the decoded value with confidence
        if my_value < 10:
            # Position my_value is playable - set high priority
            confidence = 0.9  # High confidence in decoded position
            
            # If I received the hint directly, boost confidence
            if hint_action.target_player == my_idx:
                confidence = 0.95
                
                # The primary target should be immediately playable
                if hint_action.primary_target_index is not None:
                    self.position_info[hint_action.primary_target_index] = CardInfo(
                        priority=0, reason="direct_hint_target", confidence=1.0
                    )
            
            # Store decoded position with context
            if my_value not in self.position_info or self.position_info[my_value].confidence < confidence:
                self.position_info[my_value] = CardInfo(
                    priority=0, reason="hat_decoded", confidence=confidence
                )
                self.position_info[my_value].learned_turn = self.turn_count
        
        # Also process if we're the target (additional context)
        if hint_action.target_player == my_idx:
            self._process_direct_hint(game, hint_action, my_idx)
