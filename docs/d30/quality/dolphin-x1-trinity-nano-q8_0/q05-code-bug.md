The bug is that the function initializes `m` to 0, which means it will incorrectly return 0 if all numbers in the list are negative, since it will compare each number to 0 and only update `m` when it finds a strictly greater value.

So the issue is that `m` starts at 0 instead of the first element, causing it to fail to capture the actual
