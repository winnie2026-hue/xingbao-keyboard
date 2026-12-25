-- same_code_first.lua
-- 同码候选优先表（键道「同码短词优先」的思路，星宝版实现）。
--
-- 表文件：用户目录/same_code_first.txt，每行  码<TAB>词
-- 语义：该码下的这些词按表中顺序排到最前，其余候选保持词库原序。
-- 只影响「候选显示顺序」，不改码、不改词频；同码其余排序仍由第三列词频决定。
--
-- ★ 为什么用运行时 filter 而不是像键道那样编进 extended 词库：
--   键道那张 same_code_short_first.dict.yaml 靠 import 顺序生效，改表要重新部署、
--   且顺序语义依赖它自己的 sort: original 拼装；星宝这边用 filter 直读 txt，
--   改完表下一次组码就生效，不用部署，也不用重编 600KB 的词库。
--
-- 缓存策略：一次组码只读一次盘（input 长度 <= 1 时刷新），
--   避免每按一个键都去做 IO；改完表要等下一次组码才生效，这是刻意的取舍。

local M = {}

M.default_filename = "same_code_first.txt"

local cache = {
    path = nil,
    pins = {},
    loaded = false,
}

local function user_data_dir()
    if rime_api and rime_api.get_user_data_dir then
        local ok, dir = pcall(rime_api.get_user_data_dir)
        if ok and dir and dir ~= "" then return dir end
    end
    return "."
end

local function join_path(dir, name)
    if not dir or dir == "" then return name end
    if dir:sub(-1) == "/" or dir:sub(-1) == "\\" then
        return dir .. name
    end
    local sep = package.config:sub(1, 1) == "\\" and "\\" or "/"
    return dir .. sep .. name
end

local function read_pins(path)
    local pins = {}
    local f = io.open(path, "rb")
    if not f then return pins end
    for line in f:lines() do
        line = line:gsub("\r$", "")
        if line ~= "" and line:sub(1, 1) ~= "#" then
            local code, word = line:match("^([^\t]+)\t(.+)$")
            if code and word and word ~= "" then
                pins[code] = pins[code] or {}
                table.insert(pins[code], word)
            end
        end
    end
    f:close()
    return pins
end

local function get_pins(env, path)
    local context = env and env.engine and env.engine.context
    local input = context and context.input or ""
    local n = 0
    local ok_len, len = pcall(utf8.len, input)
    if ok_len and len then n = len end
    if not cache.loaded or cache.path ~= path or n <= 1 then
        cache.pins = read_pins(path)
        cache.path = path
        cache.loaded = true
    end
    return cache.pins
end

local function store_path(env)
    local name = M.default_filename
    local ok, config = pcall(function()
        return env.engine.schema.config
    end)
    if ok and config then
        local ok2, value = pcall(function()
            return config:get_string("same_code_first/store_file")
        end)
        if ok2 and value and value ~= "" then name = value end
    end
    return join_path(user_data_dir(), name)
end

local function filter(input, env)
    local context = env and env.engine and env.engine.context
    local code = context and context.input or ""
    local path = store_path(env)
    local pins = get_pins(env, path)
    local want = pins[code]
    if not want then
        for cand in input:iter() do yield(cand) end
        return
    end

    local picked, rest = {}, {}
    for cand in input:iter() do
        local hit = false
        for _, word in ipairs(want) do
            if cand.text == word and not picked[word] then
                picked[word] = cand
                hit = true
                break
            end
        end
        if not hit then rest[#rest + 1] = cand end
    end

    for _, word in ipairs(want) do
        if picked[word] then yield(picked[word]) end
    end
    for _, cand in ipairs(rest) do yield(cand) end
end

M.read_pins = read_pins
M.store_path = store_path

return { func = filter, core = M }
