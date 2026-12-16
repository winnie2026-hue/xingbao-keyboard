-- xingbao_topup_processor.lua
-- 经典顶功处理器：输入码后按下一个键，若新输入无候选则把前面的首选上屏（顶出）。
--
-- ★ 追顶总开关 topup/enabled（由 xingbao.custom.yaml 提供；本键的默认值
--   **故意不写进 xingbao.schema.yaml**，否则 custom 里注释掉会回落到默认值而关不掉）：
--     写 true        → 开启追顶（本处理器生效）
--     写 false       → 关闭
--     注释掉 / 缺省  → 关闭（config:get_bool 拿不到 true）
--   关闭后本处理器整体空转（一律 kNoop，不吞任何按键）。
--   另一个强制关闭条件：translator/enable_sentence == true（流式输入）。
--
-- 本文件同时导出空的 protected_codes 给 auto_fallback 使用。
local M = {}

function M.load()
    return {}
end

-- ════════════════════════════════════════════════════════════════
-- 以下为顶功 processor（原 xingbao_topup_processor.lua 主体，2026-09-14 合并）：
--   当前没有独立保护词库；auto_fallback 仍通过同一接口取得空表。
-- ════════════════════════════════════════════════════════════════

-- 顶功处理器
local protected_codes = M
local candidate_order_ok, candidate_order_mod = pcall(require, "xingbao.candidate_order")
local candidate_order_core = candidate_order_ok and candidate_order_mod and candidate_order_mod.core or nil

local function string2set(str)
    local t = {}
    if type(str) ~= "string" then return t end
    for i = 1, #str do
        t[str:sub(i,i)] = true
    end
    return t
end

local function topup(env)
    local ctx = env.engine.context
    if ctx:get_selected_candidate() then
        ctx:commit()
    elseif env.auto_clear then
        ctx:clear()
    end
end

local kNoop = 2

local function processor(key_event, env)
    -- 追顶总开关：topup/enabled 未显式写 true（含被注释掉）→ 整体空转
    if not env.topup_master then
        return kNoop
    end

    if env.enable_sentence then
        return kNoop
    end

    if key_event:release() or key_event:ctrl() or key_event:alt() then
        return kNoop
    end

    local ch = key_event.keycode
    if ch < 0x20 or ch >= 0x7f then
        return kNoop
    end

    local context = env.engine.context
    local input = context.input
    if not input then return kNoop end

    -- 功能引导符开头的输入（=计算器/工具、\转字体、&Unicode）不参与顶功，
    -- 否则 =uuid、=floor(2) 这类字母输入会在第4码被强制上屏截断
    local lead = input:sub(1, 1)
    if lead == "=" or lead == "\\" or lead == "&" then
        return kNoop
    end

    local key = string.char(ch)
    if not env.alphabet[key] then
        return kNoop
    end

    local next_code = input .. key
    if env.protected_codes[next_code] then
        return kNoop
    end
    if candidate_order_ok and candidate_order_core
        and candidate_order_core.is_enabled(env)
        and candidate_order_core.has_code_prefix
        and candidate_order_core.has_code_prefix(next_code) then
        return kNoop
    end

    local first = #input > 0 and input:sub(1, 1) or key
    if env.topup_command and env.topup_set[first] then
        return kNoop
    end

    local input_len = utf8.len(input) or 0
    local prev = #input > 0 and input:sub(-1) or ""
    local is_topup = env.topup_set[key]
    local is_prev_topup = env.topup_set[prev]

    local min_len = context:get_option('danzi_mode')
        and env.topup_min_danzi
        or env.topup_min

    if is_prev_topup and not is_topup then
        topup(env)
    elseif not is_prev_topup and not is_topup and input_len >= min_len then
        topup(env)
    elseif input_len >= env.topup_max then
        topup(env)
    end

    return kNoop
end

local function init(env)
    local config = env.engine.schema.config
    -- 追顶总开关：只有显式写 true 才开启；注释掉/缺省 → 拿不到 true → 关闭。
    env.topup_master = config:get_bool("topup/enabled") == true
    env.enable_sentence = config:get_bool("translator/enable_sentence") or false
    env.topup_set = string2set(config:get_string("topup/topup_with") or "")
    env.alphabet = string2set(config:get_string("speller/alphabet") or "abcdefghijklmnopqrstuvwxyz")
    env.topup_min = math.max(1, config:get_int("topup/min_length") or 4)
    env.topup_min_danzi = math.max(1, config:get_int("topup/min_length_danzi") or env.topup_min)
    env.topup_max = math.max(env.topup_min, config:get_int("topup/max_length") or 6)
    env.auto_clear = config:get_bool("topup/auto_clear")
    env.topup_command = config:get_bool("topup/topup_command")
    env.protected_codes = protected_codes.load()
end

local function fini(env)
    env.topup_master = nil
    env.enable_sentence = nil
    env.topup_set = nil
    env.alphabet = nil
    env.protected_codes = nil
end

return { init = init, func = processor, fini = fini,
    protected_codes = M }  -- [0914] 暴露给 auto_fallback（require(...).protected_codes）
