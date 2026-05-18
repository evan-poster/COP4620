// factorial.ml — recursive factorial
fun fact(n: int): int {
  if (n <= 1) return 1;
  return n * fact(n - 1);
}

print(fact(5));  // 120
print(fact(7));  // 5040
