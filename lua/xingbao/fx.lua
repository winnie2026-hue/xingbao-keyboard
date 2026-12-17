-- fx.lua — 汇率显示与换算（离线，读 fx_rates.tsv）
--
-- 数据由 tools/update_fx_rates.py 抓取后写到用户目录的 fx_rates.tsv；
-- 输入法本身不联网，读文件时每次重新打开，改完文件立即生效，不需要重新部署。
--
<<<<<<< HEAD
-- 用法（入口是 =hl，等号 + 汇率两个字的首字母）：
--   =hl            列出主要货币对人民币的汇率（带更新日期）
--   =hl100         100 元人民币换多少外币
--   =hl100usd      100 美元换多少人民币及其他主要货币
--   =hl100usd>cny  只换指定目标货币
--
-- 为什么带等号：hl 就是「汇率」的拼音首字母，但裸打两码 hl 被高频字「或」占着，
-- 直触会把「或」挤掉。等号是这套方案里「工具」的统一入口（=1kg、=pw、=od 同族），
-- 这也是唯一能让后面跟数字仍然进编码串的办法——裸打时数字会被当成上屏字符。
local M = {}

local RATES_FILE = "fx_rates.tsv"
-- 文件缺失时的提示不要反复刷屏：仅当输入恰好是 =hl 时给一条说明。
=======
-- 用法（hlr 是三码直触，不用等号；=fx 老写法仍然可用）：
--   hlr            列出主要货币对人民币的汇率（带更新日期）
--   hlr100         100 元人民币换多少外币
--   hlr100usd      100 美元换多少人民币及其他主要货币
--   hlr100usd>cny  只换指定目标货币
--
-- 为什么码是 hlr：两码 fx / hl 都被单字占用（装、庄 / 或），直触会挤掉常用字，
-- 三码 hlr 在全部词库里都是空码。
local M = {}

local RATES_FILE = "fx_rates.tsv"
-- 文件缺失时的提示不要反复刷屏：仅当输入恰好是 =fx 时给一条说明。
>>>>>>> e3dac1795b550824e16b3a4fa774de63b5682c7a
local ORDER = {"USD", "EUR", "JPY", "GBP", "HKD", "AUD", "CAD", "SGD", "KRW", "THB", "TWD", "MYR"}
local NAMES = {
    CNY = "人民币", USD = "美元", EUR = "欧元", JPY = "日元", GBP = "英镑",
    HKD = "港币", AUD = "澳元", CAD = "加元", SGD = "新元", KRW = "韩元",
    THB = "泰铢", TWD = "新台币", MYR = "马币",
}

local function user_dir()
    local ok, dir = pcall(function() return rime_api.get_user_data_dir() end)
    if not ok or type(dir) ~= "string" or dir == "" then return "." end
    return (dir:gsub("[/\\]+$", ""))
end

-- fx_rates.tsv：代码<TAB>中文名<TAB>1 单位合多少人民币<TAB>更新日期
local function load(path)
    local rates, names, date = {}, {}, nil
    local file = io.open(path, "r")
    if not file then return nil end
    for line in file:lines() do
        if line ~= "" and not line:match("^%s*#") then
            local code, name, rate, day = line:match("^(%u%u%u)\t([^\t]*)\t([%d%.]+)\t?(%S*)$")
            if code then
                local value = tonumber(rate)
                if value and value > 0 then
                    rates[code] = value
                    if name and name ~= "" then
                        names[code] = name
                    elseif NAMES[code] then
                        names[code] = NAMES[code]
                    end
                    if day and day ~= "" and not date then date = day end
                end
            end
        end
    end
    file:close()
    if next(rates) == nil then return nil end
    return rates, names, date
end

local function group(int)
    local out = int:reverse():gsub("(%d%d%d)", "%1,"):reverse()
    out = out:gsub("^,", ""):gsub("^-,", "-")
    return out
end

local function fmt(value, decimals)
    if not value then return nil end
    local text = string.format("%." .. tostring(decimals or 2) .. "f", value)
    local int, frac = text:match("^(%-?%d+)%.(%d+)$")
    if not int then return text end
    return group(int) .. "." .. frac
end

local function fmt_rate(value)
    if value >= 1 then return fmt(value, 4) end
    return (string.format("%.6g", value))
end

local function convert(amount, from, to, rates)
    local a, b = rates[from], rates[to]
    if not a or not b then return nil end
    return amount * a / b, a / b
end

local function make(seg, text, comment, quality)
    local cand = Candidate("fx", seg.start, seg._end, text, comment or "")
    cand.quality = quality or 100000
    return cand
end

<<<<<<< HEAD
-- 数据是几天前的：只用来给第一条候选加个"新鲜度"，不参与计算。
-- 用中午 12 点对齐，避开夏令时和跨零点把一天算成 0 或 2 天。
local function days_since(day)
    if not day then return nil end
    local y, m, d = day:match("^(%d%d%d%d)%-(%d%d)%-(%d%d)$")
    if not y then return nil end
    local then_time = os.time({ year = tonumber(y), month = tonumber(m), day = tonumber(d), hour = 12 })
    local now_time = os.time({
        year = tonumber(os.date("%Y")), month = tonumber(os.date("%m")),
        day = tonumber(os.date("%d")), hour = 12,
    })
    if not then_time or not now_time then return nil end
    return math.floor((now_time - then_time) / 86400 + 0.5)
end

local function freshness(day)
    local age = days_since(day)
    if not age then return "" end
    if age <= 0 then return " · 今天的数据" end
    if age == 1 then return " · 1 天前" end
    if age < 7 then return " · " .. age .. " 天前" end
    return " · 已过期 " .. age .. " 天，电脑上双击 tools 里的 更新汇率.bat 刷新"
end

local function list_rates(input, seg, rates, names, date, path)
    yield(make(seg, "汇率 " .. (date or ""),
        "换算式：=hl100usd；数据 " .. RATES_FILE .. freshness(date), 99999))
=======
local function list_rates(input, seg, rates, names, date, path)
    yield(make(seg, "汇率 " .. (date or ""), "换算式：=hlr100usd（也可用 =fx100usd）；数据 " .. RATES_FILE, 99999))
>>>>>>> e3dac1795b550824e16b3a4fa774de63b5682c7a
    local index = 0
    for _, code in ipairs(ORDER) do
        if rates[code] then
            index = index + 1
            yield(make(seg, code .. " " .. fmt_rate(rates[code]),
                "1 " .. (names[code] or code) .. " = " .. fmt_rate(rates[code]) .. " 元 · " .. (date or ""),
                100000 - index))
        end
    end
end

local function convert_pair(amount, from, to, seg, rates, names, date)
    local value, rate = convert(amount, from, to, rates)
    if not value then return end
    yield(make(seg, fmt(value, 2) .. " " .. to,
        fmt(amount, 2) .. " " .. (names[from] or from) .. " → " .. (names[to] or to) ..
        " · 1 " .. from .. " = " .. fmt_rate(rate) .. " " .. to .. " · " .. (date or ""), 100000))
end

local function hint_missing(seg, path)
    yield(make(seg, "还没有汇率数据", "运行 tools/update_fx_rates.py 生成 " .. RATES_FILE, 100000))
end

local function convert_one(amount, from, seg, rates, names, date)
    local shown = 0
    for _, code in ipairs({"CNY", "USD", "EUR", "JPY", "GBP", "HKD"}) do
        if shown < 5 and code ~= from and rates[code] then
            convert_pair(amount, from, code, seg, rates, names, date)
            shown = shown + 1
        end
    end
end

function M.translator(input, seg, env)
<<<<<<< HEAD
    local rest = input:match("^=hl(.*)$")
=======
    local rest = input:match("^hlr(.*)$")
    if not rest then rest = input:match("^=hlr(.*)$") end
    if not rest then rest = input:match("^=fx(.*)$") end
>>>>>>> e3dac1795b550824e16b3a4fa774de63b5682c7a
    if not rest then return end

    local path = M.override_path or (user_dir() .. "/" .. RATES_FILE)
    local rates, names, date = load(path)
    if not rates then
        if rest == "" then hint_missing(seg, path) end
        return
    end

    -- hlr100usd>cny：指定目标货币
    local amount_text, from_code, to_code = rest:match("^([%d%.]+)(%a*)>(%a*)$")
    if amount_text then
        local amount = tonumber(amount_text)
        local from = string.upper(from_code ~= "" and from_code or "CNY")
        local target = string.upper(to_code)
        if amount and target ~= "" and rates[from] and rates[target] then
            convert_pair(amount, from, target, seg, rates, names, date)
            return
        end
        if amount then convert_one(amount, from, seg, rates, names, date) end
        return
    end

    -- hlr100 / hlr100usd：默认按人民币或指定货币换算成主要货币
    local plain_text, plain_code = rest:match("^([%d%.]+)(%a*)$")
    if plain_text then
        local amount = tonumber(plain_text)
        local from = string.upper(plain_code ~= "" and plain_code or "CNY")
        if not amount or not rates[from] then return end
        convert_one(amount, from, seg, rates, names, date)
        return
    end

    if rest == "" then list_rates(input, seg, rates, names, date, path) end
end

M._test = {load = load, convert = convert, fmt = fmt}
M.func = M.translator
return M
