The bug is that it initializes `m` to 0, so lists containing only negative numbers return 0 instead of the actual largest (negative) value.
