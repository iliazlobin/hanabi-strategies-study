"""Test and compare FinesseSolver variants.

Compares:
- FinesseSolver V1 (original)
- FinesseSolver V2 (optimized with probabilistic plays)
"""

import unittest
from game import HanabiGame
from solver_finesse import FinesseSolver
from solver_finesse_v2 import FinesseSolverV2


def run_game(solver, seed: int) -> int:
    """Run a single game and return score."""
    game = HanabiGame(num_players=5, seed=seed)
    turns = 0
    while not game.game_over and turns < 1000:
        action = solver.decide_action(game, game.current_player_idx)
        game.take_turn(action)
        turns += 1
    return game.get_score()


class TestFinesseVariants(unittest.TestCase):
    """Compare different finesse solver variants."""
    
    def test_quick_comparison_10_games(self):
        """Quick test: 10 games per variant."""
        print("\n" + "="*70)
        print("QUICK COMPARISON: 10 games per variant")
        print("="*70)
        
        num_games = 10
        results = {}
        
        for name, solver_class in [
            ("V1_Original", FinesseSolver),
            ("V2_Probabilistic", FinesseSolverV2),
        ]:
            scores = []
            for seed in range(num_games):
                solver = solver_class()
                score = run_game(solver, seed)
                scores.append(score)
            
            results[name] = scores
            avg = sum(scores) / len(scores)
            max_score = max(scores)
            elite_count = sum(1 for s in scores if s >= 22)
            elite_pct = (elite_count / len(scores)) * 100
            
            print(f"\n{name}:")
            print(f"  Average: {avg:.2f}")
            print(f"  Max: {max_score}")
            print(f"  Elite (22+): {elite_count}/{num_games} ({elite_pct:.1f}%)")
            print(f"  Scores: {sorted(scores, reverse=True)}")
        
        # Statistical comparison
        v1_avg = sum(results["V1_Original"]) / len(results["V1_Original"])
        v2_avg = sum(results["V2_Probabilistic"]) / len(results["V2_Probabilistic"])
        
        print(f"\n{'='*70}")
        print(f"WINNER: V2" if v2_avg > v1_avg else "WINNER: V1")
        print(f"Improvement: {v2_avg - v1_avg:+.2f} points")
        print(f"{'='*70}")
    
    def test_medium_comparison_100_games(self):
        """Medium test: 100 games per variant."""
        print("\n" + "="*70)
        print("MEDIUM COMPARISON: 100 games per variant")
        print("="*70)
        
        num_games = 100
        results = {}
        
        for name, solver_class in [
            ("V1_Original", FinesseSolver),
            ("V2_Probabilistic", FinesseSolverV2),
        ]:
            scores = []
            for seed in range(num_games):
                solver = solver_class()
                score = run_game(solver, seed)
                scores.append(score)
            
            results[name] = scores
            avg = sum(scores) / len(scores)
            median = sorted(scores)[len(scores)//2]
            max_score = max(scores)
            
            # Score distribution
            score_23_25 = sum(1 for s in scores if s >= 23)
            score_22 = sum(1 for s in scores if s == 22)
            score_20_21 = sum(1 for s in scores if 20 <= s <= 21)
            score_below_20 = sum(1 for s in scores if s < 20)
            
            print(f"\n{name}:")
            print(f"  Average: {avg:.2f}")
            print(f"  Median: {median}")
            print(f"  Max: {max_score}")
            print(f"  Score Distribution:")
            print(f"    23-25: {score_23_25} ({score_23_25/num_games*100:.1f}%)")
            print(f"    22:    {score_22} ({score_22/num_games*100:.1f}%)")
            print(f"    20-21: {score_20_21} ({score_20_21/num_games*100:.1f}%)")
            print(f"    <20:   {score_below_20} ({score_below_20/num_games*100:.1f}%)")
        
        # Statistical comparison
        v1_avg = sum(results["V1_Original"]) / len(results["V1_Original"])
        v2_avg = sum(results["V2_Probabilistic"]) / len(results["V2_Probabilistic"])
        
        v1_elite = sum(1 for s in results["V1_Original"] if s >= 22)
        v2_elite = sum(1 for s in results["V2_Probabilistic"] if s >= 22)
        
        print(f"\n{'='*70}")
        print(f"COMPARISON:")
        print(f"  Average: V1={v1_avg:.2f} vs V2={v2_avg:.2f} (Δ {v2_avg-v1_avg:+.2f})")
        print(f"  Elite (22+): V1={v1_elite} vs V2={v2_elite} (Δ {v2_elite-v1_elite:+d})")
        print(f"  WINNER: {'V2 Probabilistic' if v2_avg > v1_avg else 'V1 Original'}")
        print(f"{'='*70}")
    
    def test_single_game_debug(self):
        """Debug a single game to see decision differences."""
        print("\n" + "="*70)
        print("SINGLE GAME DEBUG (seed=42)")
        print("="*70)
        
        for name, solver_class in [
            ("V1_Original", FinesseSolver),
            ("V2_Probabilistic", FinesseSolverV2),
        ]:
            solver = solver_class()
            game = HanabiGame(num_players=5, seed=42)
            
            turns = 0
            plays = 0
            discards = 0
            hints = 0
            
            while not game.game_over and turns < 100:
                action = solver.decide_action(game, game.current_player_idx)
                if action.action_type.value == "play":
                    plays += 1
                elif action.action_type.value == "discard":
                    discards += 1
                elif action.action_type.value in ["hint_color", "hint_number"]:
                    hints += 1
                
                game.take_turn(action)
                turns += 1
            
            score = game.get_score()
            
            print(f"\n{name}:")
            print(f"  Score: {score}/25")
            print(f"  Turns: {turns}")
            print(f"  Plays: {plays}")
            print(f"  Discards: {discards}")
            print(f"  Hints: {hints}")
            print(f"  Hint Efficiency: {plays/hints:.2f} plays/hint" if hints > 0 else "")
            print(f"  Fuses Remaining: {game.fuse_tokens}")


if __name__ == '__main__':
    # Run tests
    suite = unittest.TestLoader().loadTestsFromTestCase(TestFinesseVariants)
    runner = unittest.TextTestRunner(verbosity=2)
    runner.run(suite)
