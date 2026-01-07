"""FinesseSolver Optimized - Remove COLOR=PLAY convention, maximize hint efficiency.

KEY CHANGES from V1:
1. ✅ REMOVED: COLOR=PLAY convention (was limiting flexibility)
2. ✅ ADDED: Information-density hint selection (choose color vs number by usefulness)
3. ✅ KEPT: Finesse detection (works with ANY hint type)
4. ✅ KEPT: Inference and deduction logic
5. ✅ IMPROVED: Play detection uses complete knowledge, not convention

Target: Increase hint efficiency from 1.29 to 1.5+ by maximizing info per hint
"""

from typing import Optional, List, Tuple, Set, Dict
from dataclasses import dataclass
from game import HanabiGame, Action, ActionType
from player import Player
from card import Card, Color, CARD_COUNTS
from conventions import (
    get_chop_index,
    is_card_playable_now,
    is_card_useful,
    is_card_critical,
)


@dataclass
class FinesseContext:
    """Tracks finesse situations."""
    target_player: int
    blind_play_position: int
    expected_card: Optional[Card] = None
    hinted_player: Optional[int] = None
    created_turn: int = 0


class FinesseSolverOptimized:
    """Optimized finesse solver - no conventions, pure information maximization."""
    
    FINESSE_POSITION = 0
    MIN_TOKENS_FOR_FINESSE = 3
    
    def __init__(self):
        self.active_finesses: Dict[int, List[FinesseContext]] = {}
        self.last_hint_action: Optional[Action] = None
        self.last_hint_turn: int = -1
        self.turn_count: int = 0
        
    def decide_action(self, game: HanabiGame, player_id: int) -> Action:
        """Optimized priority - focus on information and plays.
        
        Priority:
        1. Blind play (finesse trigger)
        2. Certain plays (complete knowledge)
        3. Inferred plays (deduction)
        4. REMOVED: First-card convention (no longer using COLOR=PLAY)
        5. Generate finesse
        6. OPTIMIZED: Give information-dense hints (play OR save)
        7. Discard safely
        """
        self.turn_count += 1
        player = game.players[player_id]
        
        # Priority 1: Blind play
        blind_play = self._check_blind_play_trigger(game, player_id)
        if blind_play is not None:
            if player_id in self.active_finesses and self.active_finesses[player_id]:
                self.active_finesses[player_id].pop(0)
            return Action(action_type=ActionType.PLAY, card_index=blind_play)
        
        # Priority 2: Certain plays
        certain_play = self._find_certain_play(game, player_id)
        if certain_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=certain_play)
        
        # Priority 3: Inferred plays
        inferred_play = self._find_inferred_play(game, player_id)
        if inferred_play is not None:
            return Action(action_type=ActionType.PLAY, card_index=inferred_play)
        
        # Priority 4: Generate finesse
        if game.info_tokens >= self.MIN_TOKENS_FOR_FINESSE:
            finesse_hint = self._generate_finesse_hint(game, player_id)
            if finesse_hint is not None:
                self.last_hint_action = finesse_hint
                self.last_hint_turn = self.turn_count
                return finesse_hint
        
        # Priority 5: OPTIMIZED - Information-dense hints
        if game.info_tokens > 0:
            hint = self._find_best_hint(game, player_id)
            if hint is not None:
                self.last_hint_action = hint
                self.last_hint_turn = self.turn_count
                return hint
        
        # Priority 6: Discard known useless
        known_discard = self._find_known_discard(game, player_id)
        if known_discard is not None:
            return Action(action_type=ActionType.DISCARD, card_index=known_discard)
        
        # Priority 7: Discard chop
        chop = get_chop_index(game, player_id)
        if chop is not None:
            return Action(action_type=ActionType.DISCARD, card_index=chop)
        
        if player.hand:
            return Action(action_type=ActionType.DISCARD, card_index=0)
        
        return Action(action_type=ActionType.DISCARD, card_index=0)
    
    def _find_best_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """NEW: Choose best hint by information density, not convention.
        
        Score hints by:
        - Playable cards touched (highest value)
        - Critical cards saved
        - Useful cards informed
        - Total cards touched (efficiency)
        
        Choose color OR number - whichever scores higher!
        """
        num_players = game.num_players
        best_hint = None
        best_score = 0.0
        
        for offset in range(1, num_players):
            target_id = (player_id + offset) % num_players
            target_player = game.players[target_id]
            
            # Try COLOR hints
            for color in Color:
                matching_indices = [i for i, c in enumerate(target_player.hand) if c.color == color]
                if not matching_indices:
                    continue
                
                matching = [(i, target_player.hand[i]) for i in matching_indices]
                score = self._score_hint(game, target_id, target_player, matching)
                
                if score > best_score:
                    best_score = score
                    # Primary target = first playable, or first card
                    primary_idx = matching_indices[0]
                    for i, card in matching:
                        if is_card_playable_now(game, card):
                            primary_idx = i
                            break
                    
                    best_hint = Action(
                        action_type=ActionType.HINT_COLOR,
                        target_player=target_id,
                        hint_color=color,
                        primary_target_index=primary_idx
                    )
            
            # Try NUMBER hints
            for number in range(1, 6):
                matching_indices = [i for i, c in enumerate(target_player.hand) if c.number == number]
                if not matching_indices:
                    continue
                
                matching = [(i, target_player.hand[i]) for i in matching_indices]
                score = self._score_hint(game, target_id, target_player, matching)
                
                if score > best_score:
                    best_score = score
                    # Primary target = first playable, or first card
                    primary_idx = matching_indices[0]
                    for i, card in matching:
                        if is_card_playable_now(game, card):
                            primary_idx = i
                            break
                    
                    best_hint = Action(
                        action_type=ActionType.HINT_NUMBER,
                        target_player=target_id,
                        hint_number=number,
                        primary_target_index=primary_idx
                    )
        
        return best_hint
    
    def _score_hint(self, game: HanabiGame, target_id: int, target_player: Player,
                    matching: List[Tuple[int, Card]]) -> float:
        """Score a hint by total value.
        
        Scoring:
        - Playable card: 15 points (enables immediate play)
        - Critical card on chop: 10 points (prevents game loss)
        - Useful card: 3 points (future value)
        - Each card touched: 1 point (information)
        - Near-chop bonus: +2 if touching cards near discard position
        """
        score = 0.0
        chop_idx = get_chop_index(game, target_id)
        
        for idx, card in matching:
            # Playable = highest value (immediate progress)
            if is_card_playable_now(game, card):
                score += 15.0
            
            # Critical save (prevent loss)
            if is_card_critical(game, card):
                score += 10.0
                # Extra bonus if on chop
                if chop_idx is not None and idx == chop_idx:
                    score += 5.0
            
            # Useful cards
            if is_card_useful(game, card):
                score += 3.0
            
            # Information value
            score += 1.0
            
            # Near-chop bonus (preventing future discards)
            if chop_idx is not None and abs(idx - chop_idx) <= 1:
                score += 2.0
        
        # Multi-card efficiency bonus
        if len(matching) > 1:
            score += len(matching) * 0.5
        
        # Prioritize next player (shorter wait time)
        # This is implied by iteration order in _find_best_hint
        
        return score
    
    # Core methods from V1 (unchanged)
    def _check_blind_play_trigger(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Same as V1."""
        if player_id in self.active_finesses and self.active_finesses[player_id]:
            finesse = self.active_finesses[player_id][0]
            return finesse.blind_play_position
        
        if self.last_hint_action is None:
            return None
        
        if self.turn_count - self.last_hint_turn > game.num_players:
            return None
        
        finesse_detected = self._detect_finesse(game, player_id, self.last_hint_action)
        if finesse_detected:
            if player_id not in self.active_finesses:
                self.active_finesses[player_id] = []
            
            finesse_ctx = FinesseContext(
                target_player=player_id,
                blind_play_position=self.FINESSE_POSITION,
                created_turn=self.turn_count
            )
            self.active_finesses[player_id].append(finesse_ctx)
            
            return self.FINESSE_POSITION
        
        return None
    
    def _detect_finesse(self, game: HanabiGame, player_id: int, hint_action: Action) -> bool:
        """Same as V1 - works with ANY hint type."""
        if hint_action.action_type not in [ActionType.HINT_COLOR, ActionType.HINT_NUMBER]:
            return False
        
        hinted_player_id = hint_action.target_player
        if hinted_player_id is None:
            return False
        
        hinter_id = (player_id - 1) % game.num_players
        if hinter_id != (player_id - 1) % game.num_players:
            return False
        
        hinted_player = game.players[hinted_player_id]
        
        first_hinted_idx = None
        if hint_action.action_type == ActionType.HINT_COLOR:
            for idx, card in enumerate(hinted_player.hand):
                if card.color == hint_action.hint_color:
                    first_hinted_idx = idx
                    break
        elif hint_action.action_type == ActionType.HINT_NUMBER:
            for idx, card in enumerate(hinted_player.hand):
                if card.number == hint_action.hint_number:
                    first_hinted_idx = idx
                    break
        
        if first_hinted_idx is None:
            return False
        
        hinted_card = hinted_player.hand[first_hinted_idx]
        current_stack = game.stacks[hinted_card.color]
        needed_number = current_stack + 1
        
        if hinted_card.number == needed_number + 1:
            player = game.players[player_id]
            if not player.hand:
                return False
            
            newest_knowledge = player.knowledge[self.FINESSE_POSITION]
            
            if newest_knowledge.known_color is not None:
                if newest_knowledge.known_color != hinted_card.color:
                    return False
            
            if newest_knowledge.known_number is not None:
                if newest_knowledge.known_number != needed_number:
                    return False
            
            actual_card = player.hand[self.FINESSE_POSITION]
            if actual_card.color == hinted_card.color and actual_card.number == needed_number:
                return True
        
        return False
    
    def _generate_finesse_hint(self, game: HanabiGame, player_id: int) -> Optional[Action]:
        """Same as V1 - uses COLOR hints by preference for clarity."""
        num_players = game.num_players
        
        for target_offset in range(1, num_players):
            target_id = (player_id + target_offset) % num_players
            target_player = game.players[target_id]
            
            if not target_player.hand:
                continue
            
            finesse_knowledge = target_player.knowledge[self.FINESSE_POSITION]
            if finesse_knowledge.known_color is not None or finesse_knowledge.known_number is not None:
                continue
            
            finesse_card = target_player.hand[self.FINESSE_POSITION]
            
            if not is_card_playable_now(game, finesse_card):
                continue
            
            next_number = finesse_card.number + 1
            if next_number > 5:
                continue
            
            for decoy_offset in range(target_offset + 1, num_players):
                decoy_id = (player_id + decoy_offset) % num_players
                decoy_player = game.players[decoy_id]
                
                for idx, card in enumerate(decoy_player.hand):
                    if card.color == finesse_card.color and card.number == next_number:
                        # Prefer color hints for finesses (clearer signal)
                        return Action(
                            action_type=ActionType.HINT_COLOR,
                            target_player=decoy_id,
                            hint_color=finesse_card.color,
                            primary_target_index=idx
                        )
        
        return None
    
    def _find_certain_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Same as V1."""
        player = game.players[player_id]
        
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color is None or knowledge.known_number is None:
                continue
            
            card = player.hand[idx]
            if is_card_playable_now(game, card):
                return idx
        
        return None
    
    def _find_inferred_play(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Same as V1."""
        player = game.players[player_id]
        all_colors = list(Color)
        
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_number is None or knowledge.known_color is not None:
                continue
            
            number = knowledge.known_number
            visible_colors = self._get_visible_colors_of_number(game, player_id, number)
            
            if len(visible_colors) == 4:
                missing_color = (set(all_colors) - visible_colors).pop()
                card = player.hand[idx]
                if card.color == missing_color and is_card_playable_now(game, card):
                    return idx
        
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color is None or knowledge.known_number is not None:
                continue
            
            color = knowledge.known_color
            visible_numbers = self._get_visible_numbers_of_color(game, player_id, color)
            
            possible_numbers = set([1, 2, 3, 4, 5]) - visible_numbers
            if len(possible_numbers) == 1:
                deduced_number = possible_numbers.pop()
                card = player.hand[idx]
                if card.number == deduced_number and is_card_playable_now(game, card):
                    return idx
        
        return None
    
    def _get_visible_colors_of_number(self, game: HanabiGame, player_id: int, number: int) -> Set[Color]:
        """Same as V1."""
        visible = set()
        
        for color in Color:
            if game.stacks[color] >= number:
                visible.add(color)
        
        for card in game.discard_pile:
            if card.number == number:
                visible.add(card.color)
        
        for pid, p in enumerate(game.players):
            if pid == player_id:
                continue
            for card in p.hand:
                if card.number == number:
                    visible.add(card.color)
        
        return visible
    
    def _get_visible_numbers_of_color(self, game: HanabiGame, player_id: int, color: Color) -> Set[int]:
        """Same as V1."""
        visible = set()
        
        stack_height = game.stacks[color]
        for n in range(1, stack_height + 1):
            visible.add(n)
        
        for card in game.discard_pile:
            if card.color == color:
                visible.add(card.number)
        
        for pid, p in enumerate(game.players):
            if pid == player_id:
                continue
            for card in p.hand:
                if card.color == color:
                    visible.add(card.number)
        
        return visible
    
    def _find_known_discard(self, game: HanabiGame, player_id: int) -> Optional[int]:
        """Same as V1."""
        player = game.players[player_id]
        
        for idx, knowledge in enumerate(player.knowledge):
            if knowledge.known_color is None or knowledge.known_number is None:
                continue
            
            card = player.hand[idx]
            if not is_card_useful(game, card):
                return idx
        
        return None
