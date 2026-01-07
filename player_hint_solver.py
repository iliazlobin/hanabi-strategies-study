"""PlayerHintSolver - Uses clearer hint conventions.

Key Conventions:
1. COLOR hints: 
   - To unknown cards = playable NOW (first card marked *)
   - To known-color cards = REDUNDANT hint reinforcing "play this now"
   - Others in multi-card hint = informational (hold for later)
2. NUMBER hints: ONLY for critical cards (especially 5s - don't discard until color hint to play)
3. Free discard: Cards with NO hints are safe to discard
4. Turn order priority: Hint next player only
"""

import random
from typing import Optional, List, Tuple
from game import HanabiGame, Action, ActionType, Card
from player import Player
from conventions import (
    get_chop_index,
    is_card_playable_now,
    is_card_useful,
    is_card_critical,
    get_card_play_probability
)


class PlayerHintSolver:
    """Solver using player-to-player hint conventions with positional meaning."""
    
    def decide_action(self, game: HanabiGame, player_id: int) -> Action:
        """Decide action using convention-based hints.
        
        Priority order:
        1. Play certain/hinted cards (HIGHEST PRIORITY)
        2. Give play hints to next players
        3. Save critical cards
        4. Discard safely
        """
        player = game.players[player_id]
        
        # Phase detection
        cards_drawn = 30 - len(game.deck)
        is_early = cards_drawn < 10
        is_mid = 10 <= cards_drawn < 20
        is_late = cards_drawn >= 20
        is_final = game.turns_remaining is not None
        
        # Risk assessment based on fuses and deck state
        low_fuses = game.fuse_tokens <= 1
        cards_remaining = len(game.deck)
        is_late_game = cards_remaining <= 5  # Late game: take calculated risks
        
        # Priority 1: Play certain cards (complete knowledge) - HIGHEST PRIORITY
        certain_play = self._find_certain_play(game, player_id)
        if certain_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=certain_play)
        
        # Priority 1.5: Play cards deduced from number hints (inference)
        # If we have number hint and can see all other cards of that number, deduce color
        inferred_play = self._find_inferred_number_play(game, player_id)
        if inferred_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=inferred_play)
        
        # Priority 2: Play based on FIRST-CARD convention (primary targets)
        first_card_play = self._find_first_card_play(game, player_id)
        if first_card_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=first_card_play)
        
        # Priority 2.5: LATE GAME - Calculated risk plays based on probability
        # When deck is low and we have spare fuses, play high-probability cards
        if is_late_game and game.fuse_tokens >= 2:
            probability_play = self._find_probability_play(game, player_id)
            if probability_play is not None:
                return Action(action_type=ActionType.PLAY, card_index=probability_play)
        
        # Priority 3: Give play hints (modified in late game)
        # LATE GAME: Maximize information to ALL players, not just next player
        # NORMAL GAME: Give hints to next player only
        # Strategic token management: don't give hints at low tokens if player+2 has critical card
        # CRITICAL: Allow hints in final round - that's when we need them most!
        # BUT: Skip hints on the absolute last turn - no one can use them!
        is_last_turn = game.turns_remaining == 1
        if game.info_tokens > 0 and not is_last_turn:
            # Try next player hint first (preserve convention)
            play_hint = self._find_next_player_play_hint(game, player_id)
            
            # In late game, if no good next-player hint, consider all players
            if play_hint is None and is_late_game:
                play_hint = self._find_best_info_hint(game, player_id)
            
            if play_hint is not None:
                # Skip strategic token logic in final round - just hint everything
                if is_final:
                    return play_hint
                
                # LOOK-AHEAD: If we're at Info=1, giving this hint will leave next player at Info=0
                # Check if ANY player has critical card that would be unprotected
                if game.info_tokens == 1:
                    # Check all players for critical cards on chop
                    for check_player_id in range(game.num_players):
                        if self._has_critical_chop(game, check_player_id):
                            # Someone has critical card - save it instead of play hint!
                            critical_save = self._find_critical_save_hint(game, player_id)
                            if critical_save is not None:
                                return critical_save
                            # If no critical save hint available (already hinted), then give play hint
                            break
                
                # At low tokens (not final), check if we risk losing a critical card
                if game.info_tokens <= 2:
                    # Check if current player has any hinted cards (might be critical saves)
                    current_player = game.players[player_id]
                    has_hinted_cards = any(
                        k.known_color is not None or k.known_number is not None
                        for k in current_player.knowledge
                    )
                    
                    # Check if player 2 positions ahead has critical card on chop
                    if not has_hinted_cards and self._has_critical_chop(game, (player_id + 2) % game.num_players):
                        # Skip the hint, go to discard to replenish tokens
                        pass
                    else:
                        return play_hint
                else:
                    return play_hint
        
        # Priority 4: Save critical cards on chop (number hints)
        # In final round, no new cards drawn, so critical saves less important
        # Skip on last turn - no one can use the hint!
        if game.info_tokens > 0 and not is_final and not is_last_turn:
            critical_save = self._find_critical_save_hint(game, player_id)
            if critical_save is not None:
                return critical_save
        
        # Priority 5: Discard known useless cards
        known_discard = self._find_known_discard(game, player_id)
        if known_discard is not None:
            return Action(action_type=ActionType.DISCARD, card_index=known_discard)
        
        # Priority 5.5: Smart inference - discard known colors on nearly complete stacks
        # If stack is at 4, only the 5 is needed. If card has color but no number hint,
        # it's NOT the critical 5, so safe to discard.
        inferred_safe_discard = self._find_inferred_safe_discard(game, player_id)
        if inferred_safe_discard is not None:
            return Action(action_type=ActionType.DISCARD, card_index=inferred_safe_discard)
        
        # Priority 6: Discard chop (rightmost with NO hints) - safe under new convention
        # Convention: If no number hint, it's not critical. If no color hint, no play signal.
        chop = get_chop_index(game, player_id)
        if chop is not None:
            chop_card = player.hand[chop]
            knowledge = player.knowledge[chop]
            
            # NEW CONVENTION: Cards without number hints are safe to discard
            # Color hints mean "play", number hints mean "critical save"
            if knowledge.known_number is None:
                # Completely unhinted or color-only = safe to discard
                return Action(action_type=ActionType.DISCARD, card_index=chop)
            
            # If chop has number hint (critical save), it might be critical
            # Emergency: try to discard something else or give a hint
            if game.info_tokens > 0:
                emergency_hint = self._find_any_hint(game, player_id)
                if emergency_hint is not None:
                    return emergency_hint
            
            # Last resort: have to discard the chop even if it has number hint
            return Action(action_type=ActionType.DISCARD, card_index=chop)
        
        # Last resort: random discard
        if player.hand:
            return Action(action_type=ActionType.DISCARD, card_index=0)
        
        return Action(action_type=ActionType.DISCARD, card_index=0)
    
    def _find_certain_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Play cards with complete knowledge that are playable."""
        player = game.players[player_id]
        
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color is None or knowledge.known_number is None:
                continue
            
            card = player.hand[idx]
            if is_card_playable_now(game, card):
                return idx
        
        return None
    
    def _find_inferred_safe_discard(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Infer cards are safe to discard based on stack state and missing critical hints.
        
        Smart inference:
        - If stack is at 4, only the 5 is playable/needed
        - If you have known color for that stack but NO number hint (critical save)
        - Then you can deduce it's NOT the 5, so safe to discard
        
        Similar logic for complete stacks (at 5) and complete rows.
        """
        from card import Color
        
        player = game.players[player_id]
        
        for idx, knowledge in enumerate(player.knowledge):
            # Need known color but no number hint (otherwise it's marked critical)
            if knowledge.known_color is None or knowledge.known_number is not None:
                continue
            
            color = knowledge.known_color
            stack_height = game.stacks[color]
            
            # Case 1: Stack is complete (at 5) - ALL cards of this color are useless
            if stack_height == 5:
                return idx
            
            # Case 2: Stack is at 4 - only the 5 is needed
            # If this card were the 5, it would have been hinted as critical (number hint)
            # No number hint → NOT the 5 → safe to discard
            if stack_height == 4:
                return idx
            
            # Case 3: Row is complete (all stacks at this number or higher)
            # If you know the number and the row is complete, it's already played
            if knowledge.known_number is not None:
                min_stack = min(game.stacks.values())
                if knowledge.known_number <= min_stack:
                    return idx
        
        return None
    
    def _find_inferred_number_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Infer card color from number hint if all other cards of that number are visible.
        
        Example: If you have ?3 and can see R3, B3, G3, Y3 all played/visible,
        you must have W3 - play it if playable.
        """
        from card import Color
        
        player = game.players[player_id]
        all_colors = list(Color)
        
        for idx, knowledge in enumerate(player.knowledge):
            # Need number hint but no color hint yet
            if knowledge.known_number is None or knowledge.known_color is not None:
                continue
            
            number = knowledge.known_number
            
            # Check which colors of this number are visible/played
            visible_colors = set()
            
            # Check played cards
            for color in all_colors:
                if game.stacks[color] >= number:
                    visible_colors.add(color)
            
            # Check discarded cards
            for card in game.discard_pile:
                if card.number == number:
                    visible_colors.add(card.color)
            
            # Check other players' hands
            for other_id, other_player in enumerate(game.players):
                if other_id == player_id:
                    continue
                for card in other_player.hand:
                    if card.number == number:
                        visible_colors.add(card.color)
            
            # Check our own hand (other cards we know)
            for other_idx, other_knowledge in enumerate(player.knowledge):
                if other_idx == idx:
                    continue
                if other_knowledge.known_number == number and other_knowledge.known_color:
                    visible_colors.add(other_knowledge.known_color)
            
            # If we can see 4 out of 5 colors, deduce the missing one
            if len(visible_colors) == 4:
                missing_color = (set(all_colors) - visible_colors).pop()
                # Check if this deduced card is playable
                actual_card = player.hand[idx]
                if actual_card.color == missing_color and is_card_playable_now(game, actual_card):
                    return idx
        
        return None
    
    def _calculate_card_probability(self, game: HanabiGame, player_id: int, card_idx: int) -> dict:
        """Calculate probability of what a card could be based on visible information.
        
        Returns dict with possible cards and their probabilities.
        """
        from card import Color
        
        player = game.players[player_id]
        knowledge = player.knowledge[card_idx]
        
        # Count what cards are still possible (unseen)
        all_colors = list(Color)
        all_numbers = [1, 2, 3, 4, 5]
        
        # Start with all possibilities
        possible_cards = {}
        for color in all_colors:
            for number in all_numbers:
                # Card count in deck: 1s=3, 2-4=2, 5s=1
                if number == 1:
                    count = 3
                elif number == 5:
                    count = 1
                else:
                    count = 2
                possible_cards[(color, number)] = count
        
        # Remove cards we can see in other players' hands
        for other_id, other_player in enumerate(game.players):
            if other_id == player_id:
                continue
            for card in other_player.hand:
                key = (card.color, card.number)
                possible_cards[key] = max(0, possible_cards[key] - 1)
        
        # Remove discarded cards
        for card in game.discard_pile:
            key = (card.color, card.number)
            possible_cards[key] = max(0, possible_cards[key] - 1)
        
        # Remove played cards
        for color in all_colors:
            for number in range(1, game.stacks[color] + 1):
                key = (color, number)
                possible_cards[key] = max(0, possible_cards[key] - 1)
        
        # Remove cards we know in our own hand
        for idx, other_knowledge in enumerate(player.knowledge):
            if idx == card_idx:
                continue
            if other_knowledge.known_color and other_knowledge.known_number:
                key = (other_knowledge.known_color, other_knowledge.known_number)
                possible_cards[key] = max(0, possible_cards[key] - 1)
        
        # Filter by known color/number
        if knowledge.known_color:
            possible_cards = {k: v for k, v in possible_cards.items() if k[0] == knowledge.known_color}
        if knowledge.known_number:
            possible_cards = {k: v for k, v in possible_cards.items() if k[1] == knowledge.known_number}
        
        # Calculate probabilities
        total = sum(possible_cards.values())
        if total == 0:
            return {}
        
        probabilities = {k: v / total for k, v in possible_cards.items() if v > 0}
        return probabilities
    
    def _find_probability_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Find a card with high probability of being playable.
        
        In late game with spare fuses, take calculated risks.
        Threshold: 70% probability of being playable
        """
        player = game.players[player_id]
        threshold = 0.70  # 70% confidence
        
        for idx, knowledge in enumerate(player.knowledge):
            # Skip cards with complete knowledge (handled in Priority 1)
            if knowledge.known_color and knowledge.known_number:
                continue
            
            # Calculate probabilities
            probabilities = self._calculate_card_probability(game, player_id, idx)
            if not probabilities:
                continue
            
            # Sum probability of all playable cards
            playable_prob = 0.0
            for (color, number), prob in probabilities.items():
                if game.stacks[color] + 1 == number:
                    playable_prob += prob
            
            # If probability is above threshold, play it!
            if playable_prob >= threshold:
                return idx
        
        return None
    
    def _find_best_info_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """In late game, find hint that maximizes information gain to ANY player.
        
        Score hints by:
        1. Number of cards touched that are playable
        2. Number of new information bits provided
        3. Completing stacks/rows (still high priority)
        """
        from card import Color
        
        best_hint = None
        best_score = -1
        
        # Check ALL players (not just next)
        for target_id in range(game.num_players):
            if target_id == player_id:
                continue
            
            target = game.players[target_id]
            
            # Try color hints
            for color in list(Color):
                matching_cards = [i for i, c in enumerate(target.hand) if c.color == color]
                if not matching_cards:
                    continue
                
                score = self._score_info_hint(game, target, target_id, matching_cards, is_color=True)
                if score > best_score:
                    best_score = score
                    # Find first playable card as primary (skip cards with number hints)
                    primary_idx = matching_cards[0]
                    for idx in matching_cards:
                        knowledge = target.knowledge[idx]
                        # Skip cards with number hints - they're critical saves
                        if knowledge.known_number is not None:
                            continue
                        if is_card_playable_now(game, target.hand[idx]):
                            primary_idx = idx
                            break
                    
                    best_hint = Action(
                        action_type=ActionType.HINT_COLOR,
                        target_player=target_id,
                        hint_color=color,
                        primary_target_index=primary_idx
                    )
            
            # Try number hints
            for number in [1, 2, 3, 4, 5]:
                matching_cards = [i for i, c in enumerate(target.hand) if c.number == number]
                if not matching_cards:
                    continue
                
                score = self._score_info_hint(game, target, target_id, matching_cards, is_color=False)
                if score > best_score:
                    best_score = score
                    primary_idx = matching_cards[0]
                    for idx in matching_cards:
                        if is_card_playable_now(game, target.hand[idx]):
                            primary_idx = idx
                            break
                    
                    best_hint = Action(
                        action_type=ActionType.HINT_NUMBER,
                        target_player=target_id,
                        hint_number=number,
                        primary_target_index=primary_idx
                    )
        
        return best_hint
    
    def _score_info_hint(self, game: HanabiGame, target: Player, target_id: int, 
                         matching_indices: List[int], is_color: bool) -> int:
        """Score a hint based on information value."""
        from card import Color
        
        score = 0
        
        # Points for each playable card touched
        for idx in matching_indices:
            card = target.hand[idx]
            if is_card_playable_now(game, card):
                score += 100
                # Huge bonus for completing stacks
                if card.number == 5:
                    score += 500
        
        # Points for new information provided
        for idx in matching_indices:
            knowledge = target.knowledge[idx]
            if is_color and knowledge.known_color is None:
                score += 20  # New color info
            if not is_color and knowledge.known_number is None:
                score += 20  # New number info
        
        # Bonus for more cards touched (more info)
        score += len(matching_indices) * 5
        
        return score
    
    def _find_first_card_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Play based on FIRST-CARD convention: primary-marked cards are playable.
        
        Convention: When a COLOR hint marks a card as primary (*), it means PLAY IT NOW.
        Number hints are for critical saves, not plays.
        """
        player = game.players[player_id]
        
        # STRICT CONVENTION: Only play cards explicitly marked as primary targets with COLOR
        # Cards with number hints are critical saves - don't play even if they later get color info
        for idx, knowledge in enumerate(player.knowledge):
            if not (hasattr(knowledge, 'is_primary_hint_target') and knowledge.is_primary_hint_target):
                continue
            
            # Only play if marked as primary by COLOR hint (no prior number hint)
            # If it has a number hint, it was saved as critical - don't play
            if knowledge.known_color is not None and knowledge.known_number is None:
                return idx
        
        return None
    
    def _has_critical_chop(self, game: HanabiGame, player_id: int) -> bool:
        """Check if player has a critical card on chop."""
        player = game.players[player_id]
        chop = get_chop_index(game, player_id)
        if chop is None:
            return False
        
        chop_card = player.hand[chop]
        return is_card_critical(game, chop_card)
    
    def _find_critical_save_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Give NUMBER hints to save critical cards on next player's chop.
        
        NEW CONVENTION: Number hints are ONLY for critical cards (especially 5s).
        This allows players to freely discard cards without number hints.
        Only hint the NEXT player (simplified coordination).
        """
        # Only check next player (offset=1)
        target_id = (player_id + 1) % game.num_players
        target = game.players[target_id]
        
        chop = get_chop_index(game, target_id)
        if chop is None:
            return None
        
        card = target.hand[chop]
        if not is_card_critical(game, card):
            return None
        
        # IMPORTANT: Don't save critical cards that are currently playable
        # Those should be hinted as plays (with color hints) instead
        if is_card_playable_now(game, card):
            return None
        
        knowledge = target.knowledge[chop]
        
        # Already saved with number hint (critical save already given)
        if knowledge.known_number is not None:
            return None
        
        # ALWAYS use number hint for critical saves (convention)
        return Action(
            action_type=ActionType.HINT_NUMBER,
            target_player=target_id,
            hint_number=card.number,
            primary_target_index=chop  # Mark the critical card
        )
    
    def _find_next_player_play_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Give play hints to next player only (simplified coordination).
        
        COLOR hints signal playable cards.
        
        Prioritization (simple):
        1. Completing stacks (5s) - frees up all known cards of that color
        2. Completing rows (advancing minimum stack) - frees up known numbers
        3. Any other playable card
        """
        target_id = (player_id + 1) % game.num_players
        target = game.players[target_id]
        
        # Phase 1: Look for stack completions (5s)
        for idx, card in enumerate(target.hand):
            if not is_card_playable_now(game, card):
                continue
            
            knowledge = target.knowledge[idx]
            
            # Already certain - no hint needed
            if knowledge.known_color and knowledge.known_number:
                continue
            
            # Skip cards with number hints - they're critical saves, not plays
            if knowledge.known_number is not None:
                continue
            
            # Prioritize completing stacks
            if card.number == 5:
                return Action(
                    action_type=ActionType.HINT_COLOR,
                    target_player=target_id,
                    hint_color=card.color,
                    primary_target_index=idx  # Mark THIS playable card
                )
        
        # Phase 2: Look for row completions (advancing minimum stack)
        current_min = min(game.stacks.values())
        for idx, card in enumerate(target.hand):
            if not is_card_playable_now(game, card):
                continue
            
            knowledge = target.knowledge[idx]
            
            if knowledge.known_color and knowledge.known_number:
                continue
            
            # Skip cards with number hints - they're critical saves, not plays
            if knowledge.known_number is not None:
                continue
            
            # Check if this completes a row
            stack_height = game.stacks[card.color]
            if stack_height == current_min and card.number == current_min + 1:
                # Check if all other stacks are at this height or higher
                would_complete_row = all(
                    height >= card.number if color != card.color else True
                    for color, height in game.stacks.items()
                )
                
                if would_complete_row:
                    return Action(
                        action_type=ActionType.HINT_COLOR,
                        target_player=target_id,
                        hint_color=card.color,
                        primary_target_index=idx  # Mark THIS playable card
                    )
        
        # Phase 3: Any playable card (fallback)
        for idx, card in enumerate(target.hand):
            if not is_card_playable_now(game, card):
                continue
            
            knowledge = target.knowledge[idx]
            
            if knowledge.known_color and knowledge.known_number:
                continue
            
            # Skip cards with number hints - they're critical saves, not plays
            if knowledge.known_number is not None:
                continue
            
            return Action(
                action_type=ActionType.HINT_COLOR,
                target_player=target_id,
                hint_color=card.color,
                primary_target_index=idx  # Mark THIS playable card
            )
        
        return None
    
    def _find_known_discard(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Discard cards known to be useless."""
        player = game.players[player_id]
        
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color and knowledge.known_number:
                card = player.hand[idx]
                # Double-check it's not critical and not useful
                if not is_card_useful(game, card) and not is_card_critical(game, card):
                    return idx
        
        return None
    
    def _get_first_card_of_color(self, target: Player, color) -> int:
        """Get the index of the first card of a given color in target's hand."""
        for idx, card in enumerate(target.hand):
            if card.color == color:
                return idx
        return 0  # Fallback (shouldn't happen if called correctly)
    
    def _find_any_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Give any hint to avoid critical discard."""
        # Find next player with hintable cards
        for offset in [1, 2, 3, 4]:
            target_id = (player_id + offset) % game.num_players
            target = game.players[target_id]
            
            for idx, card in enumerate(target.hand):
                knowledge = target.knowledge[idx]
                
                if knowledge.known_number is None:
                    return Action(
                        action_type=ActionType.HINT_NUMBER,
                        target_player=target_id,
                        hint_number=card.number
                    )
                elif knowledge.known_color is None:
                    return Action(
                        action_type=ActionType.HINT_COLOR,
                        target_player=target_id,
                        hint_color=card.color
                    )
        
        return None
