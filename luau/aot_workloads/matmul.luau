--!native
-- Dense 200x200 FP64 matrix multiply (cache-friendly i-k-j loop).
local function runMatmul(n: number): number
    local total = n * n
    local a = table.create(total, 0.0)
    local b = table.create(total, 0.0)
    local c = table.create(total, 0.0)
    for i = 0, n - 1 do
        local row = i * n
        for j = 0, n - 1 do
            local idx = row + j + 1
            a[idx] = ((i * 3 + j * 7) % 100) * 0.01
            b[idx] = ((i * 5 + j * 11) % 100) * 0.01
        end
    end
    for i = 0, n - 1 do
        local irow = i * n
        for k = 0, n - 1 do
            local aik = a[irow + k + 1]
            local krow = k * n
            for j = 0, n - 1 do
                local idx = irow + j + 1
                c[idx] = c[idx] + aik * b[krow + j + 1]
            end
        end
    end
    local diag = 0.0
    for i = 0, n - 1 do
        diag += c[i * n + i + 1]
    end
    return diag
end

return string.format("%.6f", runMatmul(200))
