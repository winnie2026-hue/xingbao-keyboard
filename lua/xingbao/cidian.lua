-- cidian.lua — 离线英汉 / 汉英查词（数据来自用户自己的词典，不联网）
--
-- 设计要点：
--   1. 数据不进发布包，放在用户目录的 cidian/ 下，更新方案不会覆盖它。
--      版权词典（剑桥、牛津等）只放这里，永远不进 GitHub 仓库。
--   2. 按桶拆文件、按需只读命中的那一个桶，不把整本词典读进内存。
--      英→中：cidian/ec/<前两字母>.tsv      例：ec/en.tsv
--      中→英：cidian/ce/<首字码位 % 64>.tsv  例：ce/37.tsv
--   3. 查不到就是查不到，绝不报错；是否给"没装词典"的提示由调用方决定。
--   4. cidian/index.tsv 是数据存在的哨兵，由 tools/build_dict_buckets.py 生成。
--
-- 文件格式（Tab 分隔，不写表头）：
--   ec/en.tsv   environment<TAB>n. 环境；周围状况
--   ce/37.tsv   环境<TAB>environment, surroundings

local M = {}

local DIR_NAME = "cidian"
local CE_BUCKETS = 64

-- 桶缓存：最多同时留 24 个桶，超了按先进先出丢掉最早的
local EC_MAX_BUCKETS = 24
local CE_MAX_BUCKETS = 24

local ec_cache, ec_order = {}, {}
local ce_cache, ce_order = {}, {}

local function user_dir()
    local ok, dir = pcall(function() return rime_api.get_user_data_dir() end)
    if not ok or type(dir) ~= "string" or dir == "" then return "." end
    return (dir:gsub("[/\\]+$", ""))
end

-- 测试时可指向夹具目录；正常运行为 nil
M.override_dir = nil

local function base_dir()
    return M.override_dir or (user_dir() .. "/" .. DIR_NAME)
end

local function read_tsv(path)
    local file = io.open(path, "r")
    if not file then return nil end
    local t = {}
    for line in file:lines() do
        if line ~= "" and line:sub(1, 1) ~= "#" then
            local key, value = line:match("^([^\t]+)\t(.+)$")
            if key and value and key ~= "" then
                t[key] = value
            end
        end
    end
    file:close()
    if next(t) == nil then return nil end
    return t
end

local function bucket_get(cache, order, key, path, max)
    local cached = cache[key]
    if cached ~= nil then return cached end
    local t = read_tsv(path)
    if not t then return nil end          -- 未命中不缓存：用户补上文件后立刻生效
    cache[key] = t
    order[#order + 1] = key
    while #order > max do
        local old = table.remove(order, 1)
        cache[old] = nil
    end
    return t
end

-- ════════════════════════════════════════════════════════════
-- 英 → 中
-- ════════════════════════════════════════════════════════════

-- 词形归一：小写、去首尾空白、把连续空白压成一个空格
local function normalize_en(word)
    if type(word) ~= "string" then return nil end
    local w = word:lower():gsub("^%s+", ""):gsub("%s+$", ""):gsub("%s+", " ")
    if w == "" then return nil end
    return w
end

function M.lookup_en(word)
    local w = normalize_en(word)
    if not w then return nil end
    local key = w:sub(1, 2)
    if not key:match("^[a-z][a-z]$") then return nil end
    local bucket = bucket_get(ec_cache, ec_order, key, base_dir() .. "/ec/" .. key .. ".tsv", EC_MAX_BUCKETS)
    if not bucket then return nil end
    return bucket[w]
end

-- ════════════════════════════════════════════════════════════
-- 中 → 英
-- ════════════════════════════════════════════════════════════

local function first_codepoint(s)
    if utf8 and utf8.codepoint then
        local ok, cp = pcall(utf8.codepoint, s, 1)
        if ok and cp then return cp end
    end
    return s:byte(1) or 0
end

function M.lookup_zh(word)
    if type(word) ~= "string" or word == "" then return nil end
    local key = string.format("%02d", first_codepoint(word) % CE_BUCKETS)
    local bucket = bucket_get(ce_cache, ce_order, key, base_dir() .. "/ce/" .. key .. ".tsv", CE_MAX_BUCKETS)
    if not bucket then return nil end
    return bucket[word]
end

-- ════════════════════════════════════════════════════════════
-- 数据状态
-- ════════════════════════════════════════════════════════════

-- 返回 index.tsv 里的字段表；没有数据时返回 nil
-- index.tsv 格式：key<TAB>value，含 words / built / source
function M.info()
    if M._info ~= nil then return M._info or nil end
    local t = read_tsv(base_dir() .. "/index.tsv")
    M._info = t or false
    if not t then return nil end
    return t
end

function M.has_data()
    return M.info() ~= nil
end

-- 数据换了（重新生成词典）后调用，清空缓存与哨兵
function M.reload()
    ec_cache, ec_order = {}, {}
    ce_cache, ce_order = {}, {}
    M._info = nil
end

M._test = {normalize_en = normalize_en, first_codepoint = first_codepoint}

return M
