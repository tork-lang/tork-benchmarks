def run():
    total = 0
    for r in range(1, 11):
        nums = [0] * 50000
        strs = [""] * 50000
        recs = [None] * 50000
        x = float(r)
        for i in range(50000):
            x = (x * 1103515245.0 + 12345.0) % 2147483648.0
            xi = int(x)
            nums[i] = xi % 100000
            strs[i] = f"s{xi % 9973}"
            recs[i] = (xi % 1000, i + 1)
        nums.sort()
        strs.sort()
        recs.sort(key=lambda rec: rec[0])
        total += nums[0] + nums[49999] + len(strs[24999]) + recs[0][0] + recs[49999][0]
    return total
