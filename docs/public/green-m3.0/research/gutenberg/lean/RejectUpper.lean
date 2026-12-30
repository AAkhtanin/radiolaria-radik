import Gutenberg
open Packing Gutenberg

-- At 153400 cents, a 140-book order can pass despite failing the stated rule.
example : price 140 130 * 100 ≤ 153400 ↔ Rule 140 130 := by
  decide
