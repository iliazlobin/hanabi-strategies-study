"""Advanced solver using Hanabi conventions for 16-20 score range."""

import random
from typing import Optional

from card import Color
from conventions import (
    count_cards_in_deck,
    get_card_play_probability,
    get_chop_index,
    get_next_playable_cards,
    is_card_critical,
    is_card_playable_now,
    is_card_useful,
    should_save_card,
)
from game import Action, ActionType, HanabiGame
from solver import HanabiSolver


class ConventionSolver(HanabiSolver):
    """Advanced solver using Hanabi conventions.
    
    Target score: 16-20
    
    Key improvements over BaseSolver:
    1. Weighted probability calculations (accounts for card copies)
    2. Adaptive play thresholds (70% early → 40% endgame)
    3. Focused hints (only cards 0-2 steps from playable)
    4. Good touch principle (never hint trash)
    5. Priority-based hint selection
    """
    
    def _get_players_in_turn_order(self, game: HanabiGame, player_id: int) -> list[int]:
        """Get other players in turn order starting with next player.
        
        This prioritizes giving hints to players who can act on them soon.
        """
        players = []
        for offset in range(1, game.num_players):
            next_player = (player_id + offset) % game.num_players
            players.append(next_player)
        return players
    
    def get_name(self) -> str:
        return "ConventionSolver"
    
    def decide_action(self, game: HanabiGame, player_id: int) -> Action:
        """Decide action using conventions."""
        player = game.players[player_id]
        
        # Detect game phase
        is_early = len(game.deck) > 30
        is_mid = 15 < len(game.deck) <= 30
        is_late = len(game.deck) <= 15
        is_endgame = len(game.deck) <= 5 or game.turns_remaining is not None
        is_final = game.turns_remaining is not None
        
        # Priority 1: Play 100% certain cards
        certain_play = self._find_certain_play(game, player_id)
        if certain_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=certain_play)
        
        # Priority 1b: Play 1s and 2s aggressively
        aggressive_play = self._find_aggressive_early_play(game, player_id)
        if aggressive_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=aggressive_play)
        
        # Priority 2: Save critical cards on chop (if tokens available)
        if game.info_tokens > 0 and not is_final:
            save_hint = self._find_chop_save_hint(game, player_id)
            if save_hint is not None:
                return save_hint
        
        # Priority 3: Give play hints to enable immediate plays
        if game.info_tokens > 0 and not is_final:
            play_hint = self._find_play_hint(game, player_id)
            if play_hint is not None:
                return play_hint
        
        # Priority 4: Play with adaptive probability based on game state
        # Adjust threshold based on remaining fuse tokens (more conservative with fewer fuses)
        if is_early:
            base_threshold = 0.60  # Early: 60%+ (more aggressive to build stacks)
        elif is_mid:
            base_threshold = 0.50  # Mid: 50%+ (balanced aggression)
        elif is_late:
            base_threshold = 0.40  # Late: 40%+ (aggressive)
        else:
            base_threshold = 0.30  # Endgame: 30%+ (very aggressive!)
        
        # CRITICAL: If we have only 1 fuse left, require higher confidence (75%+)
        # but not too high or we'll never play anything
        if game.fuse_tokens == 1:
            threshold = max(base_threshold, 0.75)
        else:
            threshold = base_threshold
        
        probable_play = self._find_probable_play(game, player_id, threshold=threshold)
        if probable_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=probable_play)
        
        # Priority 5: Discard to regain tokens if out (not in final round)
        if game.info_tokens == 0 and not is_final:
            discard_idx = self._find_safe_discard(game, player_id)
            if discard_idx is not None:
                return Action(action_type=ActionType.DISCARD, card_index=discard_idx)
        
        # Priority 6: In final round OR with tokens, give completion hints
        # CRITICAL: In final round, hints can enable immediate plays!
        if game.info_tokens > 0:
            complete_hint = self._find_completion_hint(game, player_id)
            if complete_hint is not None:
                return complete_hint
        
        # Priority 7: Give informative hints (good touch principle)
        # CRITICAL: Even in final round, hints can set up plays
        if game.info_tokens > 0:
            info_hint = self._find_informative_hint(game, player_id)
            if info_hint is not None:
                return info_hint
        
        # Priority 8: Discard chop if no better option
        if not is_final:
            chop = get_chop_index(game, player_id)
            if chop is not None:
                return Action(action_type=ActionType.DISCARD, card_index=chop)
        
        # Last resort: random discard
        if player.hand:
            return Action(
                action_type=ActionType.DISCARD,
                card_index=random.randint(0, len(player.hand) - 1)
            )
        
        return Action(action_type=ActionType.DISCARD, card_index=0)
    
    def _find_certain_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Find a card that is 100% certain to be playable."""
        player = game.players[player_id]
        
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color is None or knowledge.known_number is None:
                continue
            
            next_needed = game.stacks[knowledge.known_color] + 1
            if knowledge.known_number == next_needed:
                return idx
        
        return None
    
    def _find_aggressive_early_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Play 1s and 2s aggressively to build stacks fast.
        
        Only plays if we know the number AND can verify it's playable.
        CRITICAL: Respects convention - only plays if it's the ONLY card with that number (single-card hint).
        """
        player = game.players[player_id]
        
        for idx, knowledge in enumerate(player.knowledge):
            # Must know the number
            if knowledge.known_number is None:
                continue
            
            # For 1s: play if we know it's a 1
            if knowledge.known_number == 1:
                # If we know the color, check that specific stack
                if knowledge.known_color is not None:
                    if game.stacks[knowledge.known_color] == 0:
                        return idx
                else:
                    # Don't know color - check convention
                    # Count how many cards in hand have known number 1
                    cards_with_1 = sum(1 for k in player.knowledge if k.known_number == 1)
                    
                    # CONVENTION: Only play if this is the ONLY card hinted as 1
                    # (single card hint = "play this now")
                    if cards_with_1 == 1:
                        # Additional safety: only if many stacks need 1s
                        stack_heights = list(game.stacks.values())
                        stacks_at_zero = sum(1 for h in stack_heights if h == 0)
                        if stacks_at_zero >= 3:
                            return idx
            
            # For 2s: play if we know it's a 2
            if knowledge.known_number == 2:
                # If we know the color, check that specific stack
                if knowledge.known_color is not None:
                    if game.stacks[knowledge.known_color] == 1:
                        return idx
                else:
                    # Don't know color - check convention
                    # Count how many cards in hand have known number 2
                    cards_with_2 = sum(1 for k in player.knowledge if k.known_number == 2)
                    
                    # CONVENTION: Only play if this is the ONLY card hinted as 2
                    if cards_with_2 == 1:
                        # Additional safety: only if many stacks need 2s
                        stack_heights = list(game.stacks.values())
                        stacks_at_one = sum(1 for h in stack_heights if h == 1)
                        if stacks_at_one >= 3:
                            return idx
        
        return None
    
    def _find_chop_save_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Find critical cards on chop that need saving."""
        next_player_id = (player_id + 1) % game.num_players
        save = self._check_player_chop_save(game, next_player_id)
        if save:
            return save
        
        for i in range(game.num_players):
            if i == player_id or i == next_player_id:
                continue
            save = self._check_player_chop_save(game, i)
            if save:
                return save
        
        return None
    
    def _check_player_chop_save(self, game: HanabiGame, target_id: int) -> Optional[Action]:
        """Check if a player has critical card on chop."""
        target = game.players[target_id]
        chop = get_chop_index(game, target_id)
        
        if chop is None:
            return None
        
        if should_save_card(game, target_id, chop):
            card = target.hand[chop]
            
            if card.number == 5:
                return Action(
                    action_type=ActionType.HINT_NUMBER,
                    target_player=target_id,
                    hint_number=5
                )
            else:
                return Action(
                    action_type=ActionType.HINT_COLOR,
                    target_player=target_id,
                    hint_color=card.color
                )
        
        return None
    
    def _find_play_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Find a hint that enables an immediate play with priority.
        
        Prioritizes next players and hints that touch multiple cards.
        For 1s/2s in early game, prefer number hints over completing knowledge.
        """
        best_hint = None
        best_priority = -1
        
        # Iterate in turn order (next player first)
        for i in self._get_players_in_turn_order(game, player_id):
            target = game.players[i]
            
            for idx, card in enumerate(target.hand):
                if not is_card_playable_now(game, card):
                    continue
                
                knowledge = target.knowledge[idx]
                
                # Already has complete knowledge, no hint needed
                if knowledge.known_color is not None and knowledge.known_number is not None:
                    continue
                
                # Determine best hint type for this card
                hint_type = None
                hint_value = None
                cards_touched = 0
                
                # For 1s: if multiple stacks need 1s, just hint the number (no color needed)
                if card.number == 1:
                    stacks_at_zero = sum(1 for h in game.stacks.values() if h == 0)
                    if stacks_at_zero >= 3 and knowledge.known_number is None:
                        # Just hint number 1, player can safely play
                        hint_type = ActionType.HINT_NUMBER
                        hint_value = 1
                        cards_touched = sum(1 for c in target.hand if c.number == 1)
                    elif knowledge.known_color is None:
                        # Few stacks need 1s, hint color for safety
                        hint_type = ActionType.HINT_COLOR
                        hint_value = card.color
                        cards_touched = sum(1 for c in target.hand if c.color == card.color)
                    elif knowledge.known_number is None:
                        # Already know color, complete with number
                        hint_type = ActionType.HINT_NUMBER
                        hint_value = 1
                        cards_touched = sum(1 for c in target.hand if c.number == 1)
                
                # For 2s: if multiple stacks need 2s, just hint the number
                elif card.number == 2:
                    stacks_at_one = sum(1 for h in game.stacks.values() if h == 1)
                    if stacks_at_one >= 3 and knowledge.known_number is None:
                        # Just hint number 2, player can safely play
                        hint_type = ActionType.HINT_NUMBER
                        hint_value = 2
                        cards_touched = sum(1 for c in target.hand if c.number == 2)
                    elif knowledge.known_color is None:
                        # Few stacks need 2s, hint color for safety
                        hint_type = ActionType.HINT_COLOR
                        hint_value = card.color
                        cards_touched = sum(1 for c in target.hand if c.color == card.color)
                    elif knowledge.known_number is None:
                        # Already know color, complete with number
                        hint_type = ActionType.HINT_NUMBER
                        hint_value = 2
                        cards_touched = sum(1 for c in target.hand if c.number == 2)
                
                # For other cards: prefer completing knowledge
                else:
                    if knowledge.known_color is None:
                        hint_type = ActionType.HINT_COLOR
                        hint_value = card.color
                        cards_touched = sum(1 for c in target.hand if c.color == card.color)
                    else:
                        hint_type = ActionType.HINT_NUMBER
                        hint_value = card.number
                        cards_touched = sum(1 for c in target.hand if c.number == card.number)
                
                if hint_type is None:
                    continue
                
                # Skip hints that touch only 1 card unless it's a 1 or 2
                if cards_touched == 1 and card.number > 2:
                    continue
                
                # Priority calculation
                # CRITICAL: Immediately playable cards get MASSIVE priority boost
                # This is _find_play_hint so all cards here are playable (distance 0)
                priority = 100  # Start very high for playable cards!
                
                # Higher priority for cards with partial knowledge (faster to complete)
                if knowledge.known_color is not None or knowledge.known_number is not None:
                    priority += 20
                else:
                    priority += 10
                
                # Boost for low numbers (1s and 2s build foundation)
                priority += (6 - card.number) * 2
                
                # Small boost for hints that touch multiple cards (efficiency)
                priority += (cards_touched - 1)
                
                # Boost for next player (higher priority = sooner turn)
                turn_distance = (i - player_id) % game.num_players
                priority += (game.num_players - turn_distance) * 3
                
                if priority > best_priority:
                    best_priority = priority
                    
                    if hint_type == ActionType.HINT_COLOR:
                        best_hint = Action(
                            action_type=ActionType.HINT_COLOR,
                            target_player=i,
                            hint_color=hint_value
                        )
                    else:
                        best_hint = Action(
                            action_type=ActionType.HINT_NUMBER,
                            target_player=i,
                            hint_number=hint_value
                        )
        
        return best_hint
    
    def _find_probable_play(self, game: HanabiGame, player_id: int, threshold: float) -> Optional[int]:
        """Find a card with probability >= threshold of being playable.
        
        Additional safety checks to prevent misplays with partial knowledge:
        - If we know color but not number: verify stack not complete
        - If we know number but not color: verify some stack needs that number
        """
        player = game.players[player_id]
        
        for idx in range(len(player.hand)):
            knowledge = player.knowledge[idx]
            prob = get_card_play_probability(game, player_id, idx)
            
            if prob < threshold:
                continue
            
            # Safety: if we know color but not number, check stack isn't complete
            if knowledge.known_color is not None and knowledge.known_number is None:
                stack_height = game.stacks[knowledge.known_color]
                if stack_height >= 5:
                    continue  # Can't play anything on complete stack
            
            # Safety: if we know number but not color, check some stack needs it
            if knowledge.known_number is not None and knowledge.known_color is None:
                any_stack_needs = any(
                    h == knowledge.known_number - 1
                    for h in game.stacks.values()
                )
                if not any_stack_needs:
                    continue  # No stack needs this number
            
            return idx
        
        return None
    
    def _find_completion_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Give hints to complete knowledge for cards 1 step from playable.
        
        Only hints cards that are 1 step away AND touches 3+ cards for good information.
        Cards 0 steps away (playable) should be caught by _find_play_hint.
        """
        best_hint = None
        best_priority = -1
        
        # Iterate in turn order
        for i in self._get_players_in_turn_order(game, player_id):
            target = game.players[i]
            
            for idx, card in enumerate(target.hand):
                knowledge = target.knowledge[idx]
                
                if knowledge.known_color and knowledge.known_number:
                    continue
                
                if not is_card_useful(game, card):
                    continue
                
                distance = card.number - game.stacks[card.color] - 1
                
                # Skip immediately playable (distance 0) - handled by _find_play_hint
                # Only hint cards 1 step away (distance 1)
                if distance != 1:
                    continue
                
                # Determine hint type and count touched cards
                hint_type = None
                hint_value = None
                cards_touched = 0
                
                if knowledge.known_color is None:
                    hint_type = ActionType.HINT_COLOR
                    hint_value = card.color
                    cards_touched = sum(1 for c in target.hand if c.color == card.color)
                else:
                    hint_type = ActionType.HINT_NUMBER
                    hint_value = card.number
                    cards_touched = sum(1 for c in target.hand if c.number == hint_value)
                
                # Priority calculation (lower than playable cards' 100+)
                priority = 30  # Base priority for cards 1 step away
                
                if knowledge.known_color is not None or knowledge.known_number is not None:
                    priority += 5
                
                if card.number <= 2:
                    priority += 3
                
                # Boost for touching many cards (information efficiency)
                priority += (cards_touched - 1) * 3
                
                # Boost for next player
                turn_distance = (i - player_id) % game.num_players
                priority += (game.num_players - turn_distance) * 2
                
                if priority > best_priority:
                    best_priority = priority
                    
                    if hint_type == ActionType.HINT_COLOR:
                        best_hint = Action(
                            action_type=ActionType.HINT_COLOR,
                            target_player=i,
                            hint_color=hint_value
                        )
                    else:
                        best_hint = Action(
                            action_type=ActionType.HINT_NUMBER,
                            target_player=i,
                            hint_number=hint_value
                        )
        
        return best_hint
    
    def _find_safe_discard(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Find a safe card to discard."""
        player = game.players[player_id]
        
        # Look for known useless cards
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color is not None and knowledge.known_number is not None:
                card = player.hand[idx]
                if not is_card_useful(game, card):
                    return idx
        
        # Otherwise discard chop if not critical
        chop = get_chop_index(game, player_id)
        if chop is not None:
            card = player.hand[chop]
            if not is_card_critical(game, card):
                return chop
        
        return None
    
    def _find_informative_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Give hints following good touch principle (never hint trash)."""
        best_hint = None
        best_score = -1
        
        # Iterate in turn order
        for i in self._get_players_in_turn_order(game, player_id):
            
            target = game.players[i]
            
            # Try color hints
            for color in Color:
                matching_indices = []
                score = 0
                touches_trash = False
                
                for idx, card in enumerate(target.hand):
                    if card.color == color:
                        matching_indices.append(idx)
                        knowledge = target.knowledge[idx]
                        
                        if not is_card_useful(game, card):
                            touches_trash = True
                            break
                        
                        if knowledge.known_color is None and knowledge.known_number is None:
                            distance = card.number - game.stacks[card.color] - 1
                            if distance <= 2:
                                score += (3 - distance) * 2
                
                if touches_trash or len(matching_indices) == 0:
                    continue
                
                # Require at least 2 cards touched unless it's a critical 5
                if len(matching_indices) == 1:
                    card = target.hand[matching_indices[0]]
                    if card.number != 5:
                        continue
                
                # Bonus for touching multiple cards
                score += len(matching_indices) * 3
                
                # Bonus for next player
                turn_distance = (i - player_id) % game.num_players
                score += (game.num_players - turn_distance) * 2
                
                if score > best_score:
                    best_score = score
                    best_hint = Action(
                        action_type=ActionType.HINT_COLOR,
                        target_player=i,
                        hint_color=color
                    )
            
            # Try number hints
            for number in range(1, 6):
                matching_indices = []
                score = 0
                touches_trash = False
                
                for idx, card in enumerate(target.hand):
                    if card.number == number:
                        matching_indices.append(idx)
                        knowledge = target.knowledge[idx]
                        
                        if not is_card_useful(game, card):
                            touches_trash = True
                            break
                        
                        if knowledge.known_color is None and knowledge.known_number is None:
                            distance = card.number - game.stacks[card.color] - 1
                            if distance <= 2:
                                score += (3 - distance) * 2
                        
                        if number <= 2:
                            score += 1
                
                if touches_trash or len(matching_indices) == 0:
                    continue
                
                # Require at least 2 cards touched unless it's a critical 5
                if len(matching_indices) == 1:
                    card = target.hand[matching_indices[0]]
                    if card.number != 5:
                        continue
                
                # Bonus for touching multiple cards
                score += len(matching_indices) * 3
                
                # Bonus for next player
                turn_distance = (i - player_id) % game.num_players
                score += (game.num_players - turn_distance) * 2
                
                if score > best_score:
                    best_score = score
                    best_hint = Action(
                        action_type=ActionType.HINT_NUMBER,
                        target_player=i,
                        hint_number=number
                    )
        
        return best_hint
