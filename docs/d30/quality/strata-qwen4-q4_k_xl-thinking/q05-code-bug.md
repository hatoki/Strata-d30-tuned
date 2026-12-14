**Bug:** The accumulator `m` is initialized to `0` instead of to the first element of the list (or `-inf`), so when every element is negative the function returns `0` rather than the actual largest value.

**Fix:**

```python
def biggest(xs):
    m = xs[0]          # or float('-inf')
    for x in xs:
        if x > m:
            m = x
    return m
```
