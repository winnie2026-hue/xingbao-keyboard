-- ying_han.lua — i + 英文单词 → 中文释义（离线，数据来自 cidian/）
--
-- 行为：
--   ienvironment
--     1. environment                        ← 原样，空格照旧直上屏（写代码/填表不受影响）
--     2. m. 环境；周围状况；条件              ← 新加的释义
--
-- 三条底线：
--   1. 绝不抢主词典的候选。不挂 segmentor、不挂 processor、不设 quality，
--      所以 i 开头若真是键道码，中文候选照旧在前，这里只是多一条排在后面。
--   2. 查不到就不出候选，跟没装这个功能时完全一样。
--   3. 不改 preedit，不接管空格与回车。

local M = {}

local PREFIX = "i"
local SEP = "'"

-- 太短的串不查：i 后面至少 4 个字母（open / work 这一档）
local MIN_BODY = 4

local cidian = nil
local function dict()
    if cidian == nil then
        local ok, mod = pcall(require, "xingbao/cidian")
        cidian = (ok and mod) or false
    end
    return cidian or nil
end

local function to_display(input)
    local s = input:gsub(SEP .. "$", "")
    return (s:gsub(SEP, " "))
end

-- 释义太长就截断，候选行放不下
local function clip(text, max_bytes)
    if not text then return nil end
    if #text <= max_bytes then return text end
    local cut = max_bytes
    while cut > 1 and text:byte(cut + 1) and text:byte(cut + 1) >= 0x80 and text:byte(cut + 1) < 0xC0 do
        cut = cut - 1
    end
    return text:sub(1, cut) .. "…"
end

local function translator(input, seg, env)
    if type(input) ~= "string" or #input < #PREFIX + MIN_BODY then return end
    if input:sub(1, 1) ~= PREFIX then return end

    local body = input:sub(#PREFIX + 1)
    if not body:match("^[%a']+$") then return end

    local display = to_display(body)
    if display == "" then return end

    -- 1. 原样英文：与没有本功能时完全一致
    -- 不动 preedit：输入框仍显示用户实际打的 i 开头的串，避免让人以为 i 被吃掉
    local plain = Candidate("ying_han", seg.start, seg._end, display, "")
    yield(plain)

    -- 2. 释义
    local d = dict()
    if not d then return end
    local gloss = d.lookup_en(display)
    if not gloss or gloss == "" then return end

    local cand = Candidate("ying_han", seg.start, seg._end, clip(gloss, 90), display)
    cand.quality = -1          -- 明确排在主词典候选之后
    yield(cand)
end

M.translator = translator
M.func = translator

return M
