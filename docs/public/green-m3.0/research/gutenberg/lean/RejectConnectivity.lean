import Connectivity
open Connectivity

-- In the two-row diagonal, 00 and 11 agree on the common fields but have no path.
example : linkedDiagonal = true := by
  decide
