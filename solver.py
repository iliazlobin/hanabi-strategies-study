"""Solver interface for Hanabi game - TO BE IMPLEMENTED."""

import random
from abc import ABC, abstractmethod
from typing import List, Optional

from card import Color
from game import Action, ActionType, GameState, HanabiGame


class HanabiSolver(ABC):
    """Abstract base class for Hanabi AI solvers."""

    @abstractmethod
    def decide_action(self, game: HanabiGame, player_id: int) -> Action:
        """Decide the best action for the current player.

        Args:
            game: The current game instance
            player_id: The player making the decision

        Returns:
            The action to take
        """
        pass

    @abstractmethod
    def get_name(self) -> str:
        """Return the name of this solver strategy."""
        pass


class RandomSolver(HanabiSolver):
    """Simple random solver for testing - plays/discards randomly."""

    def get_name(self) -> str:
        return "RandomSolver"

    def decide_action(self, game: HanabiGame, player_id: int) -> Action:
        """Make a random valid action."""
        import random

        state = game.get_state(player_id)
        player = game.players[player_id]

        # Simple strategy: try to play, else discard, avoid hints
        if player.hand:
            if random.random() < 0.3:
                # Try to play
                return Action(
                    action_type=ActionType.PLAY,
                    card_index=random.randint(0, len(player.hand) - 1),
                )
            else:
                # Discard
                return Action(
                    action_type=ActionType.DISCARD,
                    card_index=random.randint(0, len(player.hand) - 1),
                )

        # Fallback: give a random hint if possible
        if state.info_tokens > 0:
            other_players = [p for p in game.players if p.id != player_id and p.hand]
            if other_players:
                target = random.choice(other_players)
                if random.random() < 0.5:
                    color = random.choice(list(Color))
                    return Action(
                        action_type=ActionType.HINT_COLOR,
                        target_player=target.id,
                        hint_color=color,
                    )
                else:
                    number = random.randint(1, 5)
                    return Action(
                        action_type=ActionType.HINT_NUMBER,
                        target_player=target.id,
                        hint_number=number,
                    )

        # Last resort: discard first card
        return Action(action_type=ActionType.DISCARD, card_index=0)


class BaseSolver(HanabiSolver):
    """Base Hanabi solver - TO BE IMPLEMENTED.

    Strategy priorities:
    1. Play safe cards (known playable)
    2. Save critical cards (5s, last copies)
    3. Enable immediate plays via hints
    4. Discard known useless cards
    5. Setup multi-play chains
    """

    def get_name(self) -> str:
        return "BaseSolver"

    def decide_action(self, game: HanabiGame, player_id: int) -> Action:
        """Decide optimal action based on game state.

        Strategy:
        1. ALWAYS play safe cards first (known playable)
        2. Save next player's critical cards (if tokens available, not final round)
        3. Discard if critically low on tokens (0-1, not in endgame)
        4. ENDGAME: Play aggressively when deck is low
        5. Give play hints
        6. Discard safe cards (not in final round)
        7. Give informative hints
        8. Save critical cards for other players
        9. Fallback discards
        """
        player = game.players[player_id]
        
        # Detect endgame conditions
        is_endgame = len(game.deck) <= 5 or game.turns_remaining is not None
        is_final_round = game.turns_remaining is not None

        # Priority 1: Play a known safe card (ALWAYS do this first!)
        safe_play_idx = self._find_safe_play(game, player_id)
        if safe_play_idx is not None:
            return Action(action_type=ActionType.PLAY, card_index=safe_play_idx)

        # Priority 2: Save next player's critical cards (if tokens available, not final round)
        if game.info_tokens > 0 and not is_final_round:
            next_player_id = (player_id + 1) % game.num_players
            next_player_save = self._check_player_for_critical(game, next_player_id)
            if next_player_save is not None:
                return next_player_save

        # Priority 3: If critically low on tokens (0-1), discard to regain tokens
        # BUT not in endgame - we need tokens for hints!
        if game.info_tokens <= 1 and not is_endgame:
            # Try to find a safe discard first
            safe_discard_idx = self._find_safe_discard(game, player_id)
            if safe_discard_idx is not None:
                return Action(
                    action_type=ActionType.DISCARD, card_index=safe_discard_idx
                )
            # If no known safe discard, try to discard non-critical cards
            fallback_discard_idx = self._find_fallback_discard(game, player_id)
            if fallback_discard_idx is not None:
                return Action(
                    action_type=ActionType.DISCARD, card_index=fallback_discard_idx
                )

        # Priority 4: ENDGAME: Try calculated risk plays
        if is_endgame:
            risky_play_idx = self._find_risky_play(game, player_id)
            if risky_play_idx is not None:
                return Action(action_type=ActionType.PLAY, card_index=risky_play_idx)

        # Priority 5: Give play hints (hints that enable immediate plays)
        if game.info_tokens > 0 and not is_final_round:
            play_hint = self._find_play_hint(game, player_id)
            if play_hint is not None:
                return play_hint

        # Priority 6: Discard safe card (known useless or already played)
        # Don't discard in final round - play instead!
        if not is_final_round:
            safe_discard_idx = self._find_safe_discard(game, player_id)
            if safe_discard_idx is not None:
                return Action(action_type=ActionType.DISCARD, card_index=safe_discard_idx)

        # Priority 7: Give informative hints to other players
        if game.info_tokens > 0 and not is_final_round:
            info_hint = self._find_informative_hint(game, player_id)
            if info_hint is not None:
                return info_hint

        # Priority 8: Save critical cards for other players
        if game.info_tokens > 0 and not is_final_round:
            for i in range(game.num_players):
                if i != player_id and i != (player_id + 1) % game.num_players:
                    action = self._check_player_for_critical(game, i)
                    if action:
                        return action

        # Fallback: Try to discard a fallback card, or random if none available
        fallback_discard_idx = self._find_fallback_discard(game, player_id)
        if fallback_discard_idx is not None:
            return Action(
                action_type=ActionType.DISCARD, card_index=fallback_discard_idx
            )

        # Final fallback: discard random card
        return Action(
            action_type=ActionType.DISCARD,
            card_index=random.randint(0, len(player.hand) - 1),
        )

    def _find_safe_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Find a card index that is safe to play.

        A card is safe to play if:
        - We know both color and number AND it's playable
        - We know number only AND all stacks need this number  
        - AGGRESSIVE: We know it's a 1/2 and at least 2 stacks need it
        """
        player = game.players[player_id]

        for idx, knowledge in enumerate(player.knowledge):
            # CRITICAL: Check if we know both color AND number first
            if knowledge.known_color is not None and knowledge.known_number is not None:
                next_needed = game.stacks[knowledge.known_color] + 1
                if knowledge.known_number == next_needed:
                    return idx
            
            # Check if we have known number only
            if knowledge.known_number is not None and knowledge.known_color is None:
                stack_heights = list(game.stacks.values())
                
                # Safe if ALL stacks need this number
                if all(h + 1 == knowledge.known_number for h in stack_heights):
                    return idx
                
                # AGGRESSIVE PLAYS for early game progression:
                # For 1s: play if at least 2 stacks are at 0 (40%+ chance)
                if knowledge.known_number == 1:
                    stacks_at_zero = sum(1 for h in stack_heights if h == 0)
                    if stacks_at_zero >= 2:
                        return idx
                
                # For 2s: play if at least 2 stacks are at 1 (40%+ chance)
                if knowledge.known_number == 2:
                    stacks_at_one = sum(1 for h in stack_heights if h == 1)
                    if stacks_at_one >= 2:
                        return idx

        return None
    
    def _find_risky_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Find a card to play with calculated risk during endgame.
        
        In endgame we can take more risks:
        - Play cards where we know color and it is the next needed for that color
        - Play cards where we know number and multiple stacks need it
        - Use information from discard pile to infer what cards we likely have
        - IMPORTANT: Don't play if we can see the needed card in another player's hand
        """
        player = game.players[player_id]
        from card import CARD_COUNTS
        
        for idx, knowledge in enumerate(player.knowledge):
            card = player.hand[idx]
            
            # If we know the color, check if our number matches what is needed
            if knowledge.known_color is not None and knowledge.known_number is None:
                next_needed = game.stacks[knowledge.known_color] + 1
                
                # CRITICAL: Check if we can see the needed card in another player's hand
                # If so, it can't be our card!
                seen_needed_card = False
                for other_player in game.players:
                    if other_player.id == player_id:
                        continue
                    for other_card in other_player.hand:
                        if other_card.color == knowledge.known_color and other_card.number == next_needed:
                            seen_needed_card = True
                            break
                    if seen_needed_card:
                        break
                
                if seen_needed_card:
                    continue  # Skip this card, it's not the one we need
                
                # Count how many of this color+number are in discard pile
                discarded = sum(
                    1 for c in game.discard_pile
                    if c.color == knowledge.known_color and c.number == next_needed
                )
                total = CARD_COUNTS[next_needed]
                remaining = total - discarded
                
                # If it is likely this card (>50% chance), play it
                if remaining >= 1 and next_needed <= 3:  # Only take risks on 1-3
                    # We know color, need this number for this color
                    # In endgame, take the risk
                    return idx
            
            # If we know the number and multiple stacks need it, play it
            if knowledge.known_number is not None and knowledge.known_color is None:
                stacks_needing = sum(
                    1 for color, height in game.stacks.items()
                    if height + 1 == knowledge.known_number
                )
                # If 2+ stacks need this number and it is 1-3, take the risk
                if stacks_needing >= 2 and knowledge.known_number <= 3:
                    return idx
        
        return None

    def _find_critical_save(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Find if any player needs a save hint for critical card.
        
        return None

        Critical cards are:
        - All 5s (only one copy of each)
        - Last copies of any card (if others are discarded)

        Note: This is now mostly handled in decide_action with explicit priorities.
        """
        # Check all players for critical cards
        for i in range(game.num_players):
            if i != player_id:
                action = self._check_player_for_critical(game, i)
                if action:
                    return action

        return None

    def _check_player_for_critical(
        self, game: HanabiGame, target_player_id: int
    ) -> Optional[Action]:
        """Check if a specific player has critical cards that need URGENT saving.

        Critical cards that need saving RIGHT NOW:
        - 5s that are in danger (player has no hints about them)
        - Last copies of cards that are currently playable or will be soon

        Don't spam hints about 5s when stacks are empty - those won't be useful for a long time!
        """
        from card import CARD_COUNTS

        target_player = game.players[target_player_id]

        for idx, card in enumerate(target_player.hand):
            knowledge = target_player.knowledge[idx]

            # Count how many of this specific card are in the discard pile
            discarded_count = sum(
                1
                for c in game.discard_pile
                if c.color == card.color and c.number == card.number
            )

            # Get total copies of this card number
            total_copies = CARD_COUNTS[card.number]

            # If only 1 copy remains (total - discarded = 1), it's critical
            is_critical = total_copies - discarded_count == 1

            if is_critical:
                # Check if they already know it's critical
                # If they know both color and number, they know it's this specific card
                already_saved = (
                    knowledge.known_number == card.number
                    and knowledge.known_color == card.color
                )

                if not already_saved:
                    # For 5s: only save if we're actually making progress (at least one stack at 3+)
                    # OR if the player has ZERO knowledge about it
                    if card.number == 5:
                        has_some_knowledge = (
                            knowledge.known_number == 5
                            or knowledge.known_color == card.color
                        )
                        max_stack = max(game.stacks.values())

                        # Only urgent if: no knowledge at all, OR we're close to needing it
                        if not has_some_knowledge or max_stack >= 3:
                            return Action(
                                action_type=ActionType.HINT_NUMBER,
                                target_player=target_player_id,
                                hint_number=5,
                            )
                    else:
                        # For other critical cards: check if it's needed soon
                        stack_height = game.stacks[card.color]
                        # Only save if it's playable within 2 turns
                        if card.number <= stack_height + 3:
                            return Action(
                                action_type=ActionType.HINT_COLOR,
                                target_player=target_player_id,
                                hint_color=card.color,
                            )

    def _find_informative_hint(
        self, game: HanabiGame, player_id: int
    ) -> Optional[Action]:
        """Find a hint that gives maximum useful information to other players.

        NEW PRIORITY STRATEGY:
        1. Complete knowledge for playable cards (they know number, give color or vice versa)
        2. Number hints for 1s (most likely to be playable)
        3. Number hints over color hints (more general utility)
        4. Lower numbers over higher numbers
        5. Hints that match more cards
        """
        best_hint = None
        best_score = 0

        # Check all other players
        for target_id in range(game.num_players):
            if target_id == player_id:
                continue

            target_player = game.players[target_id]
            if not target_player.hand:
                continue

            # Priority: Complete knowledge for playable cards
            for idx, card in enumerate(target_player.hand):
                knowledge = target_player.knowledge[idx]
                next_needed = game.stacks[card.color] + 1

                # Is this card playable?
                if card.number == next_needed:
                    # Does player know the number but not the color?
                    if (
                        knowledge.known_number == card.number
                        and knowledge.known_color != card.color
                    ):
                        # Give color hint to complete knowledge
                        return Action(
                            action_type=ActionType.HINT_COLOR,
                            target_player=target_id,
                            hint_color=card.color,
                        )
                    # Does player know the color but not the number?
                    if (
                        knowledge.known_color == card.color
                        and knowledge.known_number != card.number
                    ):
                        # Give number hint to complete knowledge
                        return Action(
                            action_type=ActionType.HINT_NUMBER,
                            target_player=target_id,
                            hint_number=card.number,
                        )

            # Try number hints (prioritized), especially 1s and 2s
            for number in range(1, 6):  # 1 to 5
                matching_indices = []
                for idx, card in enumerate(target_player.hand):
                    if card.number == number:
                        knowledge = target_player.knowledge[idx]
                        # Only hint if they don't already know this number
                        if knowledge.known_number != number:
                            matching_indices.append(idx)

                if matching_indices:
                    # Score: lower numbers are MUCH better (1s and 2s are critical)
                    # Number hints get bonus of +20
                    # Extra bonus for 1s (+10) and 2s (+5)
                    score = 20 + len(matching_indices) * 2
                    if number == 1:
                        score += 15  # 1s are most important
                    elif number == 2:
                        score += 10  # 2s are next
                    elif number == 3:
                        score += 5
                    score += 6 - number  # Still prefer lower numbers

                    if score > best_score:
                        best_score = score
                        best_hint = Action(
                            action_type=ActionType.HINT_NUMBER,
                            target_player=target_id,
                            hint_number=number,
                        )

            # Try color hints (lower priority)
            for color in Color:
                matching_indices = []
                for idx, card in enumerate(target_player.hand):
                    if card.color == color:
                        knowledge = target_player.knowledge[idx]
                        # Only hint if they don't already know this color
                        if knowledge.known_color != color:
                            matching_indices.append(idx)

                if matching_indices:
                    # Score: more matches are better, but no number bonus
                    score = len(matching_indices) * 2
                    if score > best_score:
                        best_score = score
                        best_hint = Action(
                            action_type=ActionType.HINT_COLOR,
                            target_player=target_id,
                            hint_color=color,
                        )

        return best_hint

    def _find_play_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Find a hint that enables an immediate safe play.

        Look for players who have playable cards and give them hints to complete their knowledge.
        """
        # Check all other players
        for target_id in range(game.num_players):
            if target_id == player_id:
                continue
            
            target_player = game.players[target_id]
            if not target_player.hand:
                continue
            
            # Look for playable cards in their hand
            for idx, card in enumerate(target_player.hand):
                knowledge = target_player.knowledge[idx]
                next_needed = game.stacks[card.color] + 1
                
                # Is this card playable?
                if card.number == next_needed:
                    # Can we give a hint to make it playable?
                    # If they know number but not color, give color
                    if knowledge.known_number == card.number and knowledge.known_color != card.color:
                        return Action(
                            action_type=ActionType.HINT_COLOR,
                            target_player=target_id,
                            hint_color=card.color
                        )
                    # If they know color but not number, give number
                    if knowledge.known_color == card.color and knowledge.known_number != card.number:
                        return Action(
                            action_type=ActionType.HINT_NUMBER,
                            target_player=target_id,
                            hint_number=card.number
                        )
                    # If they know neither, prioritize giving them the number (for 1s especially)
                    if knowledge.known_number != card.number and knowledge.known_color != card.color:
                        if card.number == 1:
                            return Action(
                                action_type=ActionType.HINT_NUMBER,
                                target_player=target_id,
                                hint_number=1
                            )
        
        return None

    def _find_safe_discard(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Find a card that is safe to discard.

        Safe to discard means:
        - Known color and number, and already played (number <= stack height)
        - Known number only, and ALL stacks have played past this number
        - Otherwise return None (not safe)
        """
        player = game.players[player_id]

        # First pass: find cards with known color and number that are already played
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color is not None and knowledge.known_number is not None:
                # We know exactly what this card is
                stack_height = game.stacks[knowledge.known_color]
                if knowledge.known_number <= stack_height:
                    # This card is already played on its stack, safe to discard
                    return idx

        # Second pass: find cards with known number only, where ALL stacks passed that number
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_number is not None and knowledge.known_color is None:
                # We only know the number - check if ALL stacks have played past it
                if all(
                    stack_height >= knowledge.known_number
                    for stack_height in game.stacks.values()
                ):
                    # All stacks are at or past this number, safe to discard
                    return idx

        return None

    def _find_fallback_discard(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Find a fallback card to discard when we need tokens but don't know cards are safe.

        Strategy:
        - Prefer non-critical unknown cards (oldest first)
        - Last resort: discard oldest card
        """
        player = game.players[player_id]
        from card import CARD_COUNTS

        # Find non-critical unknown cards (oldest first)
        for idx in range(len(player.hand)):
            card = player.hand[idx]

            # Check if it's critical
            discarded_count = sum(
                1
                for c in game.discard_pile
                if c.color == card.color and c.number == card.number
            )
            total_copies = CARD_COUNTS[card.number]
            is_critical = total_copies - discarded_count == 1

            # If not critical, it's safer to discard
            if not is_critical:
                return idx

        # Last resort: discard oldest card even if critical
        if player.hand:
            return 0

        return None
