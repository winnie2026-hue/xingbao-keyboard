-- text_utils.lua
-- 纯文本转换 translator 合集（unicode.lua / xingbao_shuzi.lua）
--
-- 两个组件都是"输入某种前缀 → 产出文本候选"的 translator，没有任何共享状态、
-- 没有 require 依赖、也没有额外初始化，因此合并成本为零。
-- 与 librime-lua 的 `lua_translator@*xingbao/text_utils@<名字>` 配合使用：
-- 每个 schema 挂载点用不同的 @name_space 选中对应函数。
--
-- 拼装规则（来自 librime-lua 的 load_module）：
--   模块里的函数若名为 M.<name>，则 @<name> 取到它；
--   否则退化为 @<name_space>（schema 里 @ 后的那一段）。
-- 这里一律用 @unicode / @shuzi 显式指定，避免依赖退化行为。

local M = {}

-- =====================================================================
-- 第一部分：unicode（原 unicode.lua）
-- U62fc / &62fc → 「拼」；另有 16 个同前缀码位的补充候选
-- =====================================================================
function M.unicode(input, seg, env)
    local ucodestr = seg:has_tag("unicode") and (input:match("&(%x+)") or input:match("u(%x+)"))
    if ucodestr and #ucodestr > 1 then
        local code = tonumber(ucodestr, 16)
        local text = utf8.char(code)
        yield(Candidate("unicode", seg.start, seg._end, text, string.format("u%x", code)))
        if code < 0x10000 then
            for i = 0, 15 do
                local text2 = utf8.char(code * 16 + i)
                yield(Candidate("unicode", seg.start, seg._end, text2, string.format("u%x~%x", code, i)))
            end
        end
    end
end

-- =====================================================================
-- 第二部分：shuzi（原 xingbao_shuzi.lua）
-- =abcd 阿拉伯数字 → 大小写汉字四种写法
-- =====================================================================
local SHUZI_CONFS = {
   {
      comment = " 大写",
      number = { [0] = "零", "壹", "贰", "叁", "肆", "伍", "陆", "柒", "捌", "玖" },
      suffix = { [0] = "", "拾", "佰", "仟" },
      suffix2 = { [0] = "", "万", "亿", "万亿", "亿亿" }
   },
   {
      comment = " 小写",
      number = { [0] = "零", "一", "二", "三", "四", "五", "六", "七", "八", "九" },
      suffix = { [0] = "", "十", "百", "千" },
      suffix2 = { [0] = "", "万", "亿", "万亿", "亿亿" }
   },
   {
      comment = " 大寫",
      number = { [0] = "零", "壹", "貳", "參", "肆", "伍", "陸", "柒", "捌", "玖" },
      suffix = { [0] = "", "拾", "佰", "仟" },
      suffix2 = { [0] = "", "萬", "億", "萬億", "億億" }
   },
   {
      comment = " 小寫",
      number = { [0] = "零", "一", "二", "三", "四", "五", "六", "七", "八", "九" },
      suffix = { [0] = "", "十", "百", "千" },
      suffix2 = { [0] = "", "萬", "億", "萬億", "億億" }
   },
}

local function shuzi_read_seg(conf, n)
   local s = ""
   local i = 0
   local zf = true

   while string.len(n) > 0 do
      local d = tonumber(string.sub(n, -1, -1))
      if d ~= 0 then
         s = conf.number[d] .. conf.suffix[i] .. s
         zf = false
      else
         if not zf then
            s = conf.number[0] .. s
         end
         zf = true
      end
      i = i + 1
      n = string.sub(n, 1, -2)
   end

   return i < 4, s
end

local function shuzi_read_number(conf, n)
   local s = ""
   local i = 0
   local zf = false

   n = string.gsub(n, "^0+", "")

   if n == "" then
      return conf.number[0]
   end

   while string.len(n) > 0 do
      local zf2, r = shuzi_read_seg(conf, string.sub(n, -4, -1))
      if r ~= "" then
         if zf and s ~= "" then
            s = r .. conf.suffix2[i] .. conf.number[0] .. s
         else
            s = r .. conf.suffix2[i] .. s
         end
      end
      zf = zf2
      i = i + 1
      n = string.sub(n, 1, -5)
   end
   return s
end

function M.shuzi(input, seg, env)
   if string.sub(input, 1, 1) == "=" then
      local n = string.sub(input, 2)
      if tonumber(n) ~= nil then
         for _, conf in ipairs(SHUZI_CONFS) do
            local r = shuzi_read_number(conf, n)
            yield(Candidate("number", seg.start, seg._end, r, conf.comment))
         end
      end
   end
end

-- ════════════════════════════════════════════════════════════════
-- 导出：librime-lua 的 raw_init 一律硬取 .func，@ 后缀只落进 env.name_space
-- 供模块内自行分流（不会用来选函数）。因此两个组件共用一个 .func，
-- 由 env.name_space 决定走哪一路。
--   lua_translator@*xingbao/text_utils@shuzi    → env.name_space == "shuzi"
--   lua_translator@*xingbao/text_utils@unicode  → env.name_space == "unicode"
-- ════════════════════════════════════════════════════════════════
local NAME_SPACE_FUNCS = {
    shuzi = M.shuzi,
    unicode = M.unicode,
}

function M.func(input, seg, env)
    local ns = env and env.name_space
    -- name_space 实测为 "shuzi" 这种纯名字（schema 里 @ 后那一段）。
    -- 兼容万一被拼成 "*xingbao/text_utils@shuzi" 的情况：统一取 @ 后 / 末尾名字。
    local key = nil
    if type(ns) == "string" then
        key = ns:match("@([%w_]+)$") or ns:match("^([%w_]+)$")
    end
    local fn = key and NAME_SPACE_FUNCS[key]
    if fn then
        return fn(input, seg, env)
    end
    -- 没写 @ 或名字不认识时：按输入形式兜底挑选，保证组件仍可用
    if type(input) ~= "string" then return end
    if input:match("^=") then
        return M.shuzi(input, seg, env)
    end
    if seg:has_tag("unicode") and (input:match("&%x+") or input:match("u%x+")) then
        return M.unicode(input, seg, env)
    end
end

return M
