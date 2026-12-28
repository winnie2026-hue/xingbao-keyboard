-- repeated_char_stream.lua
-- 「长按流水上屏」处理器：与 repeated_char.lua 共用同一套键位表。
--
-- 行为（同键一直按下去 = 长按）：
--   · 恰好 3 个字仍出候选（hhh → 哈哈哈），这里不接管；
--   · 到 4 个字起，若这一长度的同字母码没有真词，就把当前整串直接上屏并清空，
--     继续按就继续出（一直上屏「哈」）；
--   · 若这一长度被真词占用（如 hhhh=嗨嗨、jjjj=出处/斤斤计较、dddd=豆豆），
--     本处理器放行，让真词照常出现在候选里，流式从下一个空长度开始（哈 → 5 连起）。
local base = require("xingbao.repeated_char")

local kNoop, kAccepted = 2, 1

local direct = base.direct
local prefixed = base.prefixed
local blocked = base.blocked

local M = {}

function M.func(key, env)
    local repr = key:repr()
    if #repr ~= 1 then
        return kNoop
    end

    local ctx = env.engine.context
    if not ctx:is_composing() then
        return kNoop
    end

    local input = ctx.input
    if input == "" or input:sub(-1) ~= repr then
        return kNoop
    end

    local ch, chars_new
    if direct[repr] and input:match("^" .. repr .. "+$") then
        -- 直接层：按键数 = 字数
        local n = #input + 1
        if n < 4 then
            return kNoop
        end
        if blocked[repr] and blocked[repr][n] then
            return kNoop
        end
        ch, chars_new = direct[repr], n
    elseif prefixed[repr] and input:match("^x" .. repr .. "+$") then
        -- x 层：x 不计字数，3 个字（4 键）仍走候选，4 个字（5 键）起流水上屏
        local n = #input + 1
        if n < 5 then
            return kNoop
        end
        ch, chars_new = prefixed[repr], n - 1
    else
        return kNoop
    end

    env.engine:commit_text(string.rep(ch, chars_new))
    ctx:clear()
    return kAccepted
end

return M
