import Packing
open Packing

-- The two densities differ, yet the tariff remains on a plateau.
example : price 120 130 < price 120 131 := by
  decide
