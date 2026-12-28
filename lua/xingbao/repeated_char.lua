-- repeated_char.lua
-- 同键连打 ≥3 次出拟声字：连打几次就出几个字（4 次 → 4 个）。
--
-- 取键依据（唯一判据）：字的基础码首键；零声母（元音起头）的字才加 x 前缀。
--   · 有母音/半元音起头 → 直接用该声母键：哈 hs→h、咚 dyou→d、喵 mcoi→m、吱 fkou→f、呜 wjou→w、啦 lso→l、嗖 sdo→s
--   · 零声母 → x + 该字韵母键：啊 xs→xsss、嗯 xn/xr→xnnn/xrrr、噢 xl→xlll、呃 xe→xeee
-- 飞键孪生码不作选键依据（吱另有 zkouo，仍取基础码 fkou 的 f）。
-- 噢 读 o（xl，韵母 o 在 l 键），不是 ou —— 所以 x 层没有 ou 位置。
--
-- 3 位同字母码被三字词占用的（bbb/ddd/fff/hhh/jjj/lll/mmm/www/xxx/yyy），拟声候选按
-- quality 20000 排第一，原三字词退第二，不删除。
--
-- 注意：Lua 的 `%1` 是反向引用，`^(x)%1+$` 这种写法匹配不到三个以上的重复，
-- 所以下面统一用 "前缀 + 单字母 + `+`" 的拼接写法。
local M = {}

-- 直接层：声母/半元音起头的字（键 = 基础码首键）
local direct = {
    b = "叭",  -- 叭 bsou（另读 pā 有 psou，不作依据）
    c = "嚓",  -- 嚓 cso
    d = "咚",  -- 咚 dyou
    f = "吱",  -- 吱 fkou
    g = "嘎",  -- 嘎 gs
    h = "哈",  -- 哈 hs
    j = "嚼",  -- 嚼 jcou（基础码首键 j；另读 jué 的 jhouo 不作依据）
    k = "咔",  -- 咔 ksoi
    l = "啦",  -- 啦 lso
    m = "喵",  -- 喵 mcoi
    p = "啪",  -- 啪 pso
    s = "嗖",  -- 嗖 sdo（声母 s）
    w = "呜",  -- 呜 wjou
    x = "嘻",  -- 嘻 xkov（同时 x 也是零声母前缀，靠长度区分：xxx=嘻嘻嘻，xsss=啊啊啊）
    y = "哟",  -- 哟 yloaa
    z = "啧",  -- 啧 zeov
}

-- x 层：零声母（元音起头）的字，键 = 该字韵母键
local prefixed = {
    s = "啊",  -- 啊 xs（韵母 a 在 s 键）
    l = "噢",  -- 噢 xl（韵母 o 在 l 键）
    e = "呃",  -- 呃 xe（韵母 e 在 e 键）
    h = "唉",  -- 唉 xh（ai）
    w = "诶",  -- 诶 xw（ei）
    z = "嗷",  -- 嗷 xz（ao）
    n = "嗯",  -- 嗯 xn（en）
    r = "嗯",  -- 嗯 xr（ng）
}

local function translator(input, seg)
    if #input < 3 then
        return
    end

    local first = input:sub(1, 1)
    local ch, count

    if direct[first] and input:match("^" .. first .. "+$") then
        -- 同一字母连打：hhh → 哈哈哈，xxx → 嘻嘻嘻
        ch, count = direct[first], #input
    elseif first == "x" and #input >= 4 then
        -- x + 同一韵母键连打 ≥3：xsss → 啊啊啊（x 不计入字数）
        local rest = input:sub(2)
        local vowel = rest:sub(1, 1)
        if prefixed[vowel] and rest:match("^" .. vowel .. "+$") then
            ch, count = prefixed[vowel], #rest
        end
    end

    if not ch then
        return
    end

    local text = string.rep(ch, count)
    local cand = Candidate("repeated_char", seg.start, seg._end, text, "")
    cand.quality = 20000
    yield(cand)
end

M.func = translator

return M
