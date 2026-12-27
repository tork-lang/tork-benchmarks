def run():
    n = 200
    total = n * n
    a = [0.0] * total
    b = [0.0] * total
    c = [0.0] * total
    for i in range(n):
        row = i * n
        for j in range(n):
            idx = row + j
            a[idx] = ((i * 3 + j * 7) % 100) * 0.01
            b[idx] = ((i * 5 + j * 11) % 100) * 0.01
    for i in range(n):
        irow = i * n
        for k in range(n):
            aik = a[irow + k]
            krow = k * n
            for j in range(n):
                c[irow + j] += aik * b[krow + j]
    diag = 0.0
    for i in range(n):
        diag += c[i * n + i]
    return "%.6f" % diag
