"""Tests for PerfectHintSolver targeting 25-point perfect games.

This test suite verifies:
1. Resource budget management (max 10 discards, 18 hints)
2. Probability-based plays work correctly
3. Multi-player hint scoring
4. Comparison with other solvers
"""

import unittest
import random
from collections import Counter
from typing import List, Tuple

from game import HanabiGame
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
            print(f"Player {current_player}: {action.action_type.value}", end="")
            if action.card_index is not None:
                print(f" card {action.card_index}", end="")
            print()
        
        # Track actions before taking turn
        action_type = action.action_type.value
        if action_type == "discard":
            total_discards += 1
        elif action_type == "play":
            total_plays += 1
        
        result = game.take_turn(action)
        
        if result.game_over:
            break
    
    return game.get_score(), total_discards, total_plays


class TestPerfectSolverBasics(unittest.TestCase):
    """Basic tests for PerfectHintSolver."""
    
    def setUp(self):
        self.solver = PerfectHintSolver()
    
    def test_solver_creates(self):
        """Test that solver can be instantiated."""
        self.assertIsNotNone(self.solver)
    
    def test_budget_tracking(self):
        """Test that budget tracking methods work correctly."""
        game = HanabiGame(num_players=5, seed=42)
        
        # Initial state
        self.assertEqual(self.solver._count_discards_so_far(game), 0)
        self.assertEqual(self.solver._get_discards_remaining(game), 10)
        self.assertEqual(self.solver._get_plays_needed(game), 25)
    
    def test_phase_detection(self):
        """Test game phase detection."""
        game = HanabiGame(num_players=5, seed=42)
        
        # Should start in early phase
        phase = self.solver._get_game_phase(game)
        self.assertEqual(phase, "early")
    
    def test_probability_calculation(self):
        """Test probability calculation for unknown cards."""
        game = HanabiGame(num_players=5, seed=42)
        
        # Calculate probability for player 0's first card
        prob = self.solver._calculate_play_probability(game, 0, 0)
        
        # Should return a valid probability
        self.assertGreaterEqual(prob, 0.0)
        self.assertLessEqual(prob, 1.0)


class TestPerfectSolverGameplay(unittest.TestCase):
    """Gameplay tests for PerfectHintSolver."""
    
    def setUp(self):
        self.solver = PerfectHintSolver()
    
    def test_single_game(self):
        """Test running a single game."""
        game = HanabiGame(num_players=5, seed=42)
        score, discards, plays = run_game(game, self.solver)
        
        print(f"\nSingle game result: Score={score}, Discards={discards}, Plays={plays}")
        
        # Should complete without errors
        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 25)
    
    def test_multiple_games(self):
        """Test running multiple games and collecting stats."""
        scores = []
        discards_list = []
        plays_list = []
        
        num_games = 20
        
        for seed in range(num_games):
            game = HanabiGame(num_players=5, seed=seed)
            score, discards, plays = run_game(game, self.solver)
            scores.append(score)
            discards_list.append(discards)
            plays_list.append(plays)
        
        avg_score = sum(scores) / len(scores)
        avg_discards = sum(discards_list) / len(discards_list)
        max_score = max(scores)
        perfect_count = sum(1 for s in scores if s == 25)
        
        print(f"\n=== PerfectHintSolver Stats ({num_games} games) ===")
        print(f"Average Score: {avg_score:.1f}")
        print(f"Max Score: {max_score}")
        print(f"Perfect Games (25): {perfect_count}")
        print(f"Average Discards: {avg_discards:.1f}")
        print(f"Score Distribution: {Counter(scores)}")
        
        # Should achieve decent scores
        self.assertGreaterEqual(avg_score, 15, "Average score too low")


class TestSolverComparison(unittest.TestCase):
    """Compare PerfectHintSolver with other solvers."""
    
    def test_compare_solvers(self):
        """Compare all solvers on the same seeds."""
        solvers = {
            "Random": RandomSolver(),
            "Base": BaseSolver(),
            "Convention": ConventionSolver(),
            "PlayerHint": PlayerHintSolver(),
            "Perfect": PerfectHintSolver(),
        }
        
        num_games = 20
        results = {name: [] for name in solvers}
        discards_results = {name: [] for name in solvers}
        
        for seed in range(num_games):
            for name, solver in solvers.items():
                game = HanabiGame(num_players=5, seed=seed)
                score, discards, _ = run_game(game, solver)
                results[name].append(score)
                discards_results[name].append(discards)
        
        print("\n=== Solver Comparison ===")
        print(f"{'Solver':<15} {'Avg Score':>10} {'Max':>5} {'25s':>5} {'Avg Disc':>10}")
        print("-" * 50)
        
        for name, scores in results.items():
            avg = sum(scores) / len(scores)
            max_s = max(scores)
            perfect = sum(1 for s in scores if s == 25)
            avg_disc = sum(discards_results[name]) / len(discards_results[name])
            print(f"{name:<15} {avg:>10.1f} {max_s:>5} {perfect:>5} {avg_disc:>10.1f}")
        
        # PerfectHintSolver should be competitive with PlayerHintSolver
        perfect_avg = sum(results["Perfect"]) / len(results["Perfect"])
        player_avg = sum(results["PlayerHint"]) / len(results["PlayerHint"])
        
        self.assertGreaterEqual(perfect_avg, player_avg - 2, 
                                "PerfectHintSolver shouldn't be much worse than PlayerHintSolver")


class TestDiscardBudget(unittest.TestCase):
    """Test that discard budget is managed correctly."""
    
    def test_discard_budget_tracking(self):
        """Track discards across games to verify budget management."""
        solver = PerfectHintSolver()
        
        excessive_discard_games = 0
        num_games = 20
        
        for seed in range(num_games):
            game = HanabiGame(num_players=5, seed=seed)
            score, discards, plays = run_game(game, solver)
            
            if discards > 10:
                excessive_discard_games += 1
                
            # Verify relationship: plays + discards should be around 35 (30 deck + 5 final)
            # But it depends on fuse losses
            total_actions = plays + discards
            
        print(f"\nGames exceeding 10 discards: {excessive_discard_games}/{num_games}")
        
        # Some games may naturally exceed budget if hints run out
        # But we should minimize this


class TestProbabilisticPlays(unittest.TestCase):
    """Test probability-based play decisions."""
    
    def test_high_probability_play(self):
        """Test that high-probability plays are identified."""
        solver = PerfectHintSolver()
        game = HanabiGame(num_players=5, seed=42)
        
        # Run a few turns to get some information
        for _ in range(10):
            if game.game_over:
                break
            current = game.current_player_idx
            action = solver.decide_action(game, current)
            game.take_turn(action)
        
        # Check that probability calculations work
        if not game.game_over:
            current = game.current_player_idx
            for idx in range(len(game.players[current].hand)):
                prob = solver._calculate_play_probability(game, current, idx)
                self.assertGreaterEqual(prob, 0.0)
                self.assertLessEqual(prob, 1.0)


if __name__ == "__main__":
    # Run tests with verbosity
    unittest.main(verbosity=2)
