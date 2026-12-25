-- quotations.lua
-- 名句库：整串码一字不差命中 quotations.txt 时，直接给出整句候选。
--
-- 定位：长句原本只能靠「pinyin_simp 词频 + 万象语法模型」现场组句，
-- 名句里只要有词不在底表（如「举头」）或遇到更高频的竞争词（巨头 1526 > 举头），
-- 就必然拼错，只能靠用户手动逐字纠正、再由 xingbao_fallback 记住。
-- 本模块只负责「用户明确收录过的名句」第一次就出对，不碰其它任何输入。
--
-- 约定（2026-12-25 维护者批准）：
--   · 只放 5~10 字的整句，一行一条： 整句<TAB>全码
--   · 全码 = 每个字两位双拼码依次拼接；飞键孪生（zh=f/q、ch=w/j、uang=m/x）逐条列全
--   · 只有整串码命中才出候选，不做前缀、不做模糊匹配，因此不影响日常打词
--   · quality 取 2000：稳居第一，又不钉死到 20000，学习库（xingbao_fallback）
--     在你改选别的写法后仍有机会把候选顶上来
--   · 文件改动立即生效：按 路径 + 文件大小 判定是否重读，不需要重新部署
local M = {}

local QUALITY = 2000

local cache = { path = nil, size = nil, map = nil }

local function user_dir()
    if rime_api and rime_api.get_user_data_dir then
        local ok, dir = pcall(rime_api.get_user_data_dir)
        if ok and dir and dir ~= "" then
            return dir
        end
    end
    return nil
end

local function file_size(path)
    local f = io.open(path, "rb")
    if not f then
        return nil
    end
    local size = f:seek("end")
    f:close()
    return size
end

local function load_map()
    local dir = user_dir()
    local path = dir and (dir .. "/quotations.txt") or "quotations.txt"
    local size = file_size(path)
    if not size then
        return nil
    end
    if cache.map and cache.path == path and cache.size == size then
        return cache.map
    end
    local map = {}
    local count = 0
    for line in io.lines(path) do
        if line ~= "" and line:sub(1, 1) ~= "#" then
            local text, code = line:match("^([^\t]+)\t([a-z]+)")
            if text and code then
                map[code] = text
                count = count + 1
            end
        end
    end
    cache.path, cache.size, cache.map = path, size, map
    return map, count
end

local function translator(input, seg)
    if #input < 10 or not input:match("^[a-z]+$") then
        return
    end
    local map = load_map()
    if not map then
        return
    end
    local text = map[input]
    if not text then
        return
    end
    local cand = Candidate("quotation", seg.start, seg._end, text, "")
    cand.quality = QUALITY
    yield(cand)
end

M.func = translator

return M
