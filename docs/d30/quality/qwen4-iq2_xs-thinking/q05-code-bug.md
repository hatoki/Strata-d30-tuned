**The bug:** `m` is initialized to `0` instead of to the first element of the list, so if every element is negative the function wrongly returns `0` (a value not in the list) rather than the largest element.

**Fix:**

```python
def biggest(xs):
    m = xs[0]
    for x in xs:
        if x > m:
            m = x
    return m
```

(Equivalently, you could use `m = float('-inf')`, or just use the built-in `max(xs)`.)
