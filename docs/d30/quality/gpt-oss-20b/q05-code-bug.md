The bug is that `m` is initialized to 0, so if the list contains only negative values the function will incorrectly return 0 instead of the actual maximum.
