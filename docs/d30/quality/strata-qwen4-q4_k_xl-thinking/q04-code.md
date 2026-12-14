```python
def is_palindrome(s: str) -> bool:
    chars = [ch.lower() for ch in s if ch.isalnum()]
    return chars == chars[::-1]
```
