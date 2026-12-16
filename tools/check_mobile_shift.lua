-- Isolated native-engine adapter: simulate the phone host, never installed.
local M = {}
function M.init(env)
    local dir = rime_api.get_user_data_dir():gsub("[/\\]+$", "") .. "/"
    assert(io.open(dir .. "ISOLATED_TEST_ONLY", "r")):close()
    local config = package.config
    local ok, err = pcall(function()
        assert(config:sub(1, 1) == "\\", "Run this check on Windows")
        local windows = assert(loadfile(dir .. "lua/xingbao/mobile_shift.lua"))()
        local forbidden = setmetatable({}, {__index = function() error("Windows accessed phone state") end})
        windows.init(forbidden)
        assert(windows.func(nil, forbidden) == 2)
        windows.fini(forbidden)
        package.config = "/\n;\n?\n!\n-\n"
        env.phone_shift = assert(loadfile(dir .. "lua/xingbao/mobile_shift.lua"))()
        env.phone_shift.init(env)
    end)
    package.config = config
    assert(ok, err)
end
function M.func(key, env) return env.phone_shift.func(key, env) end
function M.fini(env) if env.phone_shift then env.phone_shift.fini(env) end end
return M
