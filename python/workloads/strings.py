def run():
    total = 0
    for r in range(1, 41):
        parts = [f"item{i}:{i * r}" for i in range(1, 20001)]
        s = ",".join(parts)
        total += len(s)
        f = [f"{i}-x-{i / 3.0:.2f}" for i in range(1, 5001)]
        total += len("".join(f))
        acc = ""
        for i in range(1, 2001):
            acc += chr(65 + (i % 26))
        total += len(acc) + len(acc.upper())
    return total
