-- Code first: wkff = [choose 吃饭] Return. No automatic collection.
local M = {}
local prop, marker = "manual_phrase_", "=jc/"
local blocked = { ["刘晓眼"]=true, ["劉曉眼"]=true, ["劉曉"]=true, ["怪新"]=true,
    ["牛上脑"]=true, ["瞻玩"]=true, ["研院"]=true, ["到私人"]=true }
local reserved = {rq=true, eo=true, ej=true, xq=true, nl=true, nylk=true, dje=true, ojd=true}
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
    for _, name in ipairs({"stage", "code", "text", "input", "caret", "index", "error", "pending", "touch"}) do set(ctx, name, "") end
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
    if code:match("^[auv]") or reserved[code] or code:match("^hhh+$") or code:match("^sss+$") then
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
function M.init(env)
    local ctx = env.engine.context
    local ok, translator = pcall(function()
        return Component.Translator(env.engine, "", "table_translator@translator")
    end)
    if ok then env.static = translator end
    env.path = require("xmjd6.dynamic_phrase").core.store_path(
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
                local ok, saved = pcall(require("xmjd6.dynamic_phrase").core.add_phrase, text, code, env.path)
                if ok and saved then
                    clear(ctx)
                    ctx:clear()
                    env.engine:commit_text(text)
                    if package.config:sub(1, 1) == "\\" then
                        local filename = env.engine.schema.config:get_string("phrase_usage/file") or "phrase_usage.tsv"
                        pcall(function()
                            require("xmjd6.phrase_usage").record({input = code,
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
    return 2
end
function M.translator(input, seg, env)
    local ctx = env.engine.context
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
    for cand in translation:iter() do
        if get(ctx, "stage") ~= "word" or cand.type == "manual_phrase_preview" then yield(cand)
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
M._test = {validate = validate, conflicts = conflicts}
return M
