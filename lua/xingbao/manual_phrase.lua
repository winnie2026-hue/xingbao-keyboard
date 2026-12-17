-- Code first: wkff = [choose 吃饭] Return. No automatic collection.
-- 2026-12-17 功能二：正常输入态、有字母编码、该编码下有动态词时按 - 进入删除态，
--   只列该编码下的动态词，回车删除、Esc/退格取消；静态词一律不可删。
local M = {}
local prop, marker, del_marker = "manual_phrase_", "=jc/", "=sc/"
local blocked = { ["刘晓眼"]=true, ["劉曉眼"]=true, ["劉曉"]=true, ["怪新"]=true,
    ["牛上脑"]=true, ["瞻玩"]=true, ["研院"]=true, ["到私人"]=true }
-- 2026-12-17：rq/eo/ej/xq/nl/nylk/dje/jnr 这类“直接输入就触发”的功能码不再拦截加词。
-- 它们不带 `=` 前缀，和 `=fx` 这类命令不是一类；加词后功能候选不会被吞掉，
-- 只是排在自己加的词后面（真实引擎验证：dje 下“测试词”第1位，其后仍是倒计时各条目）。
local function get(ctx, name) return ctx:get_property(prop .. name) or "" end
local function set(ctx, name, value) ctx:set_property(prop .. name, tostring(value or "")) end
local function length(text)
    local n = 0
    for _, cp in utf8.codes(text) do
        if not ((cp >= 0x3400 and cp <= 0x9fff) or (cp >= 0xf900 and cp <= 0xfaff)
            or (cp >= 0x20000 and cp <= 0x3134f)) then return nil end
        n = n + 1
    end
    return n
end
local function clear(ctx)
    for _, name in ipairs({"stage", "code", "text", "input", "caret", "index", "error",
                           "pending", "touch", "notice"}) do set(ctx, name, "") end
end
local function restore(ctx)
    local input, caret, index = get(ctx, "input"), tonumber(get(ctx, "caret")), tonumber(get(ctx, "index"))
    clear(ctx)
    ctx.input = input
    if caret then ctx.caret_pos = caret end
    local seg = ctx.composition:back()
    if seg and index then seg.selected_index = index end
end
local function conflicts(code, env)
    local names, single = {}, false
    local seg = Segment(0, #code)
    seg.tags = Set({"abc"})
    local translation = env.static:query(code, seg)
    if translation then
        for cand in translation:iter() do
            if cand.type == "completion" then break end
            if cand._end == #code then
                if length(cand.text) == 1 then single = true end
                if #names < 4 then names[#names + 1] = cand.text end
            end
        end
    end
    return single, names
end
local function validate(text, code, env)
    local n = length(text)
    if not n or n < 2 then return "请选出至少两个汉字，再回车保存" end
    if blocked[text] then return "此词已被永久禁止" end
    if not code:match("^[a-z]+$") or #code < 2 then return "编码须为至少两个小写字母" end
    if code:match("^[auv]") or code:match("^hhh+$") or code:match("^sss+$") then
        return "该编码已有功能入口，请取消后换编码"
    end
    if n >= 5 and #code ~= n * 2 then return "五字及以上须用完整双拼，共" .. (n * 2) .. "码" end
    if not env.static then return "静态词库检查不可用，暂不保存" end
    local ok, single = pcall(conflicts, code, env)
    if not ok then return "无法检查单字编码，暂不保存" end
    if single then return "该编码已有单字，请取消后补形码" end
end
local function piece(cand)
    if cand and cand.type == "manual_phrase_piece" then return cand.comment:match("^(.-)\t(%d+)\t") end
end
local function collect(ctx, cand)
    local text, ending = piece(cand)
    if not text or not length(text) or cand.start ~= 0 then return false end
    set(ctx, "text", get(ctx, "text") .. text)
    set(ctx, "error", "")
    set(ctx, "pending", (ctx.input or ""):sub(tonumber(ending) + 1):gsub("^ +", ""))
    return true
end
local function collect_key(ctx, cand)
    if not collect(ctx, cand) then return false end
    local rest = get(ctx, "pending")
    set(ctx, "pending", "")
    ctx.input = rest ~= "" and rest or marker
    return true
end
local function begin(ctx, code)
    set(ctx, "input", ctx.input)
    set(ctx, "caret", ctx.caret_pos)
    local seg = ctx.composition:back()
    set(ctx, "index", seg and seg.selected_index or 0)
    set(ctx, "stage", "word")
    set(ctx, "code", code)
    set(ctx, "text", "")
    set(ctx, "error", "")
    ctx.input = marker
end

-- ════════════════════════════════════════════════════════════════════
-- 删除态（stage = "del"，marker = "=sc/"）
--   只在「正常输入态 + 有字母编码 + 该编码下确实有动态词」时由 - 进入。
--   候选正文为空、显示文字放 comment：任何误触都不会把词送进应用。
-- ════════════════════════════════════════════════════════════════════
local function dynamic_core()
    local ok, mod = pcall(require, "xingbao.dynamic_phrase")
    if ok and mod and mod.core then return mod.core end
    return nil
end
local function begin_delete(ctx, code)
    set(ctx, "input", ctx.input)
    set(ctx, "caret", ctx.caret_pos)
    local seg = ctx.composition:back()
    set(ctx, "index", seg and seg.selected_index or 0)
    set(ctx, "stage", "del")
    set(ctx, "code", code)
    set(ctx, "text", "")
    set(ctx, "error", "")
    set(ctx, "notice", "")
    ctx.input = del_marker
end
local function pending_path_of(env)
    local dir = tostring(env.path or ""):match("^(.*)[/\\][^/\\]*$")
    if not dir then return nil end
    return dir .. "/new_phrase_pending.tsv"
end
-- 删掉动态词时同步剔除待加清单，免得刚删又被自动升级进静态库。
local function remove_pending(text, code, env)
    local path = pending_path_of(env)
    if not path then return false end
    local file = io.open(path, "r")
    if not file then return false end
    local kept, changed = {}, false
    for line in file:lines() do
        local t, c = line:match("^(.-)\t(.-)\t")
        if t == text and c == code then changed = true else kept[#kept + 1] = line end
    end
    file:close()
    if not changed then return false end
    local out = io.open(path, "w")
    if not out then return false end
    for _, line in ipairs(kept) do out:write(line, "\n") end
    out:close()
    return true
end
-- 静态库里还有同名词时，必须说清「只删了动态词」，否则用户以为没删掉。
local function static_has(text, code, env)
    if not env.static then return false end
    local ok, found = pcall(function()
        local seg = Segment(0, #code)
        seg.tags = Set({"abc"})
        local translation = env.static:query(code, seg)
        if not translation then return false end
        for cand in translation:iter() do
            if cand.type == "completion" then break end
            if cand.text == text then return true end
        end
        return false
    end)
    return ok and found == true
end
local function item_count(seg)
    local n = 0
    for i = 0, 49 do
        local cand = seg:get_candidate_at(i)
        if not cand then break end
        if cand.type == "manual_phrase_delete_item" then n = n + 1 end
    end
    return n
end
local function move_selection(ctx, delta)
    local seg = ctx.composition:back()
    if not seg then return 1 end
    local n = item_count(seg)
    if n == 0 then return 1 end
    local current = seg.selected_index or 0
    if current >= n then current = -1 end
    local target = (current + delta) % n
    seg.selected_index = target
    ctx:refresh_non_confirmed_composition()
    return 1
end
local function select_in_page(ctx, position)
    local seg = ctx.composition:back()
    if not seg then return 1 end
    local base = math.floor((seg.selected_index or 0) / 5) * 5
    local index = base + position - 1
    local cand = seg:get_candidate_at(index)
    if cand and cand.type == "manual_phrase_delete_item" then
        seg.selected_index = index
        ctx:refresh_non_confirmed_composition()
    end
    return 1
end
local function delete_selected(ctx, env)
    local cand = ctx:get_selected_candidate()
    if not cand or cand.type ~= "manual_phrase_delete_item" then
        set(ctx, "notice", "先用空格或数字选中要删的动态词，再回车")
        ctx:refresh_non_confirmed_composition()
        return 1
    end
    local text, code = cand.comment:match("^(.-)\t(.-)\t")
    if not text or text == "" or not code or code == "" then return 1 end
    local core = dynamic_core()
    local ok, message, removed = false, "动态词库不可用", 0
    if core then ok, message, removed = pcall(core.delete_phrase, text, code, env.path) end
    remove_pending(text, code, env)
    local notice
    if not ok then
        notice = "删除失败：" .. tostring(message)
    elseif (tonumber(removed) or 0) == 0 then
        notice = "未找到该动态词：" .. text
    else
        notice = "已删除动态词：" .. text
        if static_has(text, code, env) then
            notice = notice .. "（仅删除动态词，静态库仍有同名词）"
        end
    end
    set(ctx, "notice", notice)
    set(ctx, "error", "")
    local remaining = 0
    if core then
        local ok_lookup, entries = pcall(core.lookup, code, env.path)
        if ok_lookup and entries then remaining = #entries end
    end
    if remaining == 0 then
        notice = notice .. "；该编码已无动态词，Esc 回到编码"
        set(ctx, "notice", notice)
    end
    ctx.input = del_marker
    ctx:refresh_non_confirmed_composition()
    return 1
end
local function delete_key(key, ctx, env)
    local k = key.keycode
    if k == 0xff1b then restore(ctx); ctx:refresh_non_confirmed_composition(); return 1 end
    if k == 0xffe1 or k == 0xffe2 then return 2 end
    if key:ctrl() or key:alt() or key:super() then return 1 end
    if k == 0xff0d then return delete_selected(ctx, env) end
    if k == 0xff08 then restore(ctx); ctx:refresh_non_confirmed_composition(); return 1 end
    -- 空格与 1–5 只移动高亮，绝不提交。
    if k == 0x20 then return move_selection(ctx, 1) end
    if k >= 0x31 and k <= 0x35 then return select_in_page(ctx, k - 0x30) end
    -- 方向键与方括号翻页照常交给 Rime。
    if (k >= 0xff50 and k <= 0xff57) or k == 0x5b or k == 0x5d or k == 0x27 then return 2 end
    -- 其他键：退出删除态、还原原编码，不把这一键吃掉下一半。
    restore(ctx)
    ctx:refresh_non_confirmed_composition()
    return 1
end

function M.init(env)
    local ctx = env.engine.context
    local ok, translator = pcall(function()
        return Component.Translator(env.engine, "", "table_translator@translator")
    end)
    if ok then env.static = translator end
    env.path = require("xingbao.dynamic_phrase").core.store_path(
        env.engine.schema.config:get_string("dynamic_phrase/store_file") or "dynamic_phrases.txt")
    -- Empty candidate bodies make touch selection collect text without sending it
    -- to the application. Rebuild the remaining input on the next key, after
    -- Rime finishes clearing this composition.
    if get(ctx, "connected") == "" then
        set(ctx, "connected", "1")
        env.commit_connection = ctx.commit_notifier:connect(function(context)
            if get(context, "stage") == "word" then
                local cand = context:get_selected_candidate()
                if collect(context, cand) or (cand and cand.type == "manual_phrase_preview") then
                    set(context, "touch", "1")
                end
            end
        end)
        env.update_connection = ctx.update_notifier:connect(function(context)
            if context.input == "" and get(context, "stage") == "word" and get(context, "touch") == "1" then
                set(context, "touch", "")
                local rest = get(context, "pending")
                set(context, "pending", "")
                context.input = rest ~= "" and rest or marker
            end
        end)
        env.option_connection = ctx.option_update_notifier:connect(function(context, name)
            if name == "ascii_mode" and get(context, "stage") ~= "" then restore(context) end
        end)
    end
end
function M.fini(env)
    if env.commit_connection then
        env.commit_connection:disconnect()
        env.option_connection:disconnect()
        env.update_connection:disconnect()
        set(env.engine.context, "connected", "")
    end
end
function M.processor(key, env)
    local ctx = env.engine.context
    if key:release() then return 2 end
    local stage, input = get(ctx, "stage"), ctx.input or ""
    if ctx:get_option("ascii_mode") then return 2 end
    if stage == "del" then
        if input == "" then restore(ctx); return 1 end
        return delete_key(key, ctx, env)
    end
    if stage ~= "" then
        if input == "" then
            local rest = get(ctx, "pending")
            set(ctx, "pending", "")
            ctx.input = rest ~= "" and rest or marker
            input = ctx.input
        end
        if key.keycode == 0xff1b then restore(ctx); return 1 end
        -- Shift still reaches ascii_composer; its option notifier cancels entry.
        if key.keycode == 0xffe1 or key.keycode == 0xffe2 then return 2 end
        if key:ctrl() or key:alt() or key:super() then return 1 end
        if stage == "code" then
            if key.keycode == 0x20 or key.keycode == 0x3d or key.keycode == 0xff0d then
                set(ctx, "code", input:sub(#marker + 1))
                set(ctx, "stage", "word")
                ctx.input = marker
            elseif key.keycode >= 0x61 and key.keycode <= 0x7a then
                ctx.input = input .. string.char(key.keycode)
            elseif key.keycode == 0xff08 then
                if input == marker then restore(ctx) else ctx.input = input:sub(1, -2) end
            end
            return 1
        end
        if key.keycode == 0xff0d then
            if input ~= marker then
                if not collect_key(ctx, ctx:get_selected_candidate()) or ctx.input ~= marker then return 1 end
            end
            local text, code = get(ctx, "text"), get(ctx, "code")
            local err = validate(text, code, env)
            if not err then
                local ok, saved = pcall(require("xingbao.dynamic_phrase").core.add_phrase, text, code, env.path)
                if ok and saved then
                    clear(ctx)
                    ctx:clear()
                    env.engine:commit_text(text)
                    if package.config:sub(1, 1) == "\\" then
                        local filename = env.engine.schema.config:get_string("phrase_usage/file") or "phrase_usage.tsv"
                        pcall(function()
                            require("xingbao.phrase_usage").record({input = code,
                                get_commit_text = function() return text end},
                                {usage_path = rime_api.get_user_data_dir() .. "/" .. filename})
                        end)
                    end
                    local state = _G.__dynamic_phrase_state
                    if state and state.commit_history then
                        table.insert(state.commit_history, text)
                        if #state.commit_history > 50 then table.remove(state.commit_history, 1) end
                    end
                    return 1
                end
                err = "保存失败，原词仍保留；可重试或退格取消"
            end
            set(ctx, "error", err)
            ctx:refresh_non_confirmed_composition()
            return 1
        end
        if key.keycode == 0x20 then collect_key(ctx, ctx:get_selected_candidate()); return 1 end
        if key.keycode >= 0x31 and key.keycode <= 0x35 then
            local seg = ctx.composition:back()
            if seg then
                local index = math.floor(seg.selected_index / 5) * 5 + key.keycode - 0x31
                collect_key(ctx, seg:get_candidate_at(index))
            end
            return 1
        end
        if key.keycode == 0xff08 and input == marker then
            local text = get(ctx, "text")
            if text == "" then restore(ctx) else
                set(ctx, "text", text:sub(1, (utf8.offset(text, -1) or 1) - 1))
                set(ctx, "error", "")
                ctx:refresh_non_confirmed_composition()
            end
            return 1
        end
        if key.keycode >= 0x61 and key.keycode <= 0x7a then
            if input == marker then ctx.input = string.char(key.keycode); return 1 end
            return 2
        end
        -- Keep candidate navigation and Rime's backspace; swallow other punctuation/tools.
        if key.keycode == 0xff08 or (key.keycode >= 0xff50 and key.keycode <= 0xff57)
            or key.keycode == 0x5b or key.keycode == 0x5d or key.keycode == 0x27 then return 2 end
        return 1
    end
    if key:ctrl() or key:alt() or key:super() then return 2 end
    if input == "=jc" and (key.keycode == 0x20 or key.keycode == 0xff0d) then
        begin(ctx, "")
        set(ctx, "stage", "code")
        ctx:refresh_non_confirmed_composition()
        return 1
    end
    -- No candidate is required: the original code may currently mean a single
    -- character or nothing. The user supplies the desired word in the next step.
    if key.keycode == 0x3d and input:match("^[a-z][a-z ']*$") then
        begin(ctx, input:gsub("[ ']", ""))
        return 1
    end
    -- - 删除动态词：该编码下没有动态词就不拦，照常出标点（- 仍是「、」）。
    if key.keycode == 0x2d and input:match("^[a-z][a-z ']*$") then
        local code = input:gsub("[ ']", "")
        local core = dynamic_core()
        local ok, entries = false, nil
        if core then ok, entries = pcall(core.lookup, code, env.path) end
        if ok and entries and #entries > 0 then
            begin_delete(ctx, code)
            ctx:refresh_non_confirmed_composition()
            return 1
        end
        return 2
    end
    return 2
end
function M.translator(input, seg, env)
    local ctx = env.engine.context
    if input:sub(1, #del_marker) == del_marker and get(ctx, "stage") == "del" then
        local code = get(ctx, "code")
        local core = dynamic_core()
        local entries = {}
        if core then
            local ok, list = pcall(core.lookup, code, env.path)
            if ok and list then entries = list end
        end
        local i = 0
        for _, entry in ipairs(entries) do
            i = i + 1
            local cand = Candidate("manual_phrase_delete_item", seg.start, seg._end, "",
                entry.text .. "\t" .. entry.code .. "\t动态词·回车删除")
            cand.quality = 100000000 - i
            yield(cand)
        end
        local notice = get(ctx, "notice")
        if notice ~= "" then
            local status = Candidate("manual_phrase_delete_status", seg.start, seg._end, "", notice)
            status.quality = 100000000 - #entries - 5
            yield(status)
        end
        return
    end
    if input == "=jc" and get(ctx, "stage") == "" then
        yield(Candidate("manual_phrase_help", seg.start, seg._end, "", "空格开始：先填编码，按 = 后输入词组，回车保存"))
    elseif input:sub(1, #marker) == marker and get(ctx, "stage") ~= "" then
        local label = get(ctx, "stage") == "code" and ("输入编码：" .. input:sub(#marker + 1))
            or (get(ctx, "code") .. "＝" .. get(ctx, "text"))
        local hint = get(ctx, "error")
        if hint == "" then hint = "空格/点选选字；回车保存并上屏；Esc或删空后退格取消" end
        local cand = Candidate("manual_phrase_preview", seg.start, seg._end, "", label .. "　" .. hint)
        cand.preedit, cand.quality = label, 100000000
        yield(cand)
    end
end
function M.filter(translation, env)
    local ctx = env.engine.context
    local stage = get(ctx, "stage")
    if stage == "del" then
        -- 删除态只放行删除项与提示行，挡掉工具类噪声候选。
        for cand in translation:iter() do
            if cand.type == "manual_phrase_delete_item" or cand.type == "manual_phrase_delete_status" then
                yield(cand)
            end
        end
        return
    end
    for cand in translation:iter() do
        if stage ~= "word" or cand.type == "manual_phrase_preview" then yield(cand)
        elseif length(cand.text) and length(cand.text) > 0 then
            -- Let a frontend tap finish this empty composition even for a prefix
            -- candidate. The original end offset preserves the unselected suffix.
            local wrapped = Candidate("manual_phrase_piece", cand.start, #(ctx.input or ""), "",
                cand.text .. "\t" .. cand._end .. "\t" .. get(ctx, "code") .. "＝" .. get(ctx, "text") .. "；回车保存")
            wrapped.preedit, wrapped.quality = cand.preedit, cand.quality
            yield(wrapped)
        end
    end
end
function M.func(a, b, c)
    if type(a) == "string" then return M.translator(a, b, c) end
    if a and a.keycode then return M.processor(a, b) end
    return M.filter(a, b)
end
M._test = {validate = validate, conflicts = conflicts, static_has = static_has}
return M
