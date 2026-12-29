-- 只在长测前执行，避免把额外的脚本工作计入每一轮。
local S = phos.scene
if phos.input.pressed("b") then
    assert(S.push{draw = function()
        S.push{on_enter = function() error("deferred enter failure") end}
    end})
elseif phos.input.pressed("start") then
    assert(S.push{
        update = function() S.pop() end,
        on_exit = function() error("deferred exit failure") end,
    })
else
    local ok = S.push{on_enter = function()
        S.push{id = "abandoned"}
        error("abort before enter")
    end}
    assert(not ok and S.depth() == 0)
    local loop = {}
    loop.on_enter = function() S.pop() end
    loop.on_exit = function() S.push(loop) end
    local accepted, reason = S.push(loop)
    assert(not accepted and reason:find("too many deferred"))
    S.clear()
    assert(S.push{id = "parent", on_enter = function()
        assert(S.push{id = "child"})
    end})
    assert(S.depth() == 2 and S.top() == "child")
    S.clear()
    assert(S.push{id = "busy", draw = function()
        assert(S.push{id = "old"})
        S.clear()
        assert(S.top() == "busy")
        assert(S.push{id = "new", draw = function()
            assert(S.depth() == 1 and S.top() == "new")
        end})
    end})
end
