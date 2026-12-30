import Gutenberg
open Packing Gutenberg

-- Ignoring order size would reject 115 books when the budget allows all nine boxes.
example : price 115 179 ≤ 1530 ↔ boxes 115 179 ≤ 8 := by
  decide
