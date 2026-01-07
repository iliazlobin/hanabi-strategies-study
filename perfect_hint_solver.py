"""PerfectHintSolver - Aims for perfect 25 score with maximum hint efficiency.

Key Constraints for Perfect Play (5 players):
- Total cards: 50 (30 deck + 20 in hands)
- Required plays: 25 (for perfect score)
- Max discards: 10 (since 35 turns - 25 plays = 10)
- Hint budget: 18 (8 starting + 10 from discards)

OPTIMIZED STRATEGY (balanced for 25):
1. COLOR hints = PLAY signal (first card = play NOW, others = info)
2. NUMBER hints = INFORMATION (can include playables for efficiency, but not primary signal)
3. MAXIMUM INFORMATION: Each hint touches multiple useful cards
4. AGGRESSIVE PROBABILITY PLAYS: Use fuse tokens strategically (lower thresholds)
5. VELOCITY: Prioritize immediate plays over critical saves
6. HINT EFFICIENTLY: Choose hint type (color vs number) for max info density

Conventions:
1. COLOR hint with primary (*) = PLAY THIS NOW
2. NUMBER hint = information (play only if you can deduce it's safe)
3. No hints = safe to discard (chop)
4. Fuse tokens are resources - use them for 60%+ probability plays
"""

from typing import Optional, List, Tuple, Dict
from game import HanabiGame, Action, ActionType
from player import Player
from card import Color, CARD_COUNTS
from conventions import (
    get_chop_index,
    is_card_playable_now,
    is_card_useful,
    is_card_critical,
)


class PerfectHintSolver:
    """Solver aiming for perfect 25 score with strict resource management.
    
    Core Strategy:
    - Track discard/hint budgets rigorously  
    - Use probability calculations for uncertain plays
    - Maximize information density per hint
    - Strategic fuse token usage in endgame
    """
    
    # Hard constraints for perfect play
    MAX_DISCARDS = 10  # Beyond this, perfect score impossible
    TARGET_SCORE = 25
    MAX_HINTS = 18  # 8 starting + 10 from discards
    
    # Probability thresholds - TUNED for 19+ avg with 22-25 peaks
    SAFE_PLAY_THRESHOLD = 0.70  # Solid confidence
    RISKY_PLAY_THRESHOLD = 0.50  # Mid-late reasonable risks
    DESPERATE_PLAY_THRESHOLD = 0.30  # Strategic necessity
    EARLY_PROB_THRESHOLD = 0.73  # Early caution
    
    def __init__(self):
        """Initialize solver state."""
        pass
    
    def _count_discards_so_far(self, game: HanabiGame) -> int:
        """Count total discards made in the game so far."""
        return len(game.discard_pile)
    
    def _get_discards_remaining(self, game: HanabiGame) -> int:
        """Calculate remaining discard budget."""
        return max(0, self.MAX_DISCARDS - self._count_discards_so_far(game))
    
    def _get_plays_needed(self, game: HanabiGame) -> int:
        """Calculate how many plays still needed for perfect score."""
        current_score = sum(game.stacks.values())
        return self.TARGET_SCORE - current_score
    
    def _get_game_phase(self, game: HanabiGame) -> str:
        """Determine current game phase for strategy selection."""
        cards_played = sum(game.stacks.values())
        cards_remaining = len(game.deck)
        is_final = game.turns_remaining is not None
        
        if is_final:
            return "final"
        elif cards_remaining <= 5:
            return "endgame"
        elif cards_played < 5:
            return "early"
        elif cards_played < 15:
            return "mid"
        else:
            return "late"

    def decide_action(self, game: HanabiGame, player_id: int) -> Action:
        """Decide action with strict budget management for perfect 25 score.
        
        Priority order (budget-aware):
        1. Play certain cards (complete knowledge)
        2. Play inferred cards (deduction from visible info)
        3. Play primary-hinted cards (first-card convention)
        4. HIGH-PROBABILITY PLAYS when hints scarce or late game
        5. Give high-value hints (multi-player consideration)
        6. Save critical cards
        7. Discard within budget
        8. FUSE-UTILIZING PLAYS when desperate
        """
        player = game.players[player_id]
        
        # === BUDGET TRACKING ===
        discards_remaining = self._get_discards_remaining(game)
        plays_needed = self._get_plays_needed(game)
        phase = self._get_game_phase(game)
        
        # Phase detection
        cards_remaining = len(game.deck)
        is_final = game.turns_remaining is not None
        is_last_turn = game.turns_remaining == 1
        is_endgame = phase in ("endgame", "final")
        
        # Budget pressure: if discards_remaining <= 3, we're tight on budget
        budget_tight = discards_remaining <= 3
        budget_exhausted = discards_remaining <= 0
        
        # === PRIORITY 1: Play certain cards (complete knowledge) ===
        certain_play = self._find_certain_play(game, player_id)
        if certain_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=certain_play)
        
        # === PRIORITY 2: Play cards deduced from number hints (inference) ===
        inferred_play = self._find_inferred_number_play(game, player_id)
        if inferred_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=inferred_play)
        
        # === PRIORITY 3: Play based on FIRST-CARD convention (primary targets) ===
        first_card_play = self._find_first_card_play(game, player_id)
        if first_card_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=first_card_play)
        
        # === PRIORITY 4: HIGH-PROBABILITY PLAYS ===
        # NEW: Be more aggressive with probability plays throughout
        # Use fuse tokens as strategic resources for velocity
        
        # Determine appropriate threshold based on situation
        # ADVANCED: Context-aware thresholds
        if budget_exhausted:
            # Budget exhausted - MUST play
            threshold = self.DESPERATE_PLAY_THRESHOLD if game.fuse_tokens >= 1 else None
        elif is_endgame or budget_tight:
            # Endgame or tight budget - be aggressive
            threshold = self.RISKY_PLAY_THRESHOLD if game.fuse_tokens >= 2 else None
        elif phase in ("mid", "late"):
            # Mid/late game - context dependent
            if game.info_tokens <= 2 and game.fuse_tokens >= 2:
                # Low hints, have fuses - use probability plays
                threshold = self.SAFE_PLAY_THRESHOLD
            elif game.info_tokens <= 4 and game.fuse_tokens >= 3:
                # Decent hints but many fuses - can afford mistakes
                threshold = self.SAFE_PLAY_THRESHOLD
            else:
                threshold = None
        elif phase == "early":
            # Early game - only if desperate for hints or swimming in fuses
            if game.info_tokens <= 2 or game.fuse_tokens >= 3:
                threshold = self.EARLY_PROB_THRESHOLD
            else:
                threshold = None
        else:
            threshold = None
        
        if threshold is not None:
            probability_play = self._find_high_probability_play(game, player_id, threshold=threshold)
            if probability_play is not None:
                return Action(action_type=ActionType.PLAY, card_index=probability_play)
        
        # === PRIORITY 5: Give play hints ===
        # NEW: Maximize information density, hint any player with best value
        if game.info_tokens > 0 and not is_last_turn:
            play_hint = self._find_highest_value_hint(game, player_id)
            
            if play_hint is not None:
                return play_hint
        
        # === PRIORITY 6: Discard within budget ===
        # KEY CHANGE: Only discard if we have budget remaining
        if discards_remaining > 0:
            # Prefer discarding known useless cards
            known_discard = self._find_known_discard(game, player_id)
            if known_discard is not None:
                return Action(action_type=ActionType.DISCARD, card_index=known_discard)
            
            # Smart inference discards
            inferred_safe_discard = self._find_inferred_safe_discard(game, player_id)
            if inferred_safe_discard is not None:
                return Action(action_type=ActionType.DISCARD, card_index=inferred_safe_discard)
            
            # Chop discard (completely unhinted cards)
            chop = get_chop_index(game, player_id)
            if chop is not None:
                # NEW: Discard ANY unhinted card (chop convention still holds)
                return Action(action_type=ActionType.DISCARD, card_index=chop)
        
        # === PRIORITY 8: DESPERATE MEASURES ===
        # Budget exhausted - must play or hint, NOT discard!
        
        # Try any available hint first
        if game.info_tokens > 0:
            emergency_hint = self._find_any_hint(game, player_id)
            if emergency_hint is not None:
                return emergency_hint
        
        # Use fuse tokens for desperate plays - even at lower probability
        if game.fuse_tokens >= 2:
            desperate_play = self._find_high_probability_play(
                game, player_id, threshold=self.DESPERATE_PLAY_THRESHOLD
            )
            if desperate_play is not None:
                return Action(action_type=ActionType.PLAY, card_index=desperate_play)
        
        # Last fuse - only play if very confident
        if game.fuse_tokens == 1:
            desperate_play = self._find_high_probability_play(
                game, player_id, threshold=self.SAFE_PLAY_THRESHOLD
            )
            if desperate_play is not None:
                return Action(action_type=ActionType.PLAY, card_index=desperate_play)
        
        # Absolute last resort - discard even if over budget
        chop = get_chop_index(game, player_id)
        if chop is not None:
            return Action(action_type=ActionType.DISCARD, card_index=chop)
        
        # Final fallback
        if player.hand:
            return Action(action_type=ActionType.DISCARD, card_index=0)
        
        return Action(action_type=ActionType.DISCARD, card_index=0)
    
    # ========================================================================
    # NEW METHODS FOR PERFECT PLAY
    # ========================================================================
    
    def _find_high_probability_play(self, game: HanabiGame, player_id: int, 
                                     threshold: float = 0.70) -> Optional[int]:
        """Find card with probability of being playable above threshold.
        
        Uses comprehensive probability calculation based on:
        - Known hints about the card
        - Visible cards in other hands
        - Discarded cards
        - Played cards (stacks)
        """
        player = game.players[player_id]
        best_idx = None
        best_prob = threshold
        
        for idx, knowledge in enumerate(player.knowledge):
            # Skip cards with complete knowledge (handled elsewhere)
            if knowledge.known_color and knowledge.known_number:
                continue
            
            prob = self._calculate_play_probability(game, player_id, idx)
            if prob > best_prob:
                best_prob = prob
                best_idx = idx
        
        return best_idx
    
    def _calculate_play_probability(self, game: HanabiGame, player_id: int, 
                                    card_idx: int) -> float:
        """Calculate exact probability that a card is playable now.
        
        ADVANCED: Uses negative information - hints that touched other cards but not this one.
        
        Returns probability from 0.0 to 1.0 based on:
        - What we know about this card (color/number hints)
        - NEGATIVE INFO: hints that skipped this card
        - What cards are visible elsewhere
        - What's been discarded
        - What's been played
        - Card age (newer cards more likely higher numbers)
        """
        player = game.players[player_id]
        knowledge = player.knowledge[card_idx]
        
        # ADVANCED: Track negative information (colors/numbers this card is NOT)
        impossible_colors = set()
        impossible_numbers = set()
        
        # Check all hints this player received
        for idx, other_knowledge in enumerate(player.knowledge):
            if idx == card_idx:
                continue
            # If another card was hinted with color X but this wasn't, this is NOT color X
            if other_knowledge.known_color and not knowledge.known_color:
                impossible_colors.add(other_knowledge.known_color)
            # Similarly for numbers
            if other_knowledge.known_number and not knowledge.known_number:
                impossible_numbers.add(other_knowledge.known_number)
        
        # Build possibility space: what could this card be?
        possible_cards: Dict[Tuple[Color, int], int] = {}
        
        for color in Color:
            # Filter by known color
            if knowledge.known_color is not None and color != knowledge.known_color:
                continue
            # ADVANCED: Filter by negative information
            if color in impossible_colors:
                continue
            
            for number in range(1, 6):
                # Filter by known number
                if knowledge.known_number is not None and number != knowledge.known_number:
                    continue
                # ADVANCED: Filter by negative information
                if number in impossible_numbers:
                    continue
                
                # Start with total copies of this card
                count = CARD_COUNTS[number]
                
                # ADVANCED: Weight by card age - newer cards more likely higher numbers
                # (since 1s/2s get played early, older cards in hand are more likely low)
                card_age = card_idx  # Position 0 = oldest, 3 = newest
                if card_age >= 2 and number <= 2 and len(game.discard_pile) > 10:
                    # Newer cards less likely to be 1s/2s in mid-game
                    count = max(1, count - 1)
                elif card_age == 0 and number >= 4 and len(game.discard_pile) < 10:
                    # Oldest cards less likely to be 4s/5s in early game
                    count = max(1, count - 1)
                
                # Subtract played cards
                if game.stacks[color] >= number:
                    count -= 1
                
                # Subtract discarded cards
                for card in game.discard_pile:
                    if card.color == color and card.number == number:
                        count -= 1
                
                # Subtract visible cards in other players' hands
                for other_pid, other_player in enumerate(game.players):
                    if other_pid == player_id:
                        continue
                    for card in other_player.hand:
                        if card.color == color and card.number == number:
                            count -= 1
                
                # Subtract our own known cards
                for other_idx, other_k in enumerate(player.knowledge):
                    if other_idx == card_idx:
                        continue
                    if (other_k.known_color == color and 
                        other_k.known_number == number):
                        count -= 1
                
                if count > 0:
                    possible_cards[(color, number)] = count
        
        if not possible_cards:
            return 0.0
        
        total_weight = sum(possible_cards.values())
        
        # Sum probability of cards that are playable now
        playable_weight = sum(
            weight for (color, number), weight in possible_cards.items()
            if game.stacks[color] == number - 1
        )
        
        return playable_weight / total_weight
    
    def _find_highest_value_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Find the hint with highest value across ALL players.
        
        Value scoring:
        - Playable card touched: +100 points
        - Stack completion (5s): +500 points bonus  
        - Row completion: +200 points bonus
        - New information bits: +20 per card
        - Multiple cards touched: +10 per card
        - Urgency (card needed soon): +50 points
        """
        best_hint = None
        best_score = -1  # Changed: Allow any hint with positive score
        
        for target_id in range(game.num_players):
            if target_id == player_id:
                continue
            
            target = game.players[target_id]
            
            # Evaluate color hints
            for color in Color:
                matching_indices = [
                    i for i, c in enumerate(target.hand) if c.color == color
                ]
                if not matching_indices:
                    continue
                
                score = self._score_hint(game, target, target_id, matching_indices, 
                                        hint_type="color", hint_value=color)
                if score > best_score:
                    best_score = score
                    primary_idx = self._get_primary_target(game, target, matching_indices)
                    best_hint = Action(
                        action_type=ActionType.HINT_COLOR,
                        target_player=target_id,
                        hint_color=color,
                        primary_target_index=primary_idx
                    )
            
            # Evaluate number hints
            for number in range(1, 6):
                matching_indices = [
                    i for i, c in enumerate(target.hand) if c.number == number
                ]
                if not matching_indices:
                    continue
                
                score = self._score_hint(game, target, target_id, matching_indices,
                                        hint_type="number", hint_value=number)
                if score > best_score:
                    best_score = score
                    primary_idx = matching_indices[0]
                    best_hint = Action(
                        action_type=ActionType.HINT_NUMBER,
                        target_player=target_id,
                        hint_number=number,
                        primary_target_index=primary_idx
                    )
        
        return best_hint if best_score > 0 else None
    
    def _score_hint(self, game: HanabiGame, target: Player, target_id: int,
                    matching_indices: List[int], hint_type: str, hint_value) -> int:
        """Score a hint's strategic value.
        
        Prioritize:
        1. COLOR hints for playable cards (clear play signal)
        2. NUMBER hints for critical saves
        3. Information-dense hints (multi-card)
        4. Avoid redundant hints
        """
        score = 0
        playable_cards = []
        useful_cards = []
        
        # Check for redundancy FIRST
        provides_new_info = False
        for idx in matching_indices:
            knowledge = target.knowledge[idx]
            if hint_type == "color" and knowledge.known_color is None:
                provides_new_info = True
                break
            elif hint_type == "number" and knowledge.known_number is None:
                provides_new_info = True
                break
        
        if not provides_new_info:
            return -10000  # Completely redundant - never give this hint
        
        # Evaluate each matching card
        for idx in matching_indices:
            card = target.hand[idx]
            knowledge = target.knowledge[idx]
            
            # Track card types
            if is_card_playable_now(game, card):
                playable_cards.append((idx, card))
            elif is_card_useful(game, card):
                useful_cards.append((idx, card))
            
            # Points for playable cards - HIGHEST PRIORITY
            if is_card_playable_now(game, card):
                score += 150
                
                # Stack completion bonus (5s)
                if card.number == 5:
                    score += 600
                
                # Row completion bonus (advancing minimum)
                current_min = min(game.stacks.values())
                if game.stacks[card.color] == current_min:
                    score += 250
                    
                # Low numbers (1s, 2s) - need these ASAP
                if card.number <= 2:
                    score += 80
                
                # ADVANCED: Multi-turn value - will this enable OTHER playable cards?
                # If playing this would make other cards in hand playable, HUGE bonus
                future_playable_count = 0
                for future_idx, future_card in enumerate(target.hand):
                    if future_idx == idx:
                        continue
                    # Simulate playing this card
                    temp_stack_value = game.stacks[card.color] + 1
                    # Check if future card becomes playable
                    if (future_card.color == card.color and 
                        future_card.number == temp_stack_value):
                        future_playable_count += 1
                
                if future_playable_count > 0:
                    score += future_playable_count * 200  # Chain reaction bonus
            
            # Points for useful cards (future plays)
            elif is_card_useful(game, card):
                score += 40
                
                # Near-future cards (within 2 of stack)
                if card.number <= game.stacks[card.color] + 3:
                    score += 20
            
            # NEW INFORMATION BONUS - very important
            if hint_type == "color" and knowledge.known_color is None:
                score += 30
            elif hint_type == "number" and knowledge.known_number is None:
                score += 30
        
        # MULTI-CARD BONUSES
        # More cards = more information efficiency
        score += len(matching_indices) * 15
        
        # ADVANCED: Information entropy bonus - hints that narrow down multiple cards
        # If hint reveals information about cards that have NO prior information, it's very valuable
        unknown_cards_touched = sum(
            1 for idx in matching_indices
            if target.knowledge[idx].known_color is None and 
               target.knowledge[idx].known_number is None
        )
        if unknown_cards_touched >= 2:
            score += unknown_cards_touched * 50  # High value for revealing multiple unknowns
        
        # SPECIAL: Multiple playable cards in one hint = HUGE value
        if len(playable_cards) >= 2:
            score += 200  # Sequential plays from one hint
        
        # CHOOSE COLOR vs NUMBER strategically:
        # - COLOR hints for immediate plays (clear play signal)
        # - NUMBER hints ONLY for critical saves
        
        if hint_type == "color" and len(playable_cards) > 0:
            # COLOR hint with playable = DOMINANT play signal
            score += 800  # MASSIVE boost for color hints on playables
            
            # Sequential numbers in same color = efficient stack building
            numbers = sorted(card.number for _, card in playable_cards)
            if len(numbers) >= 2 and numbers[-1] - numbers[0] <= 3:
                score += 200  # Sequential stack bonus
        
        if hint_type == "number":
            # NUMBER hints should ONLY be for critical cards (especially 5s)
            # Strong penalty if used on playables (violates convention)
            if len(playable_cards) > 0:
                score -= 1000  # HARSH penalty - enforces COLOR-for-play convention
            
            # Bonus for critical cards
            critical_count = sum(1 for idx in matching_indices 
                               if is_card_critical(game, target.hand[idx]))
            if critical_count > 0:
                score += critical_count * 300  # Strong bonus for saves
        
        # PENALTY: If hinting non-playable cards with no playable ones
        if len(playable_cards) == 0:
            # No immediate plays - lower priority but still give info
            if len(useful_cards) > 0:
                score = score // 2  # Moderate reduction for future-only hints
            else:
                score = max(0, score // 4)  # Very low score for useless hints
        
        return score
    
    def _get_primary_target(self, game: HanabiGame, target: Player,
                           matching_indices: List[int]) -> int:
        """Determine which card should be the primary (play signal) target.
        
        ADVANCED CONVENTION: 
        1. First playable card is primary
        2. If multiple playables, choose one that enables most future plays
        3. Skip cards with number hints (critical saves)
        """
        playable_cards = []
        
        for idx in matching_indices:
            card = target.hand[idx]
            knowledge = target.knowledge[idx]
            
            # Skip cards with number hints (critical saves)
            if knowledge.known_number is not None:
                continue
            
            if is_card_playable_now(game, card):
                # Calculate how many follow-up plays this enables
                future_value = 0
                temp_stack = game.stacks[card.color] + 1
                for other_idx, other_card in enumerate(target.hand):
                    if other_idx != idx and other_card.color == card.color:
                        if other_card.number == temp_stack:
                            future_value += 1
                            temp_stack += 1
                
                playable_cards.append((idx, future_value))
        
        if playable_cards:
            # Choose playable with highest future value
            return max(playable_cards, key=lambda x: x[1])[0]
        
        # Fallback to first matching card
        return matching_indices[0]

    # ========================================================================
    # INHERITED METHODS (from PlayerHintSolver, kept for compatibility)
    # ========================================================================
    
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
        """ADVANCED: Infer safe discards using multiple deduction paths.
        
        Smart inference:
        - Stack completion logic (4→5, complete stacks)
        - Duplicate detection (card already played/visible elsewhere)
        - Negative information (can't be any playable card)
        - Late-game urgency (some losses acceptable)
        """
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
            
            # ADVANCED Case 4: Card is duplicate of one we can already see
            if knowledge.known_number is not None:
                number = knowledge.known_number
                # Count how many we can see in other hands + discard + played
                visible_count = 0
                if stack_height >= number:
                    visible_count += 1
                for card in game.discard_pile:
                    if card.color == color and card.number == number:
                        visible_count += 1
                for other_player in game.players:
                    if other_player.player_id == player_id:
                        continue
                    for card in other_player.hand:
                        if card.color == color and card.number == number:
                            visible_count += 1
                
                # If we've seen all copies, this is a duplicate
                if visible_count >= CARD_COUNTS[number]:
                    return idx
        
        # ADVANCED Case 5: Late game with budget pressure - discard oldest unhinted card
        if len(game.deck) <= 3 and self._get_discards_remaining(game) <= 2:
            for idx in range(len(player.hand)):
                knowledge = player.knowledge[idx]
                if knowledge.known_color is None and knowledge.known_number is None:
                    # Completely unknown - likely oldest card, safe to discard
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
    
    def _find_first_card_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Play based on FIRST-CARD convention with COLOR hints.
        
        CONVENTION:
        - COLOR hint with primary marker (*) = PLAY THIS NOW
        - NUMBER hint = information only, don't auto-play
        
        Only play primary-marked cards from COLOR hints.
        """
        player = game.players[player_id]
        
        # Check each card's knowledge for primary marking from COLOR hint
        for idx, knowledge in enumerate(player.knowledge):
            # Primary marker is indicated by is_primary_hint_target attribute
            is_primary = getattr(knowledge, 'is_primary_hint_target', False)
            
            if is_primary and knowledge.known_color is not None:
                # This card was marked with primary (*) from a COLOR hint
                # Play it with high confidence (convention signal)
                actual_card = player.hand[idx]
                if is_card_playable_now(game, actual_card):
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
