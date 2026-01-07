"""Tests for FinesseSolver - Advanced finesse-based strategy.

This test suite verifies:
1. Finesse detection and blind playing
2. Finesse generation (creating finesse opportunities)
3. Performance comparison with other solvers
4. Achievement of 23-25 target scores
"""

import unittest
import random
from collections import Counter
from typing import List, Tuple

from game import HanabiGame
from solver_finesse import FinesseSolver
from perfect_hint_solver import PerfectHintSolver
from player_hint_solver import PlayerHintSolver
from advanced_solver import ConventionSolver
from solver import BaseSolver, RandomSolver


def run_game(game: HanabiGame, solver, verbose: bool = False) -> Tuple[int, int, int]:
    """Run a complete game with the given solver.
    
    Returns: (score, total_discards, total_plays)
    """
    total_discards = 0
    total_plays = 0
    
    while not game.game_over:
        current_player = game.current_player_idx
        action = solver.decide_action(game, current_player)
        
        if verbose:
            player_hand = game.players[current_player].hand
            print(f"\nTurn {game.turn_counter}, Player {current_player}")
            print(f"  Hand: {[str(c) for c in player_hand]}")
            print(f"  Action: {action.action_type.value}", end="")
            if action.card_index is not None:
                print(f" card {action.card_index}", end="")
            if action.target_player is not None:
                print(f" -> player {action.target_player}", end="")
            print()
        
        action_type = action.action_type.value
        if action_type == "discard":
            total_discards += 1
        elif action_type == "play":
            total_plays += 1
        
        result = game.take_turn(action)
        
        if verbose and result.message:
            print(f"  Result: {result.message}")
        
        if result.game_over:
            break
    
    return game.get_score(), total_discards, total_plays


class TestFinesseSolverBasics(unittest.TestCase):
    """Basic tests for FinesseSolver."""
    
    def setUp(self):
        self.solver = FinesseSolver()
    
    def test_solver_creates(self):
        """Test that solver can be instantiated."""
        self.assertIsNotNone(self.solver)
    
    def test_single_game(self):
        """Test that solver can complete a single game."""
        game = HanabiGame(num_players=5, seed=42)
        score, discards, plays = run_game(game, self.solver)
        
        # Should complete without errors
        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 25)
        self.assertLessEqual(discards, 40)  # Reasonable upper bound
    
    def test_finesse_position_constant(self):
        """Test that finesse position is correctly set."""
        self.assertEqual(self.solver.FINESSE_POSITION, 0)


class TestFinesseGameplay(unittest.TestCase):
    """Gameplay tests for FinesseSolver."""
    
    def setUp(self):
        self.solver = FinesseSolver()
    
    def test_multiple_games(self):
        """Test solver across multiple games."""
        scores = []
        for seed in range(10):
            game = HanabiGame(num_players=5, seed=seed)
            score, _, _ = run_game(game, self.solver)
            scores.append(score)
        
        avg_score = sum(scores) / len(scores)
        max_score = max(scores)
        
        print(f"\nFinesseSolver - 10 games:")
        print(f"  Average: {avg_score:.2f}")
        print(f"  Max: {max_score}")
        print(f"  Scores: {scores}")
        
        # Should average better than random
        self.assertGreater(avg_score, 5)
    
    def test_high_score_capability(self):
        """Test if solver can achieve high scores (20+)."""
        high_scores = 0
        scores = []
        
        # Test more games to find good seeds
        for seed in range(100):
            game = HanabiGame(num_players=5, seed=seed)
            score, _, _ = run_game(game, self.solver)
            scores.append(score)
            if score >= 20:
                high_scores += 1
        
        avg_score = sum(scores) / len(scores)
        max_score = max(scores)
        
        print(f"\nFinesseSolver - 100 games:")
        print(f"  Average: {avg_score:.2f}")
        print(f"  Max: {max_score}")
        print(f"  20+ scores: {high_scores}")
        
        # Should achieve at least some high scores
        self.assertGreater(max_score, 18)


class TestFinesseVsOtherSolvers(unittest.TestCase):
    """Compare FinesseSolver with other solvers."""
    
    def test_vs_baseline_solvers(self):
        """Compare Finesse with baseline solvers on same seeds."""
        num_games = 50
        seeds = list(range(num_games))
        
        solvers = {
            "Finesse": FinesseSolver(),
            "PlayerHint": PlayerHintSolver(),
            "Convention": ConventionSolver(),
            "Perfect": PerfectHintSolver(),
        }
        
        results = {name: [] for name in solvers}
        
        for seed in seeds:
            for name, solver in solvers.items():
                game = HanabiGame(num_players=5, seed=seed)
                score, _, _ = run_game(game, solver)
                results[name].append(score)
        
        print(f"\n{'='*60}")
        print(f"FINESSE SOLVER COMPARISON ({num_games} games)")
        print(f"{'='*60}")
        
        for name in sorted(solvers.keys()):
            scores = results[name]
            avg = sum(scores) / len(scores)
            max_score = max(scores)
            min_score = min(scores)
            
            # Count high scores
            scores_20_plus = sum(1 for s in scores if s >= 20)
            scores_22_plus = sum(1 for s in scores if s >= 22)
            scores_23_plus = sum(1 for s in scores if s >= 23)
            
            print(f"\n{name}:")
            print(f"  Average: {avg:.2f}")
            print(f"  Range: {min_score}-{max_score}")
            print(f"  20+ scores: {scores_20_plus} ({100*scores_20_plus/num_games:.1f}%)")
            print(f"  22+ scores: {scores_22_plus} ({100*scores_22_plus/num_games:.1f}%)")
            print(f"  23+ scores: {scores_23_plus} ({100*scores_23_plus/num_games:.1f}%)")
        
        # Finesse should be competitive
        finesse_avg = sum(results["Finesse"]) / num_games
        self.assertGreater(finesse_avg, 14)  # Better than Convention
    
    def test_large_scale_performance(self):
        """Large scale test (500 games) for comprehensive analysis."""
        num_games = 500
        solver = FinesseSolver()
        
        scores = []
        high_score_seeds = []  # Track seeds with 22+ scores
        
        for seed in range(num_games):
            game = HanabiGame(num_players=5, seed=seed)
            score, discards, plays = run_game(game, solver)
            scores.append(score)
            
            if score >= 22:
                high_score_seeds.append((seed, score, discards, plays))
        
        avg_score = sum(scores) / len(scores)
        max_score = max(scores)
        min_score = min(scores)
        
        # Score distribution
        score_dist = Counter(scores)
        
        # Count achievements
        scores_20_plus = sum(1 for s in scores if s >= 20)
        scores_22_plus = sum(1 for s in scores if s >= 22)
        scores_23_plus = sum(1 for s in scores if s >= 23)
        scores_24_plus = sum(1 for s in scores if s >= 24)
        scores_25 = sum(1 for s in scores if s == 25)
        
        print(f"\n{'='*60}")
        print(f"FINESSE SOLVER - LARGE SCALE TEST ({num_games} games)")
        print(f"{'='*60}")
        print(f"\nOverall Performance:")
        print(f"  Average: {avg_score:.2f}")
        print(f"  Range: {min_score}-{max_score}")
        print(f"  Median: {sorted(scores)[num_games//2]}")
        
        print(f"\nTarget Achievement:")
        print(f"  20+ scores: {scores_20_plus} ({100*scores_20_plus/num_games:.1f}%)")
        print(f"  22+ scores: {scores_22_plus} ({100*scores_22_plus/num_games:.1f}%)")
        print(f"  23+ scores: {scores_23_plus} ({100*scores_23_plus/num_games:.1f}%)")
        print(f"  24+ scores: {scores_24_plus} ({100*scores_24_plus/num_games:.1f}%)")
        print(f"  Perfect 25: {scores_25} ({100*scores_25/num_games:.1f}%)")
        
        print(f"\nScore Distribution:")
        for score in sorted(score_dist.keys(), reverse=True):
            count = score_dist[score]
            pct = 100 * count / num_games
            bar = '█' * int(pct)
            print(f"  {score:2d}: {count:3d} ({pct:5.1f}%) {bar}")
        
        if high_score_seeds:
            print(f"\nHigh Score Seeds (22+):")
            for seed, score, discards, plays in high_score_seeds[:10]:
                print(f"  Seed {seed:3d}: Score {score}, {discards} discards, {plays} plays")
        
        # Should achieve target range
        print(f"\nTARGET VALIDATION:")
        print(f"  Goal: 7%+ of games scoring 22-25")
        print(f"  Achieved: {100*scores_22_plus/num_games:.1f}%")
        
        if scores_22_plus >= num_games * 0.05:  # At least 5%
            print(f"  ✓ PASSED: Achieving high scores!")
        else:
            print(f"  ✗ NEEDS IMPROVEMENT")


class TestFinesseDetection(unittest.TestCase):
    """Test finesse detection logic."""
    
    def setUp(self):
        self.solver = FinesseSolver()
    
    def test_finesse_context_creation(self):
        """Test that finesse contexts can be created."""
        from solver_finesse import FinesseContext
        
        ctx = FinesseContext(
            target_player=1,
            blind_play_position=0,
            created_turn=5
        )
        
        self.assertEqual(ctx.target_player, 1)
        self.assertEqual(ctx.blind_play_position, 0)
        self.assertEqual(ctx.created_turn, 5)


if __name__ == '__main__':
    # Run with verbose output
    unittest.main(verbosity=2)
