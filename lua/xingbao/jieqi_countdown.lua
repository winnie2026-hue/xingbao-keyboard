-- jieqi_countdown.lua
-- 候选文本恰好是二十四节气名或节日名时，追加倒计时小字。
-- 节气用平均公历日期；节日用本地查表（2025-2035）。不依赖 shijian_impl.lua。
-- 已挂载在原 schema 的 filters 里，改本文件即生效，无需改方案。

local JIEQI_DATES = {
  {name="立春",  mon=2,  day=4},
  {name="雨水",  mon=2,  day=19},
  {name="惊蛰",  mon=3,  day=6},
  {name="春分",  mon=3,  day=21},
  {name="清明",  mon=4,  day=5},
  {name="谷雨",  mon=4,  day=20},
  {name="立夏",  mon=5,  day=6},
  {name="小满",  mon=5,  day=21},
  {name="芒种",  mon=6,  day=6},
  {name="夏至",  mon=6,  day=21},
  {name="小暑",  mon=7,  day=7},
  {name="大暑",  mon=7,  day=23},
  {name="立秋",  mon=8,  day=8},
  {name="处暑",  mon=8,  day=23},
  {name="白露",  mon=9,  day=8},
  {name="秋分",  mon=9,  day=23},
  {name="寒露",  mon=10, day=8},
  {name="霜降",  mon=10, day=24},
  {name="立冬",  mon=11, day=7},
  {name="小雪",  mon=11, day=22},
  {name="大雪",  mon=12, day=7},
  {name="冬至",  mon=12, day=22},
  {name="小寒",  mon=1,  day=6},
  {name="大寒",  mon=1,  day=20},
}

local JIEQI_MAP = {}
for _, jq in ipairs(JIEQI_DATES) do
  JIEQI_MAP[jq.name] = jq
end

-- 公历固定节日
local FIXED = {
  ["元旦"]   = {1, 1},
  ["情人节"] = {2, 14},
  ["劳动节"] = {5, 1},
  ["儿童节"] = {6, 1},
  ["国庆节"] = {10, 1},
  ["国庆"]   = {10, 1},
  ["圣诞节"] = {12, 25},
}

-- 每年变动的节日（农历换算结果，2025-2035）
local MOVING = {
  ["春节"] = {
    [2025]={1,29}, [2026]={2,17}, [2027]={2,6},  [2028]={1,26}, [2029]={2,13},
    [2030]={2,3},  [2031]={1,23}, [2032]={2,11}, [2033]={1,31}, [2034]={2,19},
    [2035]={2,8},
  },
  ["除夕"] = {
    [2025]={1,28}, [2026]={2,16}, [2027]={2,5},  [2028]={1,25}, [2029]={2,12},
    [2030]={2,2},  [2031]={1,22}, [2032]={2,10}, [2033]={1,30}, [2034]={2,18},
    [2035]={2,7},
  },
  ["端午"] = {
    [2025]={5,31}, [2026]={6,19}, [2027]={6,9},  [2028]={5,28}, [2029]={6,16},
    [2030]={6,5},  [2031]={6,24}, [2032]={6,12}, [2033]={6,1},  [2034]={6,20},
    [2035]={6,10},
  },
  ["中秋节"] = {
    [2025]={10,6}, [2026]={9,25}, [2027]={9,15}, [2028]={10,3}, [2029]={9,22},
    [2030]={9,12}, [2031]={10,1}, [2032]={9,19}, [2033]={9,8},  [2034]={9,27},
    [2035]={9,16},
  },
  ["中秋"] = {
    [2025]={10,6}, [2026]={9,25}, [2027]={9,15}, [2028]={10,3}, [2029]={9,22},
    [2030]={9,12}, [2031]={10,1}, [2032]={9,19}, [2033]={9,8},  [2034]={9,27},
    [2035]={9,16},
  },
}

local M = {}
local cache_date, cache = nil, {}

local function reset_cache()
  local today_str = os.date("%Y%m%d")
  if cache_date ~= today_str then
    cache_date, cache = today_str, {}
  end
end

local function days_to_jieqi(name)
  local jq = JIEQI_MAP[name]
  if not jq then return nil end
  local year = os.date("*t").year
  local now = os.time()
  local best
  for _, y in ipairs({year - 1, year, year + 1}) do
    local t = os.time({year=y, month=jq.mon, day=jq.day, hour=12})
    local diff = math.floor((t - now) / 86400 + 0.5)
    if diff >= 0 and (best == nil or diff < best) then best = diff end
  end
  return best
end

local function days_to_jieri(name)
  local year = os.date("*t").year
  local now = os.time()
  local best
  for _, y in ipairs({year - 1, year, year + 1}) do
    local md = FIXED[name]
    if not md then
      local tbl = MOVING[name]
      md = tbl and tbl[y]
    end
    if md then
      local t = os.time({year=y, month=md[1], day=md[2], hour=12})
      local diff = math.floor((t - now) / 86400 + 0.5)
      if diff >= 0 and (best == nil or diff < best) then best = diff end
    end
  end
  return best
end

function M.func(input, env)
  reset_cache()
  for cand in input:iter() do
    local text = cand.text
    local matched, days = nil, nil
    local expanded = false

    -- 「节气」二字：展开成全年二十四节气，按距离今天由近到远
    if text == "节气" then
      yield(cand)                       -- 第一候选永远是「节气」本身
      local list = {}
      for _, jq in ipairs(JIEQI_DATES) do
        local d = cache["jq:" .. jq.name]
        if d == nil then
          d = days_to_jieqi(jq.name) or -1
          cache["jq:" .. jq.name] = d
        end
        if d >= 0 then table.insert(list, { name = jq.name, days = d }) end
      end
      table.sort(list, function(a, b) return a.days < b.days end)
      for i, item in ipairs(list) do
        local tip = item.days == 0 and "< 今天" or ("< " .. item.days .. "天")
        yield(Candidate("jqlist" .. i, cand.start, cand._end, item.name, tip))
      end
      expanded = true

    -- 「节日」二字：展开成所有节日，按距离今天由近到远
    elseif text == "节日" then
      yield(cand)                       -- 第一候选永远是「节日」本身
      local list, seen = {}, {}
      local function add(name)
        if seen[name] then return end
        seen[name] = true
        local d = cache["jr:" .. name]
        if d == nil then
          d = days_to_jieri(name) or -1
          cache["jr:" .. name] = d
        end
        if d >= 0 then table.insert(list, { name = name, days = d }) end
      end
      for name in pairs(FIXED) do add(name) end
      for name in pairs(MOVING) do add(name) end
      table.sort(list, function(a, b)
        if a.days ~= b.days then return a.days < b.days end
        return a.name < b.name
      end)
      for i, item in ipairs(list) do
        local tip = item.days == 0 and "< 今天" or ("< " .. item.days .. "天")
        yield(Candidate("jrlist" .. i, cand.start, cand._end, item.name, tip))
      end
      expanded = true
    end

    if not expanded then
      -- 纯节气名 / "节气名 YYYY-MM-DD"
      if JIEQI_MAP[text] then
        matched = text
      else
        local name = text:match("^(.-)%s+%d%d%d%d%-%d%d%-%d%d$")
        if name and JIEQI_MAP[name] then matched = name end
      end

    if matched then
      days = cache["jq:" .. matched]
      if days == nil then
        days = days_to_jieqi(matched) or -1
        cache["jq:" .. matched] = days
      end
    elseif FIXED[text] or MOVING[text] then
      matched = text
      days = cache["jr:" .. matched]
      if days == nil then
        days = days_to_jieri(matched) or -1
        cache["jr:" .. matched] = days
      end
    end

      if matched and days and days >= 0 then
        local tip = days == 0 and "< 今天" or ("< " .. days .. "天")
        local orig = cand.comment or ""
        local comment = orig ~= "" and (orig .. " " .. tip) or tip
        yield(Candidate("cd" .. matched, cand.start, cand._end, text, comment))
      else
        yield(cand)
      end
    end
  end
end

return M
