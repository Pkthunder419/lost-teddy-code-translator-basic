def Score(x: int, y: int, boost: bool) -> int:
    n: int = x + y * 2
    if boost and x >= 5:
        n = n + 3
    else:
        n = n - 2
    return n
