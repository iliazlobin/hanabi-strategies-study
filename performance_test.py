"""Performance benchmarks for Hanabi solvers."""

from card import Color
from game import HanabiGame, ActionType
from solver import RandomSolver, BaseSolver
from advanced_solver import ConventionSolver
from player_hint_solver import PlayerHintSolver
from solver_finesse import FinesseSolver
from solver_hatguess import HatGuessingSolver


def benchmark_solver(solver_class, solver_name: str, num_games: int = 20):
    """Run benchmark for a specific solver."""
    scores = []
    details = []
    
    for seed in range(num_games):
        game = HanabiGame(num_players=5, seed=seed)
        # Create one solver instance per player for stateful solvers
        solvers = [solver_class() for _ in range(game.num_players)]
        turns = 0
        
        while not game.game_over and turns < 300:
            current_player = game.current_player_idx
            action = solvers[current_player].decide_action(game, current_player)
            result = game.take_turn(action)
            
            # For hat-guessing solver, notify all players about hints
            if solver_name == "HatGuessingSolver":
                if action.action_type == ActionType.HINT_COLOR or action.action_type == ActionType.HINT_NUMBER:
                    for pidx, solver in enumerate(solvers):
                        solver.receive_hint(game, action, current_player, pidx)
            
            turns += 1
        
        scores.append(game.get_score())
        details.append({
            'seed': seed,
            'score': game.get_score(),
            'turns': turns,
            'fuses': game.fuse_tokens,
            'info': game.info_tokens,
            'stacks': {color.value: game.stacks[color] for color in Color}
        })
    
    avg_score = sum(scores) / len(scores)
    max_score = max(scores)
    min_score = min(scores)
    
    return {
        'solver': solver_name,
        'scores': scores,
        'details': details,
        'avg': avg_score,
        'max': max_score,
        'min': min_score
    }


def print_results(results: dict):
    """Print detailed results for a solver."""
    print(f"\n{'='*70}")
    print(f"{results['solver']} Results")
    print(f"{'='*70}")
    
    for d in results['details']:
        stacks_str = ', '.join(f"{c[0].upper()}:{v}" for c, v in d['stacks'].items())
        print(f"Game {d['seed']:2d}: Score={d['score']:2d} | "
              f"Turns={d['turns']:3d} | Fuse={d['fuses']} | Info={d['info']} | "
              f"Stacks: [{stacks_str}]")
    
    print(f"{'-'*70}")
    print(f"Average: {results['avg']:.2f} | "
          f"Min: {results['min']} | "
          f"Max: {results['max']}")
    print(f"{'='*70}")


def compare_solvers(num_games: int = 20):
    """Compare performance of all solvers."""
    print(f"\n{'#'*70}")
    print(f"# Hanabi Solver Performance Benchmark ({num_games} games)")
    print(f"{'#'*70}")
    
    # Benchmark each solver
    print("\n🎲 Testing RandomSolver...")
    random_results = benchmark_solver(RandomSolver, "RandomSolver", num_games)
    
    print("🎯 Testing BaseSolver...")
    base_results = benchmark_solver(BaseSolver, "BaseSolver", num_games)
    
    print("🤝 Testing ConventionSolver...")
    convention_results = benchmark_solver(ConventionSolver, "ConventionSolver", num_games)
    
    print("💡 Testing PlayerHintSolver...")
    player_hint_results = benchmark_solver(PlayerHintSolver, "PlayerHintSolver", num_games)
    
    print("✨ Testing FinesseSolver...")
    finesse_results = benchmark_solver(FinesseSolver, "FinesseSolver", num_games)
    
    print("🎩 Testing HatGuessingSolver...")
    hatguess_results = benchmark_solver(HatGuessingSolver, "HatGuessingSolver", num_games)
    
    # Print individual results
    print_results(random_results)
    print_results(base_results)
    print_results(convention_results)
    print_results(player_hint_results)
    print_results(finesse_results)
    print_results(hatguess_results)
    
    # Print comparison summary
    print(f"\n{'='*70}")
    print(f"SUMMARY COMPARISON")
    print(f"{'='*70}")
    print(f"{'Solver':<20} {'Avg Score':>10} {'Min':>6} {'Max':>6} {'vs Random':>12}")
    print(f"{'-'*70}")
    
    all_results = [random_results, base_results, convention_results, 
                   player_hint_results, finesse_results, hatguess_results]
    
    for results in all_results:
        improvement = ((results['avg'] - random_results['avg']) / random_results['avg'] * 100)
        vs_random = f"+{improvement:.1f}%" if improvement > 0 else f"{improvement:.1f}%"
        if results['solver'] == 'RandomSolver':
            vs_random = "baseline"
        
        print(f"{results['solver']:<20} {results['avg']:>10.2f} {results['min']:>6} {results['max']:>6} {vs_random:>12}")
    
    print(f"{'='*70}\n")
    
    # Check if advanced solvers meet target
    target_score = 16.0
    advanced_results = [convention_results, player_hint_results, finesse_results, hatguess_results]
    for results in advanced_results:
        if results['avg'] >= target_score:
            print(f"✓ {results['solver']} PASSED: {results['avg']:.2f} >= {target_score}")
        else:
            print(f"✗ {results['solver']} FAILED: {results['avg']:.2f} < {target_score}")
            print(f"  Gap: {target_score - results['avg']:.2f} points needed")
    print()


if __name__ == "__main__":
    import sys
    
    # Allow custom number of games via command line
    num_games = 20
    if len(sys.argv) > 1:
        num_games = int(sys.argv[1])
    
    compare_solvers(num_games)
