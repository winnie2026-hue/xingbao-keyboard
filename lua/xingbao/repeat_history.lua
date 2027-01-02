-- repeat_history.lua
-- Cross-context repeat-history candidates backed by the global commit history
-- maintained by dynamic_phrase.lua.

local M = {}

-- 长按连打 processor 仍使用单键 a（键码比较要求单字符）；历史候选菜单的触发码
-- 另由 menu_input 决定，默认 =a，避免单按 a 被高权重历史候选遮盖原生候选。
local DEFAULT_INPUT = "a"
local DEFAULT_MENU_INPUT = "=a"
local DEFAULT_SIZE = 3

local function get_config_string(env, key, default)
    local config = env and env.engine and env.engine.schema and env.engine.schema.config
    if config and config.get_string then
        local ok, value = pcall(function() return config:get_string(key) end)
        if ok and type(value) == "string" and value ~= "" then
            return value
        end
    end
    return default
end

local function get_config_int(env, key, default)
    local config = env and env.engine and env.engine.schema and env.engine.schema.config
    if config and config.get_int then
        local ok, value = pcall(function() return config:get_int(key) end)
        if ok and type(value) == "number" and value > 0 then
            return math.floor(value)
        end
    end
    return default
end

local function history()
    local state = _G.__dynamic_phrase_state or {}
    local source = state.commit_history
    if type(source) == "table" then
        return source
    end
    if type(state.last_commit_text) == "string" and state.last_commit_text ~= "" then
        return { state.last_commit_text }
    end
    return {}
end

local function make_candidate(seg, text, comment, quality)
    local cand = Candidate("repeat_history", seg and seg.start or 0, seg and seg._end or #text, text, comment or "")
    cand.quality = quality or 10000
    return cand
end

local function translator(input, seg, env)
    local context = env and env.engine and env.engine.context
    if context and context:get_option("ascii_mode") then
        return
    end
    -- 历史菜单入口读 repeat_history/menu_input（默认 =a）；把该配置配回 "a"
    -- 即可恢复旧的「单按 a 出历史」行为。长按连打由下方 processor 负责，仍读
    -- repeat_history/input（单键 a，键码比较要求单字符），两者解耦。
    local trigger = get_config_string(env, "repeat_history/menu_input", DEFAULT_MENU_INPUT)
    if input ~= trigger then
        return
    end

    local size = get_config_int(env, "repeat_history/size", DEFAULT_SIZE)
    local items = history()
    local yielded = 0
    local seen = {}
    for i = #items, 1, -1 do
        local text = tostring(items[i] or "")
        if text ~= "" and not seen[text] then
            yielded = yielded + 1
            seen[text] = true
            yield(make_candidate(seg, text, "历史" .. yielded, 10000 - yielded))
            if yielded >= size then
                return
            end
        end
    end
end

-- Windows auto-repeat sends repeated key-downs followed by one key-up.
-- A genuine tap releases a before another press, so aa/aaa remain ordinary codes.
local function processor(key, env)
    if not package.config or package.config:sub(1, 1) ~= "\\" then return 2 end
    local ctx = env and env.engine and env.engine.context
    if not ctx then return 2 end
    local trigger = get_config_string(env, "repeat_history/input", DEFAULT_INPUT)
    if #trigger ~= 1 or key.keycode ~= string.byte(trigger)
        or key:shift() or key:ctrl() or key:alt() or key:super()
        or ctx:get_option("ascii_mode") then
        if not key:release() then env.repeat_hold = nil end
        return 2
    end
    if key:release() then
        env.repeat_hold = nil
        return 2
    end
    local input = ctx.input or ""
    local now = os.time()
    local held = env.repeat_hold
    -- Fail closed if the last event is stale (e.g. focus lost while held).
    if held and (now < held.time or now - held.time > 2) then
        held = nil
        env.repeat_hold = nil
    end
    if held and ((not held.active and input == trigger) or (held.active and input == "")) then
        held.active = true
        held.time = now
        -- Clear the pending a menu only after a real repeated key-down.
        if input ~= "" then ctx:clear() end
        env.engine:commit_text(held.text)
        return 1
    end
    env.repeat_hold = nil
    if input == "" then
        local items = history()
        local last = items[#items]
        if type(last) == "string" and last ~= "" then env.repeat_hold = {text=last, time=now, active=false} end
    end
    return 2
end

function M.func(first, second, third)
    if type(first) == "string" then return translator(first, second, third) end
    return processor(first, second)
end


return M
