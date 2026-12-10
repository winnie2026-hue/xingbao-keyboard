local M = {}
local kNoop = 2
local blocked_phrases = {
    ["刘晓眼"] = true,
    ["劉曉眼"] = true,
    ["劉曉"] = true,
    ["怪新"] = true,
    ["牛上脑"] = true,
}

local function is_cjk(cp)
    return (cp >= 0x3400 and cp <= 0x4DBF)
        or (cp >= 0x4E00 and cp <= 0x9FFF)
        or (cp >= 0xF900 and cp <= 0xFAFF)
        or (cp >= 0x20000 and cp <= 0x3134F)
end

local function is_multi_cjk(text)
    if type(text) ~= "string" or text == "" then return false end
    local count = 0
    local ok = pcall(function()
        for _, cp in utf8.codes(text) do
            if not is_cjk(cp) then error("non-cjk") end
            count = count + 1
        end
    end)
    return ok and count >= 2
end

local function user_file(name)
    local dir = rime_api and rime_api.get_user_data_dir and rime_api.get_user_data_dir() or "."
    return dir:gsub("[/\\]+$", "") .. "/" .. name
end

local function append_event(path, text, code)
    local probe = io.open(path, "r")
    local exists = probe ~= nil
    if probe then probe:close() end

    local file = io.open(path, "a")
    if not file then return false end
    if not exists then
        file:write("# time\ttext\tcode\n")
    end
    file:write(os.date("%Y-%m-%d %H:%M:%S"), "\t", text, "\t", code, "\n")
    file:close()
    return true
end

local function pending_key(text, code)
    return text .. "\0" .. code
end

local function load_pending(path)
    local entries = {}
    local file = io.open(path, "r")
    if not file then return entries end
    for line in file:lines() do
        if line ~= "" and not line:match("^%s*#") then
            local text, code, count = line:match("^(.-)\t([^\t]+)\t(%d+)$")
            count = tonumber(count)
            if text and code and count and count > 0 then
                entries[pending_key(text, code)] = { text = text, code = code, count = count }
            end
        end
    end
    file:close()
    return entries
end

local function save_pending(path, entries)
    local file = io.open(path, "w")
    if not file then return false end
    file:write("# text\tcode\tcount\n")
    local rows = {}
    for _, entry in pairs(entries) do rows[#rows + 1] = entry end
    table.sort(rows, function(a, b)
        if a.code == b.code then return a.text < b.text end
        return a.code < b.code
    end)
    for _, entry in ipairs(rows) do
        file:write(entry.text, "\t", entry.code, "\t", tostring(entry.count), "\n")
    end
    file:close()
    return true
end

local function add_dynamic_phrase(text, code, path)
    local ok, core = pcall(require, "xmjd6.dynamic_phrase")
    if not ok or not core or not core.load_entries_uncached or not core.save_entries then return false end
    local entries = core.load_entries_uncached(path)
    for _, entry in ipairs(entries) do
        if entry.text == text and entry.code == code then return true end
    end
    entries[#entries + 1] = { text = text, code = code }
    return core.save_entries(entries, path)
end

local function count_new_phrase(env, text, code)
    local candidate_type = env.last_candidate_type
    if blocked_phrases[text] or (candidate_type ~= "sentence" and candidate_type ~= "phrase") then return end
    local entries = load_pending(env.pending_path)
    local key = pending_key(text, code)
    local entry = entries[key] or { text = text, code = code, count = 0 }
    entry.count = entry.count + 1
    if entry.count < env.new_phrase_threshold then
        entries[key] = entry
        save_pending(env.pending_path, entries)
        return
    end
    if add_dynamic_phrase(text, code, env.dynamic_path) then
        entries[key] = nil
        save_pending(env.pending_path, entries)
    end
end

local function record(context, env)
    local ok, text = pcall(function() return context:get_commit_text() end)
    if not ok or not is_multi_cjk(text) then return end

    local code = (context.input or ""):gsub("%s+", "")
    if #code < 2 or not code:match("^[a-z;']+$") then return end
    append_event(env.usage_path, text, code)
    count_new_phrase(env, text, code)
end

function M.init(env)
    local config = env.engine.schema.config
    local filename = config:get_string("phrase_usage/file") or "phrase_usage.tsv"
    local pending_filename = config:get_string("phrase_usage/pending_file") or "new_phrase_pending.tsv"
    local dynamic_filename = config:get_string("dynamic_phrase/store_file") or "dynamic_phrases.txt"
    env.usage_path = user_file(filename)
    env.pending_path = user_file(pending_filename)
    env.dynamic_path = user_file(dynamic_filename)
    env.new_phrase_threshold = math.max(1, config:get_int("phrase_usage/new_phrase_threshold") or 3)
    env.commit_connection = env.engine.context.commit_notifier:connect(function(context)
        pcall(record, context, env)
    end)
end

function M.func(_, env)
    local context = env and env.engine and env.engine.context
    local ok, cand = pcall(function() return context:get_selected_candidate() end)
    env.last_candidate_type = ok and cand and cand.type or nil
    return kNoop
end

function M.fini(env)
    if env and env.commit_connection then
        pcall(function() env.commit_connection:disconnect() end)
        env.commit_connection = nil
    end
end

M._test = {
    is_multi_cjk = is_multi_cjk,
    pending_key = pending_key,
}
return M
