-- Isolated native-engine smoke check; never loaded by the installed scheme.
local M = {}

function M.init()
    local dir = rime_api.get_user_data_dir():gsub("[/\\]+$", "") .. "/"
    assert(io.open(dir .. "ISOLATED_TEST_ONLY", "r")):close()
    local original_config = package.config
    local original_dynamic = package.loaded["xmjd6.dynamic_phrase"]
    local function reload(config)
        package.config = config
        return assert(loadfile(dir .. "lua/xmjd6/phrase_usage.lua"))()
    end
    local ok, err = pcall(function()
        -- Simulate iOS/Unix, missing and malformed host information. Any access
        -- to the engine/context would fail, proving no event is connected.
        for _, host in ipairs({ {value = "/\n;\n?\n!\n-\n"}, {}, {value = false}, {value = ""} }) do
            local module = reload(host.value)
            local forbidden = setmetatable({}, {__index = function() error("Non-Windows recorder accessed its environment") end})
            module.init(forbidden)
            assert(module.func(nil, forbidden) == 2)
            module.fini(forbidden)
            assert(module._test == nil, "Non-Windows host loaded the recorder body")
        end
        assert(original_config:sub(1, 1) == "\\", "Run native smoke check on Windows")
        local recorder = reload(original_config)
        assert(recorder._test, "Windows recorder was disabled")
        local additions = 0
        package.loaded["xmjd6.dynamic_phrase"] = {
            load_entries_uncached = function() return {} end,
            save_entries = function(entries, path)
                assert(path == dir .. "smoke_dynamic.txt")
                assert(#entries == 1 and entries[1].text == "测试词" and entries[1].code == "ceekck")
                additions = additions + 1
                return true
            end,
        }
        local callback, disconnected
        local text, candidate_type = "测试词", "sentence"
        local context = {
            input = "ceekck",
            get_commit_text = function() return text end,
            get_selected_candidate = function() return {type = candidate_type} end,
            commit_notifier = {connect = function(_, cb)
                assert(not callback, "Duplicate commit connection")
                callback = cb
                return {disconnect = function() disconnected = true end}
            end},
        }
        local config = {
            get_string = function(_, key)
                return ({["phrase_usage/file"] = "smoke_usage.tsv",
                         ["phrase_usage/pending_file"] = "smoke_pending.tsv",
                         ["dynamic_phrase/store_file"] = "smoke_dynamic.txt"})[key]
            end,
            get_int = function() return 3 end,
        }
        local env = {engine = {schema = {config = config}, context = context}}
        recorder.init(env)
        assert(callback, "Windows did not connect the recorder")
        local function read(name)
            local f = assert(io.open(dir .. name, "r"))
            local content = f:read("*a")
            f:close()
            return content
        end
        for count = 1, 3 do
            assert(recorder.func(nil, env) == 2)
            callback(context)
            assert(additions == (count == 3 and 1 or 0), "Three-commit threshold changed")
            local pending = read("smoke_pending.tsv")
            if count < 3 then
                assert(pending:find("测试词\tceekck\t" .. count, 1, true))
            else
                assert(not pending:find("测试词", 1, true), "Pending entry survived promotion")
            end
        end
        local usage = read("smoke_usage.tsv")
        text = "的"
        recorder.func(nil, env)
        callback(context)
        assert(read("smoke_usage.tsv") == usage, "Single character was recorded")
        text, candidate_type = "已有词", "table"
        recorder.func(nil, env)
        callback(context)
        assert(additions == 1 and not read("smoke_pending.tsv"):find("已有词", 1, true), "Existing static words entered three-commit counter")
        recorder.fini(env)
        assert(disconnected, "Commit notifier was not disconnected")
    end)
    package.config = original_config
    package.loaded["xmjd6.dynamic_phrase"] = original_dynamic
    assert(ok, err)
    local success = assert(io.open(dir .. "universal-recorder-pass.txt", "w"))
    success:write("PASS: Windows recording and three-commit threshold; non-Windows no-op; singles ignored")
    success:close()
end

function M.func() return 2 end
return M
