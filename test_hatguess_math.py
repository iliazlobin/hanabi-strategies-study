"""Verify hat-guessing encoding/decoding math."""

from game import HanabiGame, ActionType
from solver_hatguess import HatGuessingSolver
from card import Color

def test_encoding_math():
    """Test if encoding and decoding are inverses."""
    game = HanabiGame(num_players=5, seed=42)
    solver = HatGuessingSolver()
    hinter_idx = 0
    
    print("="*80)
    print("TESTING ENCODING/DECODING MATH")
    print("="*80)
    
    # Show hands
    for pidx, player in enumerate(game.players):
        hand_str = ' '.join([f"{c.color.value[0]}{c.number}" if c else "??" 
                            for c in player.hand])
        playable_pos = solver._find_playable_position(game, pidx)
        print(f"Player {pidx}: {hand_str} -> playable at pos {playable_pos}")
    
    # Calculate what should be encoded
    print("\n" + "="*80)
    print("ENCODING")
    print("="*80)
    encoded_sum = 0
    player_values = {}
    
    for pidx in range(1, 5):
        playable_pos = solver._find_playable_position(game, pidx)
        value = playable_pos if playable_pos is not None else 10
        player_values[pidx] = value
        print(f"Player {pidx}: value = {value}")
        encoded_sum = (encoded_sum + value) % solver.MODULUS
    
    print(f"\nEncoded sum: {encoded_sum}")
    
    # Find hint
    hint = solver._find_hint_with_value(game, hinter_idx, encoded_sum)
    
    if hint:
        if hint.action_type == ActionType.HINT_COLOR:
            color_idx = [Color.RED, Color.YELLOW, Color.GREEN,
                        Color.BLUE, Color.WHITE].index(hint.hint_color)
            hint_value = (hint.target_player * 5 + color_idx) % solver.MODULUS
            print(f"\nHint: COLOR {hint.hint_color.value} to Player {hint.target_player}")
            print(f"Hint value: ({hint.target_player} * 5 + {color_idx}) mod {solver.MODULUS} = {hint_value}")
        else:
            hint_value = (hint.target_player * 5 + (hint.hint_number + 4)) % solver.MODULUS
            print(f"\nHint: NUMBER {hint.hint_number} to Player {hint.target_player}")
            print(f"Hint value: ({hint.target_player} * 5 + {hint.hint_number + 4}) mod {solver.MODULUS} = {hint_value}")
        
        # Now test decoding for each player
        print("\n" + "="*80)
        print("DECODING")
        print("="*80)
        
        for receiver_idx in range(1, 5):
            print(f"\nPlayer {receiver_idx} decoding:")
            
            # Calculate visible sum
            visible_sum = 0
            for pidx in range(1, 5):
                if pidx == receiver_idx:
                    continue
                value = player_values[pidx]
                print(f"  Sees Player {pidx}: value = {value}")
                visible_sum = (visible_sum + value) % solver.MODULUS
            
            print(f"  Visible sum: {visible_sum}")
            
            my_value = (hint_value - visible_sum) % solver.MODULUS
            print(f"  My value: ({hint_value} - {visible_sum}) mod {solver.MODULUS} = {my_value}")
            print(f"  Expected: {player_values[receiver_idx]}")
            
            if my_value == player_values[receiver_idx]:
                print(f"  ✓ CORRECT!")
            else:
                print(f"  ✗ WRONG!")
    else:
        print("ERROR: Could not find hint!")

if __name__ == "__main__":
    test_encoding_math()
