import Gutenberg
open Packing Gutenberg

-- Strictly fewer than eight misses the accepted point with exactly eight boxes.
example : price 139 142 ≤ 1530 ↔ (139 ≤ 115 ∨ (139 ≤ 139 ∧ boxes 139 142 < 8)) := by
  decide
