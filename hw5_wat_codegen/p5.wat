(module
  ;; print(i32) is supplied by the host (JS, wasmtime, etc.)
  (import "env" "print" (func $print (param i32)))
  (global $x (mut i32) (i32.const 0))
  (func $main (export "main")
    ;; minilang code starts here
    i32.const 0           ;; stack: [0]
    global.set $x         ;; stack: []             (pops 0, stores in $x)

    i32.const 5           ;; stack: [5]
    i32.const 3           ;; stack: [5, 3]
    i32.gt_s              ;; stack: [1]            (5 > 3 is true)
    if                    ;; stack: []             (pops the 1, picks then-arm)
      i32.const 100       ;; stack: [100]
      global.set $x       ;; stack: []             (stores 100 in $x)
    else                  ;; stack: []             (skipped this time)
      i32.const 200       ;; stack: [200]          (would run if cond were false)
      global.set $x       ;; stack: []             (stores 200 in $x)
    end                   ;; stack: []             (both arms left the stack empty)

    global.get $x         ;; stack: [100]
    call $print           ;; stack: []             (pops 100, prints "100")
  )
  (start $main)
)