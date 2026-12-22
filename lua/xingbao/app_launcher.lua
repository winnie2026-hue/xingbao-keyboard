-- app_launcher.lua
-- Cross-platform desktop application launcher for Rime.
--
-- Usage:
--   =oc  Calculator
--   =os  System Settings
--   =on  Notes / Notepad
--   =ot  Terminal / Command Prompt
--   =of  Finder / Explorer
--   =od  days.txt
--   =op  dynamic_phrases.txt
--   =ow  phrase frequency ranking
--   =or  original KeyTao6 character lookup
--
-- The app opens as soon as an exact code is typed.
--
-- Windows never runs the command here.  Typing a code only appends one line to
-- _open_queue.txt in the Rime user dir; the resident tools/open_queue.vbs picks
-- it up and launches the process (auto-started via HKCU Run "RimeOpenQueue").
-- Calling os.execute in WeaselServer blocks the whole IME when the child does
-- not exit, which is why the command is handed off instead of run inline.

local M = {}

local kAccepted = 1
local kNoop = 2

M.prefix = "=o"

M.apps = {
    c = {
        code = "c",
        name = "Calculator",
        comment = "open calculator",
        commands = {
            macos = "open -a Calculator",
            windows = 'start "" calc.exe',
        },
    },
    s = {
        code = "s",
        name = "System Settings",
        comment = "open system settings",
        commands = {
            macos = 'open "x-apple.systempreferences:"',
            windows = 'start "" ms-settings:',
        },
    },
    n = {
        code = "n",
        name = "Notes / Notepad",
        comment = "open notes",
        commands = {
            macos = "open -a Notes",
            windows = 'start "" notepad.exe',
        },
    },
    t = {
        code = "t",
        name = "Terminal",
        comment = "open terminal",
        commands = {
            macos = "open -a Terminal",
            windows = 'start "" cmd.exe',
        },
    },
    f = {
        code = "f",
        name = "Finder / Explorer",
        comment = "open file manager",
        commands = {
            macos = "open ~",
            windows = 'start "" explorer.exe',
        },
    },
    -- =od：打开自己的日子表 days.txt。
    -- 命令不在这里执行，只追加到队列文件，由常驻的 open_queue.vbs 拉起进程。
    -- 原因：os.execute 会同步等待子进程，子进程在 WeaselServer 里不退出时输入法就被锁死。
    d = {
        code = "d",
        name = "日子表 days.txt",
        comment = "open days.txt",
        commands = {
            macos = 'open "%FILE%"',
            windows = 'start "" "%FILE%"',
        },
    },
    -- =op：打开动态词库。单引号加词命令早已停用，加词只剩手工改这个文件
    -- （或等上屏满 3 次自动登记到 new_phrase_pending.tsv）。
    p = {
        code = "p",
        name = "动态词库 dynamic_phrases.txt",
        comment = "open dynamic_phrases.txt",
        commands = {
            macos = 'open "%PHRASE%"',
            windows = 'start "" "%PHRASE%"',
        },
    },
    -- =or: open the unmodified offline KeyTao6 character lookup as a separate app window.
    r = {
        code = "r",
        name = "键道6 单字反查",
        comment = "open character lookup",
        commands = { windows = "%REVERSE%" },
    },
    -- =ow：打开本机词频排行榜，不改动原始记录。
    w = {
        code = "w",
        name = "词频排行榜",
        comment = "open phrase frequency ranking",
        commands = {
            windows = 'start "" "%RANK%"',
        },
    },
}

M.order = { "c", "s", "n", "t", "f", "d", "p", "w", "r" }

function M.user_dir()
    local ok, dir = pcall(function() return rime_api.get_user_data_dir() end)
    if not ok or type(dir) ~= "string" or dir == "" then
        return "."
    end
    return (dir:gsub("[/\\]+$", ""))
end

-- 自己的日子表在 Rime 用户目录下（与 dje / jnr 读取的是同一个文件）。
-- 现名 days.txt；旧设备/旧包还叫 anniversaries.txt，谁在就用谁。
function M.days_path()
    local dir = M.user_dir()
    local candidates = { dir .. "/days.txt", dir .. "/anniversaries.txt" }
    for _, path in ipairs(candidates) do
        local ok, f = pcall(io.open, path, "r")
        if ok and f then
            f:close()
            return path
        end
    end
    return candidates[1]
end

-- 兼容旧调用名
M.anniversaries_path = M.days_path

-- 动态词库文件名与 schema 里 dynamic_phrase/store_file 一致。
function M.dynamic_phrase_path()
    return M.user_dir() .. "/dynamic_phrases.txt"
end

-- 待打开队列：lua 只往这里追加一行命令，绝不自己拉起进程。
-- Generate a local-only report on demand; never change the recorder or its file.
function M.frequency_path()
    return M.user_dir() .. "/build/phrase_frequency.html"
end

local function html_escape(value)
    return (tostring(value):gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;"):gsub('"', "&quot;"))
end

function M.write_frequency_report()
    local words, rows, total = {}, {}, 0
    local input = io.open(M.user_dir() .. "/phrase_usage.tsv", "r")
    if input then
        for line in input:lines() do
            local word, code = line:match("^%d%d%d%d%-%d%d%-%d%d %d%d:%d%d:%d%d\t([^\t]+)\t([a-z;']+)%s*$")
            if word and code then
                local entry = words[word]
                if not entry then
                    entry = {word=word, count=0, codes={}}
                    words[word] = entry
                    rows[#rows+1] = entry
                end
                entry.count = entry.count + 1
                entry.codes[code] = (entry.codes[code] or 0) + 1
                total = total + 1
            end
        end
        input:close()
    end
    table.sort(rows, function(a,b)
        if a.count ~= b.count then return a.count > b.count end
        return a.word < b.word
    end)
    local out = assert(io.open(M.frequency_path(), "w"))
    out:write([=[<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>星宝 · 词频排行榜</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{font:16px "Microsoft YaHei",system-ui,sans-serif;color:#172b42;background:#f3f6fa;margin:0}main{max-width:960px;margin:32px auto;padding:24px;background:white;border-radius:14px}h1{margin:0 0 8px}p{color:#526579;line-height:1.6}table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:12px;border-bottom:1px solid #e4e9ef}th{background:#183d62;color:white;position:sticky;top:0}td:nth-child(3){font-weight:700;color:#145c99;font-variant-numeric:tabular-nums}tr:nth-child(even){background:#f6f9fc}code{font-size:14px;overflow-wrap:anywhere}tr:hover{background:#eaf3fc}</style>
<main><h1>星宝 · 词频排行榜</h1>]=])
    out:write("<p>共 ", tostring(#rows), " 个不同词语 · ", tostring(total), " 次记录<br>更新于 ", os.date("%Y-%m-%d %H:%M:%S"), "。按词语合并编码，按次数降序排列。仅统计本机记录的多字词语；数据不上传。</p>")
    out:write("<table><thead><tr><th>排名</th><th>词语</th><th>使用次数</th><th>编码（次数）</th></tr></thead><tbody>")
    for i, row in ipairs(rows) do
        local codes = {}
        for code, n in pairs(row.codes) do codes[#codes+1] = {code=code,count=n} end
        table.sort(codes, function(a,b)
            if a.count ~= b.count then return a.count > b.count end
            return a.code < b.code
        end)
        local display = {}
        for _, c in ipairs(codes) do display[#display+1] = html_escape(c.code) .. " (" .. c.count .. ")" end
        out:write("<tr><td>", i, "</td><td>", html_escape(row.word), "</td><td>", row.count, "</td><td><code>", table.concat(display, " · "), "</code></td></tr>\n")
    end
    if #rows == 0 then out:write('<tr><td colspan="4">暂无可统计的词频记录。</td></tr>') end
    out:write("</tbody></table></main></html>")
    assert(out:close())
    return true
end

function M.open_queue_path()
    return M.user_dir() .. "/_open_queue.txt"
end

function M.enqueue(command)
    if type(command) ~= "string" or command == "" then
        return false
    end
    local ok, f = pcall(io.open, M.open_queue_path(), "a")
    if not ok or not f then
        return false
    end
    local wok = pcall(function()
        f:write(command .. "\n")
        f:close()
    end)
    return wok
end

function M.detect_platform()
    local config = package.config or ""
    if config:sub(1, 1) == "\\" then
        return "windows"
    end

    local ok, pipe = pcall(io.popen, "uname -s 2>/dev/null")
    if ok and pipe then
        local name = pipe:read("*l") or ""
        pipe:close()
        if name == "Darwin" then
            return "macos"
        end
    end

    return "unsupported"
end

function M.lookup(input)
    if type(input) ~= "string" then
        return nil
    end

    local code = input:match("^=o([a-z0-9]+)$")
    if not code then
        return nil
    end

    return M.apps[code]
end

-- Do not launch browser processes from the IME; hand a fixed local path to the queue.
function M.reverse_command()
    local path = M.user_dir():gsub("\\", "/") .. "/tools/keytao6-reverse.html"
    local file = io.open(path, "rb")
    if not file then return nil end
    file:close()
    for _, root in ipairs({os.getenv("ProgramFiles(x86)") or "", os.getenv("ProgramFiles") or ""}) do
        if root ~= "" then
            local edge = root .. "\\Microsoft\\Edge\\Application\\msedge.exe"
            local probe = io.open(edge, "rb")
            if probe then
                probe:close()
                return 'start "" "' .. edge .. '" --app="file:///' .. path .. '" --window-size=960,800'
            end
        end
    end
    return nil
end

function M.command_for(app, platform)
    if not app or not app.commands then
        return nil
    end

    if platform == "darwin" or platform == "mac" then
        platform = "macos"
    elseif platform == "win" then
        platform = "windows"
    end

    if app.code == "r" and platform == "windows" then return M.reverse_command() end
    local command = app.commands[platform]
    if command then
        command = command:gsub("%%FILE%%", M.days_path())
        command = command:gsub("%%PHRASE%%", M.dynamic_phrase_path())
        command = command:gsub("%%RANK%%", function() return M.frequency_path() end)
    end
    return command
end

function M.launch(input, platform, execute_fn)
    local app = M.lookup(input)
    if not app then
        return false, nil, nil, "unknown_code"
    end

    platform = platform or M.detect_platform()
    local command = M.command_for(app, platform)
    if not command then
        return false, app, nil, "unsupported_platform"
    end

    if app.code == "w" and platform == "windows" then
        local ran, written = pcall(M.write_frequency_report)
        if not ran or not written then
            return false, app, command, "report_failed"
        end
    end
    execute_fn = execute_fn or M.enqueue
    local ok = pcall(execute_fn, command)
    if not ok then
        return false, app, command, "execute_failed"
    end

    return true, app, command
end

local function key_to_char(key)
    local ch = key and key.keycode
    if not ch or ch < 0x20 or ch >= 0x7f then
        return nil
    end
    return string.char(ch)
end

function M.processor(key, env)
    -- iOS cannot use desktop launch commands; do not probe or execute there.
    if not package.config or package.config:sub(1, 1) ~= "\\" then
        return kNoop
    end
    if not key or key:release() or key:ctrl() or key:alt() or key:super() then
        return kNoop
    end

    local context = env and env.engine and env.engine.context
    if not context then
        return kNoop
    end
    if context:get_option("ascii_mode") then
        return kNoop
    end

    local ch = key_to_char(key)
    if not ch then
        return kNoop
    end

    -- Processor runs before speller appends the current key.  Launch when
    -- the current key completes a whitelisted code, e.g. input "=o" + "c".
    local next_input = (context.input or "") .. ch
    if not M.lookup(next_input) then
        return kNoop
    end

    local ok = M.launch(next_input)
    if ok then
        context:clear()
        return kAccepted
    end

    return kNoop
end

local function make_candidate(seg, text, comment, quality)
    local cand = Candidate("app_launcher", seg.start, seg._end, text, comment)
    cand.quality = quality or 100000
    return cand
end

function M.translator(input, seg, env)
    if not package.config or package.config:sub(1, 1) ~= "\\" then
        return
    end
    if env and env.engine and env.engine.context:get_option("ascii_mode") then
        return
    end
    if input == M.prefix then
        for i, code in ipairs(M.order) do
            local app = M.apps[code]
            if app then
                yield(make_candidate(seg, M.prefix .. code, "open " .. app.name, 99990 - i))
            end
        end
        return
    end

    local app = M.lookup(input)
    if not app then
        return
    end

    local platform = M.detect_platform()
    local command = M.command_for(app, platform)
    local comment = command and "auto opens when typed" or "unsupported platform"
    yield(make_candidate(seg, "Open: " .. app.name, comment, 100000))
end

function M.func(first, second, third)
    if type(first) == "string" then
        return M.translator(first, second, third)
    end
    return M.processor(first, second)
end

return M

