local M = {}

local repeated = {
    h = "哈",
    s = "啊",
}

local function translator(input, seg)
    if #input < 3 then
        return
    end

    -- 只认「同一个字母连打」：hhh → 哈哈哈，ssss → 啊啊啊啊。
    -- 不能写 `^([hs])%1+$`：Lua 的 `%1` 是反向引用，与 `+` 组合时匹配不到三个以上的
    -- 重复（实测 "ssss" / "hhh" 全为 nil，这就是连打 h/s 一直没反应的原因）。
    local first = input:sub(1, 1)
    local ch = repeated[first]
    if not ch then
        return
    end
    if not input:match("^" .. first .. "+$") then
        return
    end

    local text = string.rep(ch, #input)
    local cand = Candidate("repeated_char", seg.start, seg._end, text, "")
    cand.quality = 20000
    yield(cand)
end

M.func = translator

return M
