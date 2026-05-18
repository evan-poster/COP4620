// operators.ml — showcase every operator and precedence
let a: int = 5;
let b: int = 3;
let c: int = 2;

// arithmetic precedence
print(a + b * c);       // 11, not 16
print(a - b / c);       // 4, not 1

// comparison chains
print(a < b);
print(a <= b);
print(a > b);
print(a >= b);
print(a == b);
print(a != b);

// logical operators
let p: bool = true;
let q: bool = false;
print(p && q);
print(p || q);
print(!q);

// unary operators
print(-a);              // -5

// boolean literals
let t: bool = true;
let f: bool = false;
print(t);
print(f);

// parentheses override
print((a + b) * c);     // 16
