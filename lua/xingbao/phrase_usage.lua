-- Universal package: run the existing recorder only on Windows.
-- Lua's native path separator is backslash on Windows and slash on iOS.
-- Unknown hosts stay disabled; no notifier, files, or learning counters.
if not (package and type(package.config) == "string"
        and package.config:sub(1, 1) == "\\") then
    return {
        init = function() end,
        func = function() return 2 end,
        fini = function() end,
    }
end

-- Windows usage events only. Never count or automatically create phrases.
--
-- 2026-12-17 功能一：动态词上屏满 3 次，静默登记到 new_phrase_pending.tsv。
--   ① 只统计「已存在于 dynamic_phrases.txt」的 (词, 码)，静态词不进清单；
--   ② 计数口径 = phrase_usage.tsv 里同 (词, 码) 的累计行数（跨重启继承历史）；
--   ③ 达阈值后再排除：已进 xingbao.cizu.dict.yaml 的、清单里已有的；
--   ④ 全程静默：不弹提示、不显示候选、不改 cizu、不打断输入。
local M = {}

local PENDING_THRESHOLD = 3
local PENDING_FILE = "new_phrase_pending.tsv"
local PENDING_HEADER = "# 词\t码\t次数\n"
local CIZU_FILE = "xingbao.cizu.dict.yaml"

-- 本进程内的计数缓存：同一 (词, 码) 每上屏一次 +1，避免每次按键重读整份 TSV。
local counts = { path = nil, map = nil }

local function is_multi_cjk(text)
    if type(text) ~= "string" then return false end
    local n = 0
    for _, cp in utf8.codes(text) do
        if not ((cp >= 0x3400 and cp <= 0x9fff) or (cp >= 0xf900 and cp <= 0xfaff)
            or (cp >= 0x20000 and cp <= 0x3134f)) then return false end
        n = n + 1
    end
    return n >= 2
end

local function dir_of(path)
    return (tostring(path or ""):match("^(.*)[/\\][^/\\]*$")) or "."
end

local function split_line(line)
    local text, rest = line:match("^(.-)\t(.*)$")
    if not text or not rest then return nil end
    local code = rest:match("^([^\t]*)")
    if not code or code == "" then return nil end
    return text, code
end

-- phrase_usage.tsv 是三列：时间\t词\t码（时间列不能当成词，别用 split_line）。
local function usage_pair(line)
    local text, code = line:match("^[^\t]*\t(.-)\t([^\t]+)$")
    if not text or text == "" or not code or code == "" then return nil end
    return text, code
end

local function load_counts(path)
    local map = {}
    local file = io.open(path, "r")
    if not file then return map end
    for line in file:lines() do
        if line ~= "" and not line:match("^%s*#") then
            local text, code = usage_pair(line)
            if text then
                local key = text .. "\t" .. code
                map[key] = (map[key] or 0) + 1
            end
        end
    end
    file:close()
    return map
end

-- 首次记录前先把历史读进来（此时本次上屏还没写入，不会重复计）。
local function ensure_loaded(path)
    if counts.path ~= path or not counts.map then
        counts.path = path
        counts.map = load_counts(path)
    end
end

local function bump_count(text, code)
    local key = text .. "\t" .. code
    counts.map[key] = (counts.map[key] or 0) + 1
    return counts.map[key]
end

local function count_in_file(path, text, code)
    local n = 0
    local file = io.open(path, "r")
    if not file then return 0 end
    for line in file:lines() do
        if line ~= "" and not line:match("^%s*#") then
            local t, c = usage_pair(line)
            if t == text and c == code then n = n + 1 end
        end
    end
    file:close()
    return n
end

local function has_pair(path, text, code)
    local file = io.open(path, "r")
    if not file then return false end
    local found = false
    for line in file:lines() do
        if not found and line ~= "" and not line:match("^%s*#") then
            local t, c = split_line(line)
            if t == text and c == code then found = true end
        end
    end
    file:close()
    return found
end

-- cizu 是「词<TAB>码...」的制表符表，同名即视为已收录。
local function in_cizu(path, text)
    local file = io.open(path, "r")
    if not file then return false end
    local prefix = text .. "\t"
    local found = false
    for line in file:lines() do
        if not found and line:sub(1, #prefix) == prefix then found = true end
    end
    file:close()
    return found
end

local function append_pending(path, text, code, n)
    local probe = io.open(path, "r")
    local exists = probe ~= nil
    if probe then probe:close() end
    local file = io.open(path, "a")
    if not file then return false end
    if not exists then file:write(PENDING_HEADER) end
    file:write(text, "\t", code, "\t", tostring(n), "\n")
    file:close()
    return true
end

-- 只有动态词会被登记；静态词、已进 cizu 的词、清单里已有的组合一律跳过。
local function register_pending(text, code, env)
    local ok_core, core = pcall(function() return require("xingbao.dynamic_phrase").core end)
    if not ok_core or not core then return false end

    local dir = dir_of(env.usage_path)
    local store = core.store_path(core.default_filename)
    local dynamic = false
    local ok_lookup, entries = pcall(core.lookup, code, store)
    if ok_lookup and entries then
        for _, entry in ipairs(entries) do
            if entry.text == text then dynamic = true; break end
        end
    end
    if not dynamic then return false end

    if in_cizu(dir .. "/" .. CIZU_FILE, text) then return false end

    local pending_path = dir .. "/" .. PENDING_FILE
    if has_pair(pending_path, text, code) then return false end

    local n = count_in_file(env.usage_path, text, code)
    if n < PENDING_THRESHOLD then return false end

    return append_pending(pending_path, text, code, n)
end

local function record(ctx, env)
    local text = ctx:get_commit_text()
    local code = (ctx.input or ""):gsub("%s+", "")
    if not is_multi_cjk(text) or #code < 2 or not code:match("^[a-z;']+$") then return end

    -- 读历史必须发生在写本行之前，否则本次上屏会被重复计一次。
    ensure_loaded(env.usage_path)

    local probe = io.open(env.usage_path, "r")
    local exists = probe ~= nil
    if probe then probe:close() end
    local file = io.open(env.usage_path, "a")
    if not file then return end
    if not exists then file:write("# time\ttext\tcode\n") end
    file:write(os.date("%Y-%m-%d %H:%M:%S"), "\t", text, "\t", code, "\n")
    file:close()

    local n = bump_count(text, code)
    if n < PENDING_THRESHOLD then return end
    pcall(register_pending, text, code, env)
end

function M.init(env)
    local dir = rime_api.get_user_data_dir():gsub("[/\\]+$", "")
    env.usage_path = dir .. "/" .. (env.engine.schema.config:get_string("phrase_usage/file") or "phrase_usage.tsv")
    env.commit_connection = env.engine.context.commit_notifier:connect(function(ctx)
        pcall(record, ctx, env)
    end)
end
function M.func() return 2 end
function M.fini(env)
    if env.commit_connection then env.commit_connection:disconnect(); env.commit_connection = nil end
end
M._test = {is_multi_cjk = is_multi_cjk, register_pending = register_pending, load_counts = load_counts}
M.record = record -- Explicit saves bypass Context's commit notifier.
return M
