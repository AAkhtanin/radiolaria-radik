;; Green M3.0 Preview 1, Mac edition. GNU AGPL version 3.
;; Equivalent source reconstructed 30 December 2026 from the distributed module.
;; The original WebAssembly bytes have not changed.
(module
  (func (export "transform") (param i32) (result i32)
    (local i32)
    ;; Apply the original i32 arithmetic and unsigned division.
    local.get 0
    i32.const 2
    i32.mul
    i32.const 50
    i32.add
    i32.const 100
    i32.div_u
    local.set 1
    ;; Apply the two fee bounds and then the gross amount bound.
    local.get 1
    i32.const 10
    i32.lt_u
    if
      i32.const 10
      local.set 1
    end
    local.get 1
    i32.const 50
    i32.gt_u
    if
      i32.const 50
      local.set 1
    end
    local.get 1
    local.get 0
    i32.gt_u
    if
      local.get 0
      local.set 1
    end
    local.get 1))
