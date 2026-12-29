-- repeated_char_stream.lua
-- 「同键连打流水上屏」处理器：与 repeated_char.lua 共用同一套键位表。
--
-- 两档规则（见《词库维护规则.md》「同键连打拟声规则」）：
--   · 恰好 3 个字仍出三字候选（hhh → 哈哈哈），本处理器不接管；
--   · 4 个字起，若该长度的同字母码被真词占用（如 eeee=收拾收拾、hhhh=嗨嗨），
--     本处理器放行让位，真词照常出现在候选里；
--   · 越过被占用长度、到达第一个空长度时，先把当前整串一次性上屏（补齐已按的键，
--     例如 e 键第 5 下上屏 5 个「是」）并清空；
--   · 随后进入连发状态：只要还按住同一个键（Windows 长按会持续发送重复 keydown），
--     每收到一个同键按下事件就逐字上屏一个字，形成「按住一直出、松手即停」的流水，
--     不再像旧版那样每 5 个事件才蹦一串；快速连点时每次松手都会结束本次连发，
--     下一轮重新从三字候选开始。
--
-- 停止连发（清空 env.stream_hold）：松键 keyup、改按其他键、带 Ctrl/Alt/Shift/Win
-- 修饰键、进入英文 ascii_mode、或超过 2 秒没有新事件（焦点丢失兜底，写法借鉴
-- repeat_history.lua）。任何 keyup 都直接放行且绝不提交，避免松手瞬间把尚未到长度
-- 的编码误上屏。
--
-- 不依赖 key:repeat()：长按重复事件与普通按下走同一入口，靠 env.stream_hold 状态保持。
local base = require("xingbao.repeated_char")

local kNoop, kAccepted = 2, 1

local direct = base.direct
local prefixed = base.prefixed
local blocked = base.blocked

local HOLD_TIMEOUT = 2 -- 秒；持续长按时每个事件都会刷新时间，不会误杀

local M = {}

function M.func(key, env)
    local repr = key:repr()

    -- 松键：结束连发；keyup 一律不提交，防止松手瞬间误上屏
    if key:release() then
        env.stream_hold = nil
        return kNoop
    end

    -- 修饰键组合（Ctrl+e 等）不接管，结束连发并放行给快捷键
    if key:ctrl() or key:alt() or key:shift() or key:super() then
        env.stream_hold = nil
        return kNoop
    end

    -- 功能键 / 空格 / 回车 / 退格 / 方向键等（repr 不是单个字母）：结束连发
    if #repr ~= 1 then
        env.stream_hold = nil
        return kNoop
    end

    local ctx = env.engine.context

    -- 英文模式不接管（ascii_composer 直接上屏字母），并清掉可能残留的连发状态
    if ctx:get_option("ascii_mode") then
        env.stream_hold = nil
        return kNoop
    end

    -- 已进入连发状态：同键的后续事件（含长按自动重复）逐字上屏一个
    local hold = env.stream_hold
    if hold then
        local now = os.time()
        if now < hold.time or now - hold.time > HOLD_TIMEOUT then
            -- 状态过期（如按住时焦点切走且没收到 keyup），fail-closed 清掉
            env.stream_hold = nil
        elseif repr == hold.key then
            hold.time = now
            env.engine:commit_text(hold.ch)
            if (ctx.input or "") ~= "" then
                ctx:clear()
            end
            return kAccepted
        else
            -- 改按其他字母键：结束连发，落到下面的常规累积逻辑
            env.stream_hold = nil
        end
    end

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

    -- 越过让位长度的第一个空长度：先补齐当前整串（不丢已按的字），再进入逐字连发
    env.engine:commit_text(string.rep(ch, chars_new))
    ctx:clear()
    env.stream_hold = { key = repr, ch = ch, time = os.time() }
    return kAccepted
end

return M
