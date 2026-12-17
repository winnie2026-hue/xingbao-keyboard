-- help_panel.lua
-- =? 功能帮助面板：**清单数据 + 按键接管合并在本文件**（2026-09-14 起单一文件）。
--   原 help_items.lua 已并入本文件上半部分，不再单独存在 —— 它原本同时被本处理器
--   与 xingbao_tools.lua（translator）require，合并后两者都从本模块取 `M.items`。
--
-- ══════════════════════════════════════════════════════════════════
-- 一、清单数据（原 help_items.lua）
-- ══════════════════════════════════════════════════════════════════
-- =? 功能帮助面板的数据源（单一定义点）：
--   xingbao_tools.lua  → 从起始页全量输出（前端原生分页 / 桌面改输入串）；每个页首行带【第n页/共m页】
--   本文件下半部分    → 空格 / 数字直选时据此把输入串替换为触发码
--
-- 条目格式：{ 显示文本, 说明, 触发码 }
--   触发码为 nil → 纯文档型条目（需要真实上文才能用，如「打字后按 ?」），
--                 面板中空格/数字保持原生行为：上屏说明文字。
--   触发码非空 → 面板中空格/数字直选会真正切到该功能。
--
-- 顺序即面板显示顺序。
-- ⚠️ 显示文本必须唯一：本文件按下文的 trigger_of() 按文本反查触发码。
-- ⚠️ 改动条数/顺序后要同步改 scripts/smoke_help_panel.lua 的条目数与页码/索引断言。
--
-- ══════════════════════════════════════════════════════════════════
-- 二、按键接管
-- ══════════════════════════════════════════════════════════════════
--   ] → 下一页；[ → 上一页（翻页键在面板内被本处理器吞掉，
--             不再依赖 key_binder —— direct_ascii 的符号直上屏排在 key_binder 之前，
--             原生 Page_Up/Page_Down 绑定在这个面板里到不了位）
--   空格      → 仅 **第 1 页首行** 关闭面板（清空输入串，不上屏）；
--               其余页任意行执行该行对应的功能（把输入串替换为该项触发码，
--               文档型条目不接管、原生上屏说明文字）
--   数字 1~5  → 执行当页第 N 项对应的功能
--   回车      → 原生行为：把当前输入串（=?）当字母直接上屏（本处理器不接管）
--
-- 翻页键共三类：
--   ① [ 与 Page_Up        → 上一页（无条件）
--   ② ] 与 Page_Down      → 下一页（无条件）
--   ③ ↑ / ↓               → 仅在高亮位于当页首行 / 末行时翻页（其余情况放行给 selector
--                            移动高亮，故当页内仍可用箭头逐行选择，符合常规输入法习惯）
--   手机（仓输入法 swipePaging: true）滑动翻页由前端在 UI 层直接翻菜单页，**不走按键** ——
--   这类翻页本处理器看不到，所以 xingbao_tools.lua 必须全量输出候选（菜单才有页可翻）；
--   本处理器负责的只是「本地键盘上的翻页键」，并保证前端自翻页后行号语义仍然正确。
--
-- 翻页实现：起始页状态编码在输入串尾（base + 若干个 =，净页偏 = 起始页-1），
-- 改写输入串触发重新翻译，xingbao_tools.lua 从该起始页全量输出候选。
-- base = =?；只依赖 ctx.input 赋值（text_transform.lua 先例），
-- pcall 失败回退 ctx:clear() + ctx:push_input()。
--
-- ⚠️ 行号语义（2026-09-14 修正）：引擎的 seg.selected_index 与 seg:get_candidate_at(i)
-- 都是**菜单内绝对下标**（先例：text_transform.lua 用 floor(selected_index / page_size)
-- 求「当前页起始绝对下标」，再 page_start + local_index 取页内第 n 个候选）。
-- 桌面端菜单自起始页起、前端恒停在菜单第 1 页，绝对下标恰好等于显示行号，旧代码直接拿它
-- 当行号也能用；手机端前端原生翻页后菜单仍停在第 N 页，此时必须先把绝对下标还原成
-- 「菜单内页号 + 页内行」，否则「数字直选 / 空格执行」会打到起始页前几行上
-- （翻到第 3 页按 2，结果执行了第 1 页第 2 项）。page_and_row() 负责这个还原。
--
-- 仅当输入串匹配 ^=%?[-=]*$ 时接管按键，其余一律放行；
-- 文档型条目（清单中无触发码）不接管，保持原生「上屏说明文字」行为。
--
-- 挂载位置（xingbao.schema.yaml / engine/processors）：phrase_usage 之后——
--   早于 direct_ascii / punctuator 等，保证方括号与空格数字最先到达。

local kAccepted = 1
local kNoop = 2

local M = {}

-- ══════════ 清单数据（原 help_items.lua）══════════
local ITEMS = {
    { "=?", "功能帮助：可用【】键翻页", "=?" },
<<<<<<< HEAD
    { "rq / eo / xq / nl / dje", "日期 / 时间 / 星期 / 农历 / 倒计时（无需等号）", "rq" },
=======
    { "rq / ej / xq / nl / dje", "日期 / 时间 / 星期 / 农历 / 倒计时（无需等号）", "rq" },
>>>>>>> e3dac1795b550824e16b3a4fa774de63b5682c7a
    { "jnr", "纪念日：从 anniversaries.txt 的“纪念”行算已经多少天、第几周年", "jnr" },
    { "a", "again：最近6条上屏内容；选择后再次上屏，不占用 i、r 或分号", "a" },
    { "=1+1", "直接输入算式，例如 =1+1；不用输入 jsq", "=" },
    { "=123", "数字 / 金额大写读法", "=" },
    { "=10km>mi", "长度换英里：把 > 后面换成目标单位（mm cm m km in ft yd mi）", "=" },
    { "=1kg>lb", "重量换磅：目标可换 mg g kg oz lb", "=" },
    { "=1024mb>gb", "数据容量：b/kb/mb/gb/tb（按1024换算）", "=" },
    { "=100c>f", "温度：c/f/k", "=" },
    { "=19910501", "查这一天：农历几号、星期几、干支、距今多少天；当天是节气会写出来", "=" },
    { "=rmb1234.56", "人民币金额大写；小数也可直接输入 =1234.56", "=" },
    { "=pw / =pw24", "随机密码：默认16位，可指定8~64位", "=pw" },
<<<<<<< HEAD
    { "=hl", "汇率：主要货币对人民币，带数据日期；带金额换算写 =hl100usd", "=hl" },
=======
    { "hlr", "汇率：主要货币对人民币，带抓取日期；带金额换算用 =hlr100usd", "hlr" },
    { "=memc", "释放已注册缓存并执行 GC", "=memc" },
    { "=1718160000", "Unix 时间戳转日期时间（10/13位）", "=1718160000" },
>>>>>>> e3dac1795b550824e16b3a4fa774de63b5682c7a
    { "u + 全拼", "全拼反查键道编码；知道读音但不知字根怎么打时用 u+全拼，再翻页查看", nil },
    { "v + 两分", "两分 / 拆字反查：不知读音也不知字根、但知道怎么写时用 v，如 愆vyfxb、嘦vfkyz、姕vcknl", nil },
    { "=o", "Windows应用：计算器、设置、记事本、终端、文件管理器；最后一项 =od 打开纪念日文件（anniversaries.txt）", "=o" },
}

-- 对外暴露：xingbao_tools.lua（translator）与 smoke_help_panel.lua 都从这里取清单。
M.items = ITEMS

-- 按显示文本查触发码（找不到或为文档型 → nil）
function M.trigger_of(display)
    for _, item in ipairs(ITEMS) do
        if item[1] == display then
            return item[3]
        end
    end
    return nil
end

-- 按显示文本查序号（1 基；找不到 → nil）
function M.index_of(display)
    for i, item in ipairs(ITEMS) do
        if item[1] == display then
            return i
        end
    end
    return nil
end

-- ══════════ 按键接管 ══════════

local KEY_SPACE = 0x20
local PAGE_UP_KEYS = { [0x5B] = true, [0xFF55] = true }   -- [ 和 Page_Up
local PAGE_DOWN_KEYS = { [0x5D] = true, [0xFF56] = true } -- ] 和 Page_Down
local ARROW_UP = 0xFF52                                                   -- ↑：高亮在首行才翻上页
local ARROW_DOWN = 0xFF54                                                 -- ↓：高亮在末行才翻下页

local function digit_of(keycode)
    if keycode >= 49 and keycode <= 57 then          -- 主键盘 '1'..'9'
        return keycode - 48
    end
    if keycode >= 0xffb1 and keycode <= 0xffb9 then  -- 小键盘 KP_1..KP_9
        return keycode - 0xffb0
    end
    return nil
end

-- 解析面板状态：返回 base（=?）与净页偏（#= − #-）；非面板输入返回 nil
local function panel_state(input)
    input = tostring(input or "")
    local base, marks = input:match("^(=%?)([-=]*)$")
    if not base then
        return nil
    end
    local _, n_eq = marks:gsub("=", "")
    local _, n_minus = marks:gsub("%-", "")
    return base, n_eq - n_minus
end

-- 单次更新替换整个输入串（text_transform.lua 的做法，避免 clear+push 两次通知）。
-- force = true：输入串内容不变时也强制重建（手机端前端自翻了页，必须靠重建菜单把显示拉回
-- 起始页，否则「上一页」会原地不动）。
local function replace_input(ctx, text, force)
    local ok = pcall(function() ctx.input = text end)
    if ok and tostring(ctx.input or "") == text and not force then
        return true
    end
    ctx:clear()
    ctx:push_input(text)
    return true
end

local function page_size(env)
    if env.help_page_size then
        return env.help_page_size
    end
    local n = 5
    pcall(function()
        local v = env.engine.schema.config:get_int("menu/page_size")
        if v and v > 0 then
            n = v
        end
    end)
    env.help_page_size = n
    return n
end

local function total_pages(env)
    return math.ceil(#ITEMS / page_size(env))
end

-- 指定页（1 基）实际行数：末页可能不满
local function rows_on_page(env, page)
    local ps = page_size(env)
    local left = #ITEMS - (page - 1) * ps
    if left < 0 then left = 0 end
    if left > ps then left = ps end
    return left
end

local function active_seg(ctx)
    local ok, comp = pcall(function() return ctx.composition:back() end)
    if ok and comp then
        return comp
    end
    return nil
end

local function highlighted_index(seg)
    local ok, idx = pcall(function() return seg.selected_index end)
    if ok and type(idx) == "number" then
        return idx
    end
    return 0
end

local function candidate_at(seg, index)
    local ok, cand = pcall(function() return seg:get_candidate_at(index) end)
    if ok then
        return cand
    end
    return nil
end

-- [0914 十一稿] 「空格关闭面板」收窄为**仅第 1 页首行**：翻页后各页首行按空格
--   照常执行该行（用户 11:41 定稿）。close_panel 仅在此特例使用。

-- 关闭面板（空格 + 第 1 页首行）：清空输入串让候选框收起，**不上屏**任何字符。
local function close_panel(env)
    pcall(function() env.engine.context:clear() end)
    return kAccepted
end

-- 执行给定**绝对下标**对应的帮助条目：有触发码 → 替换输入串并返回 true
local function execute_abs(ctx, seg, abs)
    if not seg then
        return false
    end
    local cand = candidate_at(seg, abs)
    if not cand or cand.type ~= "tools" then
        return false
    end
    local trigger = M.trigger_of(cand.text)
    if not trigger then
        return false
    end
    replace_input(ctx, trigger)
    return true
end

-- 把「菜单内绝对下标」还原成「菜单内页号（0 基）+ 页内行（0 基）」。
-- 引擎语义见文件头 ⚠️：桌面端恒在菜单第 1 页（页号 0），手机端前端原生翻页后页号 > 0，
-- 此时 get_candidate_at 必须补上 页号 × 页大小 才能取到「显示行」对应的候选。
local function page_and_row(env, seg)
    local ps = page_size(env)
    local sel = highlighted_index(seg)
    if sel < 0 then
        sel = 0
    end
    local zero = math.floor(sel / ps)
    return zero, sel - zero * ps
end

function M.init(env)
    env.help_page_size = nil -- 首次按键时从配置读
end

function M.func(key, env)
    if key:release() then
        return kNoop
    end
    local ctx = env.engine.context
    if not ctx then
        return kNoop
    end
    local base, offset = panel_state(ctx.input)
    if not base then
        return kNoop
    end

    local ps = page_size(env)
    local pages = total_pages(env)

    -- 显示页语义：菜单内页号（0 基）+ 页内行（0 基）；手机端前端自翻页后页号 > 0（见文件头 ⚠️）
    local seg = active_seg(ctx)
    local zero, row = 0, 0
    if seg then
        zero, row = page_and_row(env, seg)
    end
    -- 当前显示页（全局 1 基）= 起始页 + 菜单内页号
    local rows = rows_on_page(env, offset + zero + 1)

    -- 翻页：] /Page_Down 下一页，[ /Page_Up 上一页；页偏编码进输入串（统一归一化为若干个 =）。
    -- 目标页从**当前显示页**推进（而不是从起始页），手机端前端自翻过页后按 = 才不会跳回起始页。
    if PAGE_UP_KEYS[key.keycode] or PAGE_DOWN_KEYS[key.keycode] then
        local dir = PAGE_DOWN_KEYS[key.keycode] and 1 or -1
        local off = offset + zero + dir
        if off < 0 then off = 0 end
        if off > pages - 1 then off = pages - 1 end
        -- 起始页没变但前端已自翻页 → 输入串内容不变，必须强制重建菜单把显示拉回起始页
        replace_input(ctx, base .. string.rep("=", off), off == offset and zero > 0)
        return kAccepted
    end

    -- ↑ / ↓：高亮在显示页首行 / 末行时翻页，其余放行给 selector 移动高亮
    if key.keycode == ARROW_UP or key.keycode == ARROW_DOWN then
        if not seg then
            return kNoop
        end
        if key.keycode == ARROW_DOWN then
            if rows <= 0 or row < rows - 1 then
                return kNoop -- 当页还能往下走 → 交给 selector
            end
            local off = offset + zero + 1
            if off > pages - 1 then
                return kAccepted -- 已是末页末行，吞掉不越界
            end
            replace_input(ctx, base .. string.rep("=", off), zero > 0)
            return kAccepted
        end
        if row > 0 then
            return kNoop -- 当页还能往上走 → 交给 selector
        end
        local off = offset + zero - 1
        if off < 0 then
            return kAccepted -- 已是首页首行，吞掉不越界
        end
        replace_input(ctx, base .. string.rep("=", off), zero > 0)
        return kAccepted
    end

    -- 数字 1~页大小：执行**显示页**第 N 行（绝对下标 = 菜单内页号 × 页大小 + 行号）
    local digit = digit_of(key.keycode)
    if digit then
        if digit > ps or digit > rows then
            return kNoop -- 当页没有该序号，保持原生行为
        end
        if execute_abs(ctx, seg, zero * ps + (digit - 1)) then
            return kAccepted
        end
        return kNoop -- 文档型 / 越界 → 原生「选中并上屏说明文字」
    end

    -- 空格：仅「起始页第 1 页 + 菜单内第 1 行」（即面板总首条 =?）→ 关闭面板（保留原规则）；
    --   其余任意情况（含翻页后各页首行）→ 执行高亮行（触发码 → 替换输入串；文档型 → 原生上屏说明文字）
    -- [0914 十一稿] 用户定稿：翻页后按空格要能执行功能 / 上屏。
    --   ⚠️ 必须加 offset == 0：翻页后菜单从头渲染，zero 恒为 0，单看 zero/row 会把每页首行都误判成总首行。
    if key.keycode == KEY_SPACE then
        if seg then
            if offset == 0 and zero == 0 and row == 0 then
                -- 只有确实是本面板的候选才当「关闭」处理：menu 为空、或混进了别的候选
                -- （如 O 模式漏进来的）时保持放行，别吞掉原生行为。
                local cand = candidate_at(seg, zero * ps)
                if cand and cand.type == "tools" then
                    return close_panel(env)
                end
                return kNoop
            end
            if execute_abs(ctx, seg, zero * ps + row) then
                return kAccepted
            end
        end
        return kNoop
    end

    return kNoop
end

function M.fini(env)
end

return M
