The bug is that `m` is initialized to `0` instead of the list's first element (or `-inf`), so for a list of all-negative numbers the function returns `0` rather than the actual largest value.
