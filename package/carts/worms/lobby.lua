-- 房间发现、名册和开局握手。比赛输入由 main 接管，提前抵达的帧保存在 pending。
local Lobby = {}
local LAN_CODE_MIN, LAN_CODE_MAX = 20000, 60000

function Lobby.new(phase, menu)
  return {
    nick = menu.field.value,
    phase = phase,
    host = false,
    code = 0,
    my_team = nil,
    pick_team = 1,
    caps = { 5, 5 },
    hp = menu.hp,
    map = menu.map,
    create_row = 1,
    search = "",
    rooms = {},
    room_sel = 1,
    refresh_t = 0,
    discover_for = nil,
    discover_next = nil,
    search_code = nil,
    roster = {},
    remote = {},
    rstate = nil,
    err = "",
    start_req = nil,
    leave = false,
    pending = {}, -- 开局前收到的帧包（大厅阶段），开局时交给 mnet
  }
end

-- 名册：房主在自身前面补红队（房主默认红队），其余按 remote 里已入队的人
function Lobby.build_roster(self)
  local list = { { peer = phos.net.self_id(), name = self.nick, team = 1 } }
  for peer, info in pairs(self.remote) do
    if info.team then list[#list + 1] = { peer = peer, name = info.name, team = info.team } end
  end
  return list
end

function Lobby.caps(self) return self.host and self.caps or ((self.rstate and self.rstate.caps) or { 5, 5 }) end
function Lobby.count(self, team)
  local n = 0
  for _, e in ipairs(self.roster) do
    if e.team == team then n = n + 1 end
  end
  return n
end
function Lobby.full(self, team) return Lobby.count(self, team) >= Lobby.caps(self)[team] end

-- 能否开局：两队各 ≥1 人，且**所有已连接的对端都已入队** —— 否则那个没选队的人会被落下。
-- 房主据此灰掉"开始游戏"，并给出原因（等待所有人入队）
function Lobby.can_start(self)
  if not self.host then return false end
  local connected = #phos.net.peers()
  local teamed = Lobby.count(self, 1) + Lobby.count(self, 2) - 1 -- 名册里的对端数（减去房主自己）
  return connected <= teamed and Lobby.count(self, 1) >= 1 and Lobby.count(self, 2) >= 1
end

local function lan_host_state(self)
  local caps = self.caps
  phos.net.broadcast(
    "wns.state",
    { caps = { caps[1], caps[2] }, hp = self.hp, map = self.map, code = self.code }
  )
end
function Lobby.host_roster(self) phos.net.broadcast("wns.roster", { list = self.roster }) end

-- 收包与连接事件：房主维护名册并广播；加入者按名册推断自己的队伍
function Lobby.recv(self)
  for _, e in ipairs(phos.net.events()) do
    if self.host then
      if e.type == "connected" then
        self.remote[e.peer] = { name = "?", team = nil }
        lan_host_state(self)
        Lobby.host_roster(self)
      elseif e.type == "disconnected" then
        self.remote[e.peer] = nil
        self.roster = Lobby.build_roster(self)
        Lobby.host_roster(self)
      end
    elseif e.type == "disconnected" then
      self.leave = true -- 房主掉线 / 被断开：回家
    elseif e.type == "connect_failed" then
      self.err = "join failed"
      self.leave = true -- 连接没建立：回菜单重试
    end
  end
  for _, m in ipairs(phos.net.poll()) do
    local d = m.data or {}
    if m.kind == "wns.state" and not self.host then
      self.rstate = { caps = d.caps, hp = d.hp, map = d.map, code = d.code }
      if d.code then self.code = d.code end
    elseif m.kind == "wns.roster" and not self.host then
      self.roster = d.list or {}
    elseif m.kind == "wns.join" and self.host and (d.team == 1 or d.team == 2) then
      local peer = self.remote[m.from]
      if peer and not Lobby.full(self, d.team) then
        peer.name = type(d.name) == "string" and phos.text.truncate(d.name, 16) or "?"
        peer.team = d.team
      end
      self.roster = Lobby.build_roster(self)
      Lobby.host_roster(self)
    elseif m.kind == "wns.leave" and self.host then
      -- 队员主动退出队伍（回到选队）：把他从名册里摘出那队，再广播
      if self.remote[m.from] then self.remote[m.from].team = nil end
      self.roster = Lobby.build_roster(self)
      Lobby.host_roster(self)
    elseif m.kind == "wns.start" and not self.host then
      self.start_req = d
    elseif m.kind == "wns.in" and d.f then
      -- 开局前（大厅阶段）先到的帧包先存着：否则接收端会"错过第 0 帧"而卡死
      local pm = self.pending[m.from]
      if not pm then
        pm = {}
        self.pending[m.from] = pm
      end
      pm[d.f] = d.k or {}
    end
  end
  -- 加入者：以名册为准认自己的队伍（房主可能把我放进别队 / 拒绝）
  if not self.host and self.phase == "room" then
    local me = phos.net.self_id()
    self.my_team = nil
    for _, e in ipairs(self.roster) do
      if e.peer == me then self.my_team = e.team end
    end
  end
end

function Lobby.try_host(self)
  for _ = 1, 8 do
    local code = phos.sys.random(LAN_CODE_MIN, LAN_CODE_MAX)
    if phos.net.host({ port = code, name = self.nick }) then
      self.host, self.code, self.my_team, self.remote = true, code, 1, {}
      self.roster = Lobby.build_roster(self)
      self.phase = "room"
      return true
    end
  end
  self.err = "no free port"
  return false
end

function Lobby.try_join(self, room)
  -- 异步连接：不阻塞主线程；成功/失败都通过 phos.net.events() 通知（见 Lobby.recv）
  if not phos.net.join_async(room.address, { port = room.port, name = self.nick, session = room.session }) then
    self.err = "join failed"
    return false
  end
  self.host, self.code, self.my_team, self.pick_team = false, room.port, nil, 1
  self.phase = "room"
  self.err = ""
  return true
end

-- 异步发现：发起一次后台扫描（一次在途；忙时把下一次排进 discover_next）
function Lobby.discover(self, mode, seconds)
  if self.discover_for then
    self.discover_next = { mode, seconds }
    return false
  end
  if not phos.net.discover_async(seconds) then return false end
  self.discover_for = mode
  return true
end

-- 取异步发现结果：按发起时的用途分派（搜索房间 / 刷新列表）
function Lobby.poll_discover(self, text)
  local rooms = phos.net.discover_poll()
  if not rooms then return false end
  local mode = self.discover_for
  self.discover_for = nil
  -- 发现应答顺序不稳定。先按房间码过滤，再按会话恢复选择。
  local code = mode == "search" and self.search_code or self.filter_code
  local candidates = {}
  for _, room in ipairs(rooms) do
    if not code or room.port == code then candidates[#candidates + 1] = room end
  end
  table.sort(candidates, function(a, b)
    if a.port ~= b.port then return a.port < b.port end
    return (a.session or a.address) < (b.session or b.address)
  end)
  if mode == "search" then
    self.search_code = nil
    if #candidates == 0 then
      self.err = text.no_room
    elseif #candidates > 1 then
      self.filter_code, self.phase = code, "overview"
      self.rooms, self.room_sel, self.refresh_t = candidates, 1, 1.5
      self.err, self.discover_next = "", nil
    elseif not candidates[1].open then
      self.err = text.in_game
    else
      Lobby.try_join(self, candidates[1])
    end
  else
    local old = self.rooms[self.room_sel]
    self.rooms, self.room_sel = candidates, 1
    if old then
      for i, room in ipairs(candidates) do
        if room.port == old.port and (room.session or room.address) == (old.session or old.address) then
          self.room_sel = i
          break
        end
      end
    end
  end
  local queued = self.discover_next
  self.discover_next = nil
  if queued then Lobby.discover(self, queued[1], queued[2]) end
  return true
end

return Lobby
