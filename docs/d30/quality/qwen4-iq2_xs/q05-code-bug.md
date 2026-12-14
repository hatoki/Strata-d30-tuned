The bug is that `m` is initialized to `0` instead of the first element of the list (`xs[0]`), so the function will return `0` if all numbers in the list are negative.
