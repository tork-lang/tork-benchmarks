--!native
-- Pure FP64 scalar Mandelbrot set (1000x1000, max 50 iterations).
local function mandelbrot(size: number): number
    local inside = 0
    local inv = 2.0 / size
    for y = 0, size - 1 do
        local ci = y * inv - 1.0
        for x = 0, size - 1 do
            local cr = x * inv - 1.5
            local zr = 0.0
            local zi = 0.0
            local escaped = false
            for _ = 1, 50 do
                local zr2 = zr * zr
                local zi2 = zi * zi
                if zr2 + zi2 > 4.0 then
                    escaped = true
                    break
                end
                zi = 2.0 * zr * zi + ci
                zr = zr2 - zi2 + cr
            end
            if not escaped then
                inside += 1
            end
        end
    end
    return inside
end

return mandelbrot(1000)
