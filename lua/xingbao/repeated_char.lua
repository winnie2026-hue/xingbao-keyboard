-- repeated_char.lua
-- 同键连打只有两档：
--   1) 恰好 3 个字 → 出三字候选（hhh → 哈哈哈，quality 20000 排第一）
--   2) 4 个字及以上 → 不再生成整串候选，改为「长按流水上屏」：
--      同键一直按下去，每按一次就把当前这一串直接上屏（见 repeated_char_stream.lua）
--
-- 为什么不再生成 4 个字以上的候选：4 连的码会被真词占用（hhhh=嗨嗨、jjjj=出处/斤斤计较、
-- dddd=豆豆、xxxx=想想……），自动造的「哈哈哈哈」/「嚼嚼嚼嚼」会把真词挤下去。
--
-- 抢不抢的判据：这个长度上有没有真词（全库 danzi/wxw/cizu/chaojizici 扫一遍；
-- 「同一个字重复 N 次」的自身词不算真词，如 hhhh=哈哈哈哈 不算）。有真词就让位，
-- 流式从下一个空着的长度开始（哈：4 连让给「嗨嗨」，5 连起开始流式）。
-- 改动词库后可用 tools/check_repeated_char_blocked.py 复算核对本文件的 blocked 表。
--
-- 取键依据（唯一判据）：字的基础码首键；零声母（元音起头）的字才加 x 前缀。
--   · 有母音/半元音起头 → 直接用该声母键：哈 hs→h、咚 dyou→d、喵 mcoi→m、吱 fkou→f、呜 wjou→w、啦 lso→l、嗖 sdo→s
--   · 零声母 → x + 该字韵母键：啊 xs→xsss、嗯 xn/xr→xnnn/xrrr、噢 xl→xlll、呃 xe→xeee
-- 飞键孪生码不作选键依据（吱另有 zkouo，仍取基础码 fkou 的 f）。
-- 噢 读 o（xl，韵母 o 在 l 键），不是 ou —— 所以 x 层没有 ou 位置。
--
-- 3 位同字母码被三字词占用的（bbb/ddd/eee/fff/hhh/jjj/lll/mmm/www/xxx/yyy），拟声候选按
-- quality 20000 排第一，原三字词退第二，不删除（eee 原三字词为「手术室」）。
--
-- 注意：Lua 的 `%1` 是反向引用，`^(x)%1+$` 这种写法匹配不到三个以上的重复，
-- 所以下面统一用 "前缀 + 单字母 + `+`" 的拼接写法。
local M = {}

-- 直接层：声母/半元音起头的字（键 = 基础码首键）
local direct = {
    b = "叭",  -- 叭 bsou（另读 pā 有 psou，不作依据）
    c = "嚓",  -- 嚓 cso
    d = "咚",  -- 咚 dyou
    e = "是",  -- 是 e（单字基础码即 e；e 同时是 x 层韵母键 xe=呃，x 开头走 x 层，不冲突）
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

-- 长度 → 该长度的同字母码已被真词占用（真词 = 不是「同一个字重复 N 次」的自身词）。
-- 由 tools/check_repeated_char_blocked.py 全库复算生成，改动词库后可重跑核对。
local blocked = {
    d = { [4] = true },  -- 咚 4 连：豆豆、滴滴答答
    e = { [4] = true },  -- 是 4 连：收拾收拾（eeee）；eee 三字档由 translator 出「是是是」，手术室退第二
    f = { [4] = true },  -- 吱 4 连：泛泛、重中之重
    g = { [4] = true },  -- 嘎 4 连：乖乖
    h = { [4] = true },  -- 哈 4 连：嗨嗨（hhhh=哈哈哈哈 属自身重复词，不算）
    j = { [4] = true },  -- 嚼 4 连：出处、斤斤计较
    l = { [4] = true },  -- 啦 4 连：落落、来了来了
    m = { [4] = true },  -- 喵 4 连：密密麻麻
    p = { [4] = true },  -- 啪 4 连：胖胖、乒乒乓乓
    s = { [4] = true },  -- 嗖 4 连：飒洒
    w = { [4] = true },  -- 呜 4 连：微微
    x = { [4] = true },  -- 嘻 4 连：想想、啊啊啊啊
    y = { [4] = true },  -- 哟 4 连：用用、呦呦嘤嘤
    z = { [4] = true },  -- 啧 4 连：早早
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
        -- x + 同一韵母键连打：xsss → 啊啊啊（x 不计入字数）
        local rest = input:sub(2)
        local vowel = rest:sub(1, 1)
        if prefixed[vowel] and rest:match("^" .. vowel .. "+$") then
            ch, count = prefixed[vowel], #rest
        end
    end

    if not ch then
        return
    end

    -- 只出 3 个字这一档；4 个字起交给流水上屏（repeated_char_stream.lua），不再生成整串候选
    if count ~= 3 then
        return
    end

    local text = string.rep(ch, count)
    local cand = Candidate("repeated_char", seg.start, seg._end, text, "")
    cand.quality = 20000
    yield(cand)
end

M.func = translator

-- 供 repeated_char_stream.lua（流水上屏处理器）共用同一套键位与占用表
M.direct = direct
M.prefixed = prefixed
M.blocked = blocked

return M
