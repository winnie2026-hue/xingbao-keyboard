-- han_ying.lua — u + 全拼 → 中文候选后面跟英文（离线，数据来自 cidian/）
--
-- 为什么是 filter 而不是 translator：
--   u 模式（pinyin_simp tag）的「拼音 → 中文词」由引擎的原生 pinyin_simp 词典完成，
--   lua 拿不到这张拼音表，无法自己从 huanjing 推出「环境」。
--   反过来，候选文本就是中文词，用它去查「中文 → 英文」正合适，于是用 filter 挂注释。
--
-- 效果：
--   uhuanjing
--     1. 环境 〔hj...〕 ｜environment         ← 编码提示后面接英文
--     2. 幻境 〔...〕   ｜illusion
--
-- 只在 u 模式、只对带 pinyin_simp tag 的候选动手，其余候选原样放行。
-- 查不到就一个字都不加，注释保持反查原样。

local M = {}

local cidian = nil
local function dict()
    if cidian == nil then
        local ok, mod = pcall(require, "xingbao/cidian")
        cidian = (ok and mod) or false
    end
    return cidian or nil
end

local function append(comment, extra)
    if not comment or comment == "" then return extra end
    return comment .. " ｜" .. extra
end

local function filter(input, env)
    local ctx = env.engine.context
    local raw = (ctx and ctx.input) or ""
    local is_u = raw:sub(1, 1) == "u" and #raw > 1
    local d = is_u and dict() or nil

    for cand in input:iter() do
        -- librime-lua 的 Candidate 没有 tag 字段，靠「u 模式 + 候选本身是中文词」判断
        if d and cand.text and cand.text:find("[\228-\233]") then
            local en = d.lookup_zh(cand.text)
            if en and en ~= "" then
                cand.comment = append(cand.comment or "", en)
            end
        end
        yield(cand)
    end
end

M.filter = filter
M.func = filter

return M
