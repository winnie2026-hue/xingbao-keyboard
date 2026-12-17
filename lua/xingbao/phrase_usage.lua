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
local M = {}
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
local function record(ctx, env)
    local text = ctx:get_commit_text()
    local code = (ctx.input or ""):gsub("%s+", "")
    if not is_multi_cjk(text) or #code < 2 or not code:match("^[a-z;']+$") then return end
    local probe = io.open(env.usage_path, "r")
    local exists = probe ~= nil
    if probe then probe:close() end
    local file = io.open(env.usage_path, "a")
    if not file then return end
    if not exists then file:write("# time\ttext\tcode\n") end
    file:write(os.date("%Y-%m-%d %H:%M:%S"), "\t", text, "\t", code, "\n")
    file:close()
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
M._test = {is_multi_cjk = is_multi_cjk}
M.record = record -- Explicit saves bypass Context's commit notifier.
return M
