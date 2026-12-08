```python
def is_palindrome(s: str) -> bool:
    filtered = [char.lower() for char in s if char.isalnum()]
    return filtered == filtered[::-1]
```
