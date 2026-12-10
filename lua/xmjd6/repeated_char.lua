local M = {}

local repeated = {
    h = "哈",
    s = "啊",
}

local function translator(input, seg)
    if #input < 3 or not input:match("^([hs])%1+$") then
        return
    end

    local text = string.rep(repeated[input:sub(1, 1)], #input)
    local cand = Candidate("repeated_char", seg.start, seg._end, text, "")
    cand.quality = 20000
    yield(cand)
end

M.func = translator

return M
