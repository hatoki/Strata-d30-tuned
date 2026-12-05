The bug is that it initializes `m` to 0, so it incorrectly returns 0 for lists containing only negative numbers (and can also miss the correct maximum if all values are negative).
