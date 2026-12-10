-- Keep single-character candidates from the static dictionary, but ignore
-- their learned user-dictionary copies so personal frequency affects words only.
-- Static table phrases longer than four Chinese characters are hidden; long
-- phrases must be composed by the phonetic translators with full double pinyin.
local table_candidate_types = {
    table = true,
    completion = true,
    user_table = true,
}

local blocked_phrases = {
    ["刘晓眼"] = true,
    ["劉曉眼"] = true,
    ["劉曉"] = true,
    ["怪新"] = true,
    ["牛上脑"] = true,
    ["瞻玩"] = true,
    ["研院"] = true,
}

local defer_after_single = {
    ["说：“"] = "说",
    ["道：“"] = "道",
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

local function filter(input)
    local deferred = {}
    local seen = {}
    for cand in input:iter() do
        local wrong_phrase = blocked_phrases[cand.text] == true
        local text_length = chinese_length(cand.text)
        local long_table_phrase = table_candidate_types[cand.type]
            and text_length and text_length > 4
        local learned_single = cand.type == "user_table" and text_length == 1
        if not wrong_phrase and not long_table_phrase and not learned_single then
            local anchor = defer_after_single[cand.text]
            if anchor and not seen[anchor] then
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
end

return filter
