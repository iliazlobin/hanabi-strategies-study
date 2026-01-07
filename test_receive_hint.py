"""Test if receive_hint is actually being called and decoding properly."""

import random
from game import HanabiGame, ActionType, Color, Action
from solver_hatguess import HatGuessingSolver

def test_receive_hint():
    """Test that receive_hint decodes and sets priorities."""
    random.seed(42)
    game = HanabiGame(num_players=4)
    solvers = [HatGuessingSolver() for _ in range(4)]
    
    print("="*80)
    print("TESTING receive_hint()")
    print("="*80)
    
    # Initial state
    print("\nInitial hands:")
    for i, player in enumerate(game.players):
        print(f"P{i}: {player.hand}")
        print(f"P{i} priorities: {solvers[i].position_priority}")
    
    # Player 0 gives a hint
    print("\n" + "="*80)
    print("P0 decides action...")
    action = solvers[0].decide_action(game, 0)
    print(f"P0 action: {action}")
    
    # Execute the action
    result = game.take_turn(action)
    print(f"Action result: success={result.success}")
    
    # Manually call receive_hint for all players
    if action.action_type in (ActionType.HINT_COLOR, ActionType.HINT_NUMBER):
        print("\n" + "="*80)
        print(f"Calling receive_hint() for all players...")
        print(f"Hinter: P0, Target: P{action.target_player}")
        
        for pidx in range(4):
            print(f"\n--- Player {pidx} ---")
            print(f"Before: priorities = {solvers[pidx].position_priority}")
            solvers[pidx].receive_hint(game, action, 0, pidx)
            print(f"After: priorities = {solvers[pidx].position_priority}")
    
    print("\n" + "="*80)
    print("COMPLETE")

if __name__ == "__main__":
    test_receive_hint()
