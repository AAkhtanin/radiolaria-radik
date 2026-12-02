(module
  (func (export "transform") (param i32) (result i32)
    (local i32)
    local.get 0
    i32.const 1
    i32.sub
    local.tee 1
    i32.const 4095
    i32.gt_u
    if (result i32)
      i32.const 0
    else
      local.get 1
      local.get 1
      i32.const 6
      i32.shr_u
      i32.and
      i32.const 63
      i32.and
      local.tee 1
      i32.eqz
      if (result i32)
        i32.const 0
      else
        local.get 1
        i32.ctz
        i32.const 1
        i32.add
      end
    end
  )
)