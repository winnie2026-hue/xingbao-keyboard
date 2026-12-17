-- Keep single-character candidates from the static dictionary, but ignore
-- their learned user-dictionary copies so personal frequency affects words only.
-- Static table phrases longer than four Chinese characters are hidden; long
-- phrases must be composed by the phonetic translators with full double pinyin.
local table_candidate_types = {
    table = true,
    completion = true,
    user_table = true,
}

local phonetic_candidate_types = {
    phrase = true,
    sentence = true,
    user_phrase = true,
}

local country_names = require("xingbao.country_names")

local blocked_phrases = {
    ["刘晓眼"] = true,
    ["劉曉眼"] = true,
    ["劉曉"] = true,
    ["怪新"] = true,
    ["牛上脑"] = true,
    ["瞻玩"] = true,
    ["研院"] = true,
    ["到私人"] = true,
    ["打给"] = true,
    ["答给"] = true,
    ["大棍"] = true,
    ["打棍"] = true,
    ["大滚"] = true,
    ["大衮"] = true,
    ["睡的"] = true,
    ["那放"] = true,
    ["啦羣"] = true,
    ["啦群"] = true,
    ["斑斑等"] = true,
    ["细鳞"] = true,
    ["溪林"] = true,
    ["惜客"] = true,
    ["希林"] = true,
    ["席林"] = true,
    ["分系"] = true,
}

local defer_after_single = {
    ["说：“"] = "说",
    ["道：“"] = "道",
}

local blocked_at_input = {
    ["ekke"] = { ["试课"] = true },
    ["ebdei"] = { ["睡得"] = true },
}

local function chinese_length(text)
    local count = 0
    for _, cp in utf8.codes(text or "") do
        local is_chinese = (cp >= 0x3400 and cp <= 0x4DBF)
            or (cp >= 0x4E00 and cp <= 0x9FFF)
            or (cp >= 0xF900 and cp <= 0xFAFF)
            or (cp >= 0x20000 and cp <= 0x3134F)
        if not is_chinese then return nil end
        count = count + 1
    end
    return count
end

local function filter(input, env)
    local deferred = {}
    local continuation_tables = {}
    local seen = {}
    local context = env and env.engine and env.engine.context
    local raw_input = context and context.input or ""
    local _, letter_count = raw_input:gsub("[a-z]", "")
    local short_normal_input = letter_count < 10
        and not raw_input:match("^[uv]")
    local input_blocklist = blocked_at_input[raw_input]
    for cand in input:iter() do
        local wrong_phrase = blocked_phrases[cand.text] == true
            or (input_blocklist and input_blocklist[cand.text] == true)
        local text_length = chinese_length(cand.text)
        local long_table_phrase = table_candidate_types[cand.type]
            and text_length and text_length > 4
            and not country_names[cand.text]
        -- One to four characters belong to Xingbao's static tables.  Only a
        -- five-character (10-letter) full-double-pinyin input may use the
        -- sentence translator and its personal learning database.
        local short_phonetic_phrase = short_normal_input
            and phonetic_candidate_types[cand.type]
        -- A corrected character inside an unfinished sentence must remain
        -- selectable. Hide phonetic learned singles only for a standalone input.
        local learned_single = text_length == 1 and (cand.type == "user_table"
            or (cand.type == "user_phrase" and cand.start == 0
                and cand._end == #raw_input))
        if not wrong_phrase and not long_table_phrase and not short_phonetic_phrase
                and not learned_single then
            local anchor = defer_after_single[cand.text]
            -- Once a prefix has been selected, prefer phonetic continuations
            -- for an even-length double-pinyin input. A table completion at
            -- the last syllable would otherwise split native sentence learning.
            local continuation = table_candidate_types[cand.type]
                and cand.start > 0 and cand.start % 2 == 0
                and #raw_input % 2 == 0 and raw_input:match("^[a-z]+$")
            if continuation then
                continuation_tables[#continuation_tables + 1] = cand
            elseif anchor and not seen[anchor] then
                deferred[anchor] = deferred[anchor] or {}
                table.insert(deferred[anchor], cand)
            else
                yield(cand)
                seen[cand.text] = true
                local pending = deferred[cand.text]
                if pending then
                    for _, held in ipairs(pending) do yield(held) end
                    deferred[cand.text] = nil
                end
            end
        end
    end
    for _, anchor in ipairs({ "说", "道" }) do
        for _, held in ipairs(deferred[anchor] or {}) do yield(held) end
    end
    for _, cand in ipairs(continuation_tables) do yield(cand) end
end

return filter
