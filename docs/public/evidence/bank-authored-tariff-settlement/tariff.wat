(module
  (func (export "transform") (param i32) (result i32) (local i32)
    local.get 0
    i32.const 2
    i32.mul
    i32.const 50
    i32.add
    i32.const 100
    i32.div_u
    local.set 1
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
    local.get 1
  )
)