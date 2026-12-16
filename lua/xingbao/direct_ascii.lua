-- 空码数字直接上屏。标点统一交给 punctuator，避免中文标点被功能键抢占。
local kAccepted = 1
local kNoop = 2

local function digits_enabled(env)
    local enabled = env.engine.schema.config:get_bool("direct_ascii/digits")
    return enabled ~= false
end

local function processor(key, env)
    if key:release() or key:ctrl() or key:alt() or key:super() or key:shift() then
        return kNoop
    end

    local context = env.engine.context
    local keycode = key.keycode
    if keycode < 0x30 or keycode > 0x39 then
        return kNoop
    end
    if context.input ~= "" or context:get_option("ascii_mode") or not digits_enabled(env) then
        return kNoop
    end

    env.engine:commit_text(string.char(keycode))
    return kAccepted
end

return { func = processor }
