-- 仓普通键盘的英文大小写开关。布局用 sendKeys 发送专用组合键，
-- 再次操作即可恢复小写；不调用仓的原生 shift，不改变中文键盘状态。
-- Windows 不接管任何按键；此模块不读写文件或学习数据。
if not (package and type(package.config) == "string"
        and package.config:sub(1, 1) == "/") then
    return { init = function() end, func = function() return 2 end, fini = function() end }
end

local M = {}

function M.init(env)
    env.uppercase = false
    env.mode_connection = env.engine.context.option_update_notifier:connect(function(_, name)
        if name == "ascii_mode" then env.uppercase = false end
    end)
end

function M.func(key, env)
    if key:release() then return 2 end
    local context = env.engine.context
    local code = key.keycode
    if code == 0xffc9 and key:ctrl() and key:shift()
            and not key:alt() and not key:super() then
        env.uppercase = context:get_option("ascii_mode") and not env.uppercase
        return 1
    end
    if not context:get_option("ascii_mode") then
        env.uppercase = false
        return 2
    end
    if not env.uppercase or key:ctrl() or key:alt() or key:super() then return 2 end
    if (code >= 0x61 and code <= 0x7a) or (code >= 0x41 and code <= 0x5a) then
        if context.input ~= "" then return 2 end
        env.engine:commit_text(string.char(code):upper())
        return 1
    end
    return 2
end

function M.fini(env)
    if env.mode_connection then env.mode_connection:disconnect() end
end

return M
