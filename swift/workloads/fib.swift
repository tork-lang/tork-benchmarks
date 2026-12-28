func fib(_ n: Double) -> Double {
    if n < 2 { return n }
    return fib(n - 1) + fib(n - 2)
}

func benchRun() -> String {
    return String(Int(fib(33)))
}
