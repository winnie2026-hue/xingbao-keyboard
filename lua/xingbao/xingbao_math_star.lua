-- 只在“=”公式模式接管四则运算符；普通输入完全放行。
local kAccepted = 1
local kNoop = 2

local M = {}

local direct = {
    ["+"] = "+", ["plus"] = "+", ["KP_Add"] = "+",
    ["-"] = "-", ["minus"] = "-", ["KP_Subtract"] = "-",
    ["/"] = "/", ["slash"] = "/", ["divide"] = "/", ["KP_Divide"] = "/",
    ["÷"] = "/", ["／"] = "/", ["∕"] = "/",
    ["*"] = "*", ["asterisk"] = "*", ["multiply"] = "*", ["KP_Multiply"] = "*",
    ["×"] = "*", ["✕"] = "*", ["✖"] = "*", ["＊"] = "*",
    ["%"] = "%", ["percent"] = "%", ["KP_Percent"] = "%", ["％"] = "%",
    ["Shift+8"] = "*", ["Shift+5"] = "%",
}

local ascii_codes = {
    [43] = "+", [45] = "-", [47] = "/", [42] = "*", [37] = "%",
}

local function operator_for_key(key)
    local ch = tostring(key:repr() or "")
    local op = direct[ch]
    if op then return op, ch end

    local name = string.lower(ch):gsub("%s+", "")
    if name == "shift+8" or name == "shift+kp_8"
        or string.find(name, "asterisk", 1, true)
        or string.find(name, "multiply", 1, true) then
        return "*", ch
    end
    if name == "shift+5" or name == "shift+kp_5"
        or string.find(name, "percent", 1, true) then
        return "%", ch
    end
    if name == "kp_add" or name == "plus" then return "+", ch end
    if name == "kp_subtract" or name == "minus" then return "-", ch end
    if name == "kp_divide" or name == "divide" or name == "slash" then return "/", ch end
    if name == "x" then return "*", ch end

    -- 某些手机版本把字符动作报告成 Shift+数字，而不是符号本身。
    if key:shift() then
        if key.keycode == 56 or key.keycode == string.byte("8") then return "*", ch end
        if key.keycode == 53 or key.keycode == string.byte("5") then return "%", ch end
    end
    return ascii_codes[key.keycode], ch
end

function M.func(key, env)
    if key:release() then return kNoop end

    local op, repr = operator_for_key(key)
    if not op then return kNoop end

    local ctx = env.engine.context
    local input = ctx.input
    if input == "" or string.sub(input, 1, 1) ~= "=" then
        return kNoop
    end

    -- 字母 x 只有在数字或右括号之后才作为乘号，避免影响普通输入。
    if string.lower(repr) == "x" then
        local previous = string.sub(input, -1)
        if not string.match(previous, "[%d%)]") then return kNoop end
    end

    ctx:push_input(op)
    return kAccepted
end

return M
