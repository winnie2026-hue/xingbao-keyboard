-- Isolated check only. Desktop launch calls are intercepted, never executed.
local M = {}
function M.init(env)
    local dir = rime_api.get_user_data_dir():gsub("[/\\]+$", "") .. "/"
    assert(io.open(dir .. "ISOLATED_TEST_ONLY", "r")):close()
    local manual = require("xmjd6.manual_phrase")
    local empty = {static = {query = function() end}}
    assert(manual._test.validate("吃饭", "wkff", empty) == nil)
    assert(manual._test.validate("刘晓眼", "lxyo", empty))
    assert(manual._test.validate("一二三四五", "ffff", empty))
    assert(manual._test.validate("一二三四五", "ykeysjskwj", empty) == nil)
    assert(manual._test.validate("吃饭", "rq", empty))
    assert(manual._test.validate("吃饭", "uni", empty))
    local core = require("xmjd6.dynamic_phrase").core
    local path = dir .. "atomic_probe.txt"
    assert(core.save_entries({{text="原词", code="oldcode"}}, path))
    local function read(path)
        local file = assert(io.open(path, "rb"))
        local data = file:read("*a"); file:close(); return data
    end
    local before, rename, calls = read(path), os.rename, 0
    os.rename = function(a, b)
        calls = calls + 1
        if calls == 2 then return nil, "isolated replacement failure" end
        return rename(a, b)
    end
    local ran, saved = pcall(core.save_entries, {{text="新词", code="newcode"}}, path)
    os.rename = rename
    assert(ran and not saved and read(path) == before, "Rename failure did not restore original")
    local platform = package.config
    package.config = "/\n;\n?\n!\n-\n"
    local phone_ok, phone_saved = pcall(core.add_phrase, "手机词", "ejjkck", path)
    package.config = platform
    assert(phone_ok and phone_saved, "Non-Windows phrase saving was disabled")
    assert(core.add_phrase("手机词", "ejjkck", path))
    assert(#core.load_entries_uncached(path) == 2, "Duplicate creation added a duplicate row")
    local launcher = require("xmjd6.app_launcher")
    local help = require("xmjd6.help_panel")
    local original_execute, original_popen = os.execute, io.popen
    local original_config, original_yield = package.config, yield
    local calls, cleared, english = {}, false, false
    local fake_env = {engine = {context = {
        input = "=o",
        get_option = function() return english end,
        clear = function() cleared = true end,
    }}}
    local key = {keycode = string.byte("c"),
        release = function() return false end, ctrl = function() return false end,
        alt = function() return false end, super = function() return false end}
    local ok, err = pcall(function()
        os.execute = function(command) calls[#calls + 1] = command return 0 end
        io.popen = function() error("Unexpected platform probe") end
        package.config = "\\\n;\n?\n!\n-\n"
        assert(launcher.processor(key, fake_env) == 1)
        assert(#calls == 1 and calls[1]:find("calc.exe", 1, true) and cleared)
        for _, code in ipairs({"c", "l", "s", "n", "t", "f"}) do
            assert(launcher.command_for(launcher.lookup("=o" .. code), "windows"))
        end
        english = true
        assert(launcher.processor(key, fake_env) == 2 and #calls == 1)
        english = false
        package.config = "/\n;\n?\n!\n-\n"
        assert(launcher.processor(key, fake_env) == 2 and #calls == 1)
        local items = {}
        yield = function(cand) items[#items + 1] = cand end
        launcher.translator("=o", {start = 0, _end = 2}, fake_env)
        assert(#items == 0, "Phone advertised desktop-only commands")
        for _, item in ipairs(help.items) do
            for _, trigger in ipairs({"=tj", "=qb", "=yf", "=yy", "=yn", "=jq", "=wx", "=wk", "=join", "=wrap", "Ctrl+G"}) do
                assert(not item[1]:find(trigger, 1, true), "Deleted entry in help: " .. trigger)
            end
        end
        assert(#help.items == 22, "Unexpected current help menu size")
    end)
    os.execute, io.popen = original_execute, original_popen
    package.config, yield = original_config, original_yield
    assert(ok, err)
    local file = assert(io.open(dir .. "retained-tools-pass.txt", "w"))
    file:write("PASS: launcher whitelist and Windows/English/mobile guards; no real applications opened; statistics removed from help\n")
    file:close()
end
function M.func() return 2 end
return M
