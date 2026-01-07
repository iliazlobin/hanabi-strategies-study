"""Analyze why FinesseSolver doesn't reach 24-25 consistently.

This script runs games and tracks:
- When/why games fail to reach 25
- Resource exhaustion (hints, discards, fuses)
- Missed finesse opportunities
"""

from solver_finesse import FinesseSolver
from game import HanabiGame


def analyze_game(seed: int):
    """Run a game and analyze why it didn't reach 25."""
    game = HanabiGame(num_players=5, seed=seed)
    solver = FinesseSolver()
    
    turns = 0
    max_turns = 1000
    
    plays = 0
    discards = 0
    hints = 0
    finesses_triggered = 0
    
    while not game.game_over and turns < max_turns:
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
    
    # Analyze why we didn't get 25
    reasons = []
    
    if game.fuse_tokens == 0:
        reasons.append("RAN_OUT_OF_FUSES")
    
    if len(game.deck) == 0 and game.turns_remaining == 0:
        reasons.append("DECK_EXHAUSTED")
    
    if game.info_tokens == 0 and score < 20:
        reasons.append("HINT_STARVATION")
    
    if discards > 12:
        reasons.append("TOO_MANY_DISCARDS")
    
    # Calculate hint efficiency
    hint_eff = plays / hints if hints > 0 else 0
    
    if hint_eff < 1.4:
        reasons.append(f"LOW_HINT_EFFICIENCY_{hint_eff:.2f}")
    
    # Check final state
    final_info = game.info_tokens
    final_fuses = game.fuse_tokens
    
    return {
        'seed': seed,
        'score': score,
        'turns': turns,
        'plays': plays,
        'discards': discards,
        'hints': hints,
        'hint_eff': hint_eff,
        'final_info': final_info,
        'final_fuses': final_fuses,
        'reasons': reasons if score < 25 else ['PERFECT']
    }


if __name__ == '__main__':
    print("Analyzing FinesseSolver performance across 100 games...")
    print("="*70)
    
    results = [analyze_game(seed) for seed in range(100)]
    
    # Group by score
    by_score = {}
    for r in results:
        score = r['score']
        if score not in by_score:
            by_score[score] = []
        by_score[score].append(r)
    
    # Summary
    print(f"\nScore Distribution:")
    for score in sorted(by_score.keys(), reverse=True):
        count = len(by_score[score])
        print(f"  {score}: {count} games ({count}%)")
    
    # Analyze failures (< 22)
    print(f"\n{'='*70}")
    print("Analyzing games scoring < 22:")
    print("="*70)
    
    low_scores = [r for r in results if r['score'] < 22]
    
    if low_scores:
        # Count reasons
        reason_counts = {}
        for r in low_scores:
            for reason in r['reasons']:
                reason_counts[reason] = reason_counts.get(reason, 0) + 1
        
        print(f"\nFailure Reasons (n={len(low_scores)}):")
        for reason, count in sorted(reason_counts.items(), key=lambda x: -x[1]):
            print(f"  {reason}: {count} ({count/len(low_scores)*100:.1f}%)")
        
        # Stats
        avg_hint_eff = sum(r['hint_eff'] for r in low_scores) / len(low_scores)
        avg_discards = sum(r['discards'] for r in low_scores) / len(low_scores)
        avg_hints = sum(r['hints'] for r in low_scores) / len(low_scores)
        
        print(f"\nLow-score game stats:")
        print(f"  Avg hint efficiency: {avg_hint_eff:.2f}")
        print(f"  Avg discards: {avg_discards:.1f}")
        print(f"  Avg hints given: {avg_hints:.1f}")
    
    # Analyze elite scores (22-25)
    print(f"\n{'='*70}")
    print("Analyzing elite games (22-25):")
    print("="*70)
    
    elite = [r for r in results if r['score'] >= 22]
    
    if elite:
        avg_hint_eff = sum(r['hint_eff'] for r in elite) / len(elite)
        avg_discards = sum(r['discards'] for r in elite) / len(elite)
        avg_hints = sum(r['hints'] for r in elite) / len(elite)
        avg_fuses_left = sum(r['final_fuses'] for r in elite) / len(elite)
        
        print(f"\nElite game stats (n={len(elite)}):")
        print(f"  Avg hint efficiency: {avg_hint_eff:.2f}")
        print(f"  Avg discards: {avg_discards:.1f}")
        print(f"  Avg hints given: {avg_hints:.1f}")
        print(f"  Avg fuses remaining: {avg_fuses_left:.1f}")
        
        # Find best game
        best = max(elite, key=lambda x: x['score'])
        print(f"\nBest game (seed={best['seed']}, score={best['score']}):")
        print(f"  Hint efficiency: {best['hint_eff']:.2f}")
        print(f"  Discards: {best['discards']}")
        print(f"  Hints: {best['hints']}")
        print(f"  Final fuses: {best['final_fuses']}")
    
    print(f"\n{'='*70}")
    print("CONCLUSION:")
    print("="*70)
    
    avg_score = sum(r['score'] for r in results) / len(results)
    print(f"Average score: {avg_score:.2f}/25")
    print(f"Elite rate (22+): {len(elite)}/{len(results)} ({len(elite)}%)")
    
    if elite:
        print(f"\nKey insight: Elite games have {avg_hint_eff:.2f} hint efficiency")
        print(f"Target: Need ~1.8-2.0 plays/hint for consistent 23-25 scores")
