-- Keep the first candidate object so its learning metadata and rank survive.
-- Equal text covering different input spans must remain separately selectable.
return function(input)
    local seen = {}
    for cand in input:iter() do
        local key = cand.start .. ":" .. cand._end .. ":" .. cand.text
        if cand.text == "" or not seen[key] then
            seen[key] = true
            yield(cand)
        end
    end
end
