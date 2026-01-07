# Hanabi Heuristic Solvers: Cooperative Game Strategy

A comprehensive study of heuristic-based strategies for Hanabi, demonstrating progression from basic rules to information-theoretic encoding through different solver implementations tested across various games.

**Key Achievement:** HatGuessingSolver reaches 23.61 average (96.5% of theoretical max) via information-theoretic encoding, while FinesseSolver achieves 20.48 average as best human-compatible strategy.

## Performance Results

![Score Distribution](data/score_distribution.png)

**Key Observations:**
- **HatGuessingSolver**: 22-24 range (information-theoretic encoding)
- **FinesseSolver**: 19-22 range (best human-compatible)
- **PlayerHintSolver**: 18-20 range (convention-based)
- **ConventionSolver**: 14-16 range (basic heuristics)

### Overall Performance Summary

| Solver | Avg | Max | Min | Elite (22-25)% | Implementation |
|--------|-----|-----|-----|----------------|----------------|
| **HatGuessing** | **23.61** | 25 | 20 | **94.5%** | Info-theoretic |
| **Finesse** | **20.48** | 23 | 3 | **39%** | Implicit signals |
| PlayerHint | 18.9 | 22 | 12 | 0.2% | Conventions |
| Convention | 14.8 | 20 | 3 | 0% | Basic |
| Base | 7.4 | 13 | 2 | 0% | Safe plays only |
| Random | 1.2 | 7 | 0 | 0% | Baseline |

*Elite games = scores 22-25 (out of maximum 25), representing near-perfect coordination and strategy execution*

## Quick Reference

- [Problem Overview](#problem-overview)
- [Game Rules](#game-rules)
- [Solver Strategies](#solver-strategies)
- [Performance](#performance-results)
- [Time Complexity](#time-complexity-analysis)
- [Key Findings](#conclusion)

## Problem Overview

**Objective:** Achieve elite scores (22-25) in 5-player Hanabi through coordinated play.

**Challenge:** Imperfect information + exponential search space (~10^40 states) + limited communication (hints only).

**Approach:** Systematic progression from basic heuristics to information-theoretic encoding.

## Game Rules

### 5-Player Setup
- **Deck:** 50 cards (5 colors × [1,1,1,2,2,3,3,4,4,5])
- **Resources:** 8 info tokens, 3 fuse tokens
- **Hand size:** 4 cards
- **Goal:** Build 5 stacks (1→5 per color), perfect = 25 points

### Actions
1. **Play** - Stack advances (+1 point) or lose fuse token
2. **Discard** - Gain info token
3. **Hint** - Spend token, reveal all cards of one color/number

### Constraints
- Players cannot see own cards
- Hints must be complete and truthful
- Pre-agreed conventions allowed
- No explicit intent communication

## Solver Strategies

### 1. Random Baseline Strategy
**Implementation:** [solver.py](solver.py) (RandomSolver class)

**Description:** Random valid actions (play/discard/hint).

**Pros:**
- Establishes performance floor
- No computational overhead

**Cons:**
- No strategic reasoning
- Average score: ~1.2
- High failure rate (fuse depletion)

### 2. Basic Heuristic Strategy
**Implementation:** [solver.py](solver.py) (BaseSolver class)

**Description:** 
- Play cards with complete knowledge (both color and number known)
- Discard oldest unhinted cards
- Give hints to next player for playable cards

**Key Insights:**
- Complete knowledge plays are safe (no fuse risk)
- Chop convention: oldest unhinted card = safe to discard
- Next-player focus enables immediate action

**Limitations:**
- No probability reasoning
- Slow progression (requires many hints)
- Average score: ~7.4

### 3. Convention-Based Strategy
**Implementation:** [solver.py](solver.py) (ConventionSolver class)

**Description:**
Advanced conventions for implicit communication:

**Play Conventions:**
- **First-card principle:** First card in hint = play NOW
- **Focus signal:** Card receiving unique/primary hint = important

**Save Conventions:**
- **Number hints = critical saves** (especially 5s)
- **Color hints = playable cards**
- **No hint = safe discard**

**Information Management:**
- Track all public information (visible cards, discards, plays)
- Deduce cards from negative information (wasn't hinted → can't be X)

**Performance:**
- Average score: ~14.8
- Moderate consistency
- Better than baseline but lacks advanced reasoning

### 4. PlayerHintSolver Strategy
**Implementation:** [player_hint_solver.py](player_hint_solver.py)

**Description:**
Sophisticated hint conventions with safety prioritization:

**Core Principles:**
1. **COLOR hints signal PLAY** (first card marked with primary *)
2. **NUMBER hints signal SAVE** (critical cards, especially 5s)
3. **Complete knowledge plays** (both color + number known)
4. **Inference deduction** (if 4 out of 5 color-X cards visible → deduce 5th)
5. **Probability plays** (late-game only, high threshold ~85%)

**Strategic Priorities:**
```
1. Play certain cards (complete knowledge)
2. Play inferred cards (deduction)
3. Play first-card from COLOR hints
4. Give play hints to next player
5. Save critical cards on next player's chop
6. Discard safely (chop or known useless)
7. Emergency actions (hint starvation)
```

**Strengths:**
- Consistent performance (~18.9 average)
- Clear conventions minimize misplays
- Conservative approach maximizes average score

**Limitations:**
- Cannot achieve 22+ scores
- Max observed: 22 (rare)
- Lacks aggressive optimization for peaks

### 5. FinesseSolver (~20.48 avg) - Best Human-Compatible
**Implementation:** [solver_finesse.py](solver_finesse.py)

**"The Finesse"** - hint "one-away" cards to trigger intermediate blind-plays.

**Example:** Hint Red-2 when stack=0 → player between sees finesse → blind-plays Red-1 from slot-0.

**Key Mechanisms:**
- Finesse detection (recognize when to blind-play)
- Finesse generation (create 2-for-1 hint opportunities)  
- Layered finesses (chain multiple blind-plays)

**Results:** 20.48 avg, 39% elite games (22+), most efficient human-playable strategy

### 6. PerfectHintSolver (~18.2 avg) - Aggressive Probability
**Implementation:** [perfect_hint_solver.py](perfect_hint_solver.py)

Advanced deduction + aggressive probability plays:
- Negative information tracking (not-hinted = constraints)
- Card age weighting (older cards more likely low numbers)
- Dynamic risk thresholds (64% mid-game → 44% endgame → 27% desperate)
- Multi-turn hint value calculation
- Information entropy optimization

**Tuning:** Accepts higher variance for peak performance attempts

### 7. HatGuessingSolver (~23.61 avg) - **Theoretical Maximum**
**Implementation:** [solver_hatguess.py](solver_hatguess.py)

**Information-theoretic encoding** - each hint carries multi-player information via modular arithmetic.

**Encoding Mechanism:**
```python
# Hinter encodes sum of all playable positions (mod 20)
encoded_value = sum(playable_positions_in_other_hands) % 20
# Select hint that produces this value
```

**Decoding Process:**
```python
# Each player solves: my_value = (hint_value - visible_sum) % 20
# Result: everyone knows their playable position from ONE hint
```

**Example:** 3 players with playable cards → 1 hint informs all 3 simultaneously

**Key Mechanisms:**
- Multi-priority tracking (play now/soon/save/discard)
- Conservative play (0.7+ confidence threshold)
- Always hint when available (prevent token waste)
- Enhanced card tracking + deduction
- Safe discard prioritization

**Results:** 23.61 avg, 94.5% elite games (22+), 28% perfect games (25/25), **near-theoretical maximum**

## Performance

**Performance Analysis:** See [performance_analysis.ipynb](performance_analysis.ipynb) for detailed benchmarks, statistical analysis, and visualizations

### Test Environment

**Configuration:**
- **Game Mode:** 5 players, standard rules
- **Sample Size:** 500 games per solver (primary), 3000 games (extended)
- **Seeds:** Controlled random seeds for reproducibility
- **Metrics Tracked:**
  - Final score (0-25)
  - Total discards
  - Total plays
  - Fuse tokens remaining
  - Information tokens used

**Test Configuration:** 5 players, 100-500 games per solver, controlled seeds

**Performance Analysis:** See [performance_analysis.ipynb](performance_analysis.ipynb) for detailed statistical analysis, benchmarks, and visualizations

**Code Complexity:**
- HatGuessingSolver: ~450 LOC (information-theoretic encoding + inference)
- FinesseSolver: ~650 LOC (implicit signal detection + generation)
- PerfectHintSolver: ~850 LOC (probability + multi-turn planning)
- PlayerHintSolver: ~690 LOC (conventions + limited probability)

## Time Complexity Analysis

### Per-Action Decision Complexity

| Solver | Time | Space | Decision Depth |
|--------|------|-------|----------------|
| Random | O(1) | O(1) | 0 levels |
| Base | O(n·h) | O(n·h) | 1 level (immediate state) |
| Convention | O(n²·p) | O(n·p) | 2 levels (current + next) |
| PlayerHint | O(n²·p·c) | O(n·p·c) | 3 levels (includes opponent modeling) |
| **Finesse** | **O(n²·p)** | **O(n·p)** | **4 levels (implicit signals)** |
| PerfectHint | O(n³·p·c) | O(n²·p·c) | 4-5 levels (recursive modeling) |
| **HatGuessing** | **O(n²·p)** | **O(n·p)** | **4 levels (encoding + inference)** |

*Where: n=hand size (4), p=players (5), c=hint combos (~10)*

## Recommendations

### For Different Player Profiles

#### 1. **Casual Players** (Learning the game)
**Recommended:** **ConventionSolver** strategies

**Rationale:**
- Simple, memorable conventions
- Moderate scoring (14-16 average)
- Clear cause-effect relationships
- Builds foundational skills

**Key Conventions to Learn:**
- First-card principle
- Chop discard rule
- Critical save (5s)

## Recommendations

### For Human Players

**Competitive Play:** FinesseSolver strategy
- 20.48 avg, 39% elite games (22+)
- Learn: finesse detection, blind-play recognition, 1-away hints
- Expected: 20-21 avg with practice

**Casual Play:** PlayerHintSolver or ConventionSolver
- Simple conventions (color=play, number=save)
- 15-19 avg range
- Lower learning curve

### For AI Researchers

**Baseline:** FinesseSolver (20.48 avg, best rule-based)

**Next Steps:**
- Deep RL (AlphaZero-style self-play)
- Monte Carlo Tree Search with information sets
- Hybrid: conventions + neural network fine-tuning

**Reference:** HatGuessingSolver demonstrates information-theoretic encoding achieves 23.61 avg (96.5% of theoretical max)

## Conclusion

Two major achievements:

### 1. FinesseSolver: Best Human-Compatible (20.48 avg)
- Implicit communication (2 plays/hint vs 1:1 normal)
- Systematic finesse detection + generation
- 39% elite games (22+), max 23
- **Best practical strategy**

### 2. HatGuessingSolver: Near-Theoretical Maximum (23.61 avg)
- Information-theoretic encoding (multi-player simultaneous communication)
- 94.5% elite games (22+), 28% perfect games (25/25)
- Min score 20 (no failures)
- **Validates theoretical approach**

**Beyond 20 Points:** Information-theoretic encoding required for consistent 23+ scores.
