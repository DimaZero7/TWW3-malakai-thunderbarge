-- The session «crew_hire» (tools/tests/crew_hire_session.py; docs/design/port-to-game.md 8.6): the new panel's hire drives the old mod's crew
-- mechanics. Helpers only, sent after tools/tests/port_probe.lua and tools/tests/ship_session.lua (their encoder PP.J, protect, the screen as
-- _G.mtb_ss_state.scr after ship_session's item load): _G.mtb_ch.run(item, args) -> one JSON line.
--
-- The panel's own handlers only: a click here is S.click(id), the function the panel's ComponentLClickUp listener runs. The crew is read through
-- both books: the screen's model (S.M) and the old crew module (tww3_mtb_crew: get(), seat_plan(), malakai_seat(), its bridge). No global mouse
-- or key; only our own components; the game's own string.find is never called.

local PP = _G.mtb_pp
local SSX = _G.mtb_ss
if not (PP and SSX) then error('tools/tests/port_probe.lua and tools/tests/ship_session.lua must be sent before this file') end
local CH = {}
_G.mtb_ch = CH
local J, protect = PP.J, PP.protect
local ssub = string.sub_lua or string.sub
local FACTION = 'wh3_dlc25_dwf_malakai'
local ENV = getfenv(1)
local OWNED = {'rifles', 'cannons', 'bombs', 'cupolas', 'harpoon'}

local function crew() return _G.tww3_mtb_crew or ENV.tww3_mtb_crew end
local function screen() local T = _G.mtb_ss_state; return T and T.scr end
local function flat(s) s = tostring(s); s = string.gsub(s, '[\r\n]+', ' | '); return ssub(s, 1, 1500) end
local function gold() local ok, g = pcall(function() return cm:get_faction(FACTION):treasury() end); return ok and g or nil end
local I = {}

-- the crew as both books have it: the model's standing, order, place and open kinds; the old module's choice, the seats it would write, Malakai's
-- seat, the bridge, the cargo and the boosts; the gold and both upkeeps
function I.crew(a)
  local s, c = screen(), crew()
  local out = {gold = gold(), groups = {}}
  if c then
    out.status = tostring(c.status)
    out.new_panel = c.new_panel and c.new_panel() or nil
    local okg, get = pcall(c.get)
    out.old = okg and get or flat(get)
    local okp, plan = pcall(c.seat_plan)
    out.plan = okp and plan or flat(plan)
    local okm, mk = pcall(c.malakai_seat)
    out.malakai = okm and mk or flat(mk)
    out.bridge = {attached = c.bridge and c.bridge.S ~= nil or false, writes = c.bridge and c.bridge.writes or 0, applied = c.bridge and c.bridge.applied or nil}
    out.writes = c.writes
    out.cargo = c.ammo_mod and c.ammo_mod() or nil
    local oks, svr = pcall(function() return core:svr_load_string('mtb_crew_ammo_mod') end)
    out.cargo_battle = oks and svr or nil
    local oku, now, nxt = pcall(c.upkeep)
    out.old_upkeep = oku and {now = now, next = nxt} or flat(now)
    out.paying = c.paying and c.paying() or nil
    -- the group's boost as its rows are named: the bonus code since stage 5 (tww3_mtb_crew.boost_code: 'a105_r105_t95', '' for none; the
    -- percents M.bonus), the level before it (boost_level)
    out.boost, out.bonus = {}, {}
    for _, g in ipairs(OWNED) do
      if c.boost_code then local okb, b = pcall(c.boost_code, g); out.boost[g] = okb and b or nil
      elseif c.boost_level then out.boost[g] = c.boost_level(g) end
      if c.bonus then local okb, b = pcall(c.bonus, g); out.bonus[g] = okb and b or nil end
    end
    if c.ammo_pct then local oka, p = pcall(c.ammo_pct); out.ammo_pct = oka and p or nil end
  end
  if s and s.M then
    local M = s.M
    out.adapter_gold = s.game.treasury()
    out.model_upkeep = {now = M.crew_upkeep(), next = M.crew_upkeep_next()}
    out.message = M.message()
    out.side = M.malakai_side()
    out.crew_pays = s.game.crew_pays and s.game.crew_pays() or nil
    for _, g in ipairs(OWNED) do
      local opts = {}
      for _, o in ipairs(M.crew_options(g) or {}) do opts[#opts + 1] = o.key .. (o.unlocked and '+' or '-') .. ':' .. tostring(o.hire) .. '/' .. tostring(o.upkeep) end
      local note = M.crew_note(g)
      out.groups[g] = {standing = M.crew(g), order = M.crew_order(g), place = M.crew_place(g), options = opts, note = note and note.text or nil}
    end
  end
  return out
end

-- a building ordered by the model (the panel's own order: the adapter's command from his context) or stood by script (the probe's add, no event:
-- the bridge is told then, as the battle's start would tell it)
function I.order(a)
  local s = screen()
  local r = s.M.order(a.key)
  return {result = r, crew = I.crew({})}
end
function I.stand(a)
  local r = PP.items.add({keys = a.keys})
  local s = screen()
  if s and s.M then s.M.sync_ship() end
  local c = crew()
  local wrote = c and c.bridge and c.bridge.sync and c.bridge.sync('script') or false
  if s and s.panel and s.shown then s.panel.refresh() end
  return {add = r.adds, wrote = wrote, crew = I.crew({})}
end
function I.sync(a)
  local c = crew()
  return {wrote = c.bridge.sync(a.reason or 'session'), crew = I.crew({})}
end
function I.demolish(a)
  local s = screen()
  return {result = s.M.demolish(a.key), status = s.M.status(a.key), crew = I.crew({})}
end

-- the panel open on «Корабль» (by its own open; the tab by its own click)
local function open_ship()
  local s = screen()
  if not s.is_open() then local ok, e = s.open(); if not ok then error('the panel did not open: ' .. flat(e)) end end
  s.click('mtb_tab_ship')
end
-- a hire through the panel's own handlers: the place's area clicked (the picker opens), then the kind's card in it
function I.pick(a)
  local s = screen()
  open_ship()
  local before = I.crew({})
  local area = 'mtb_crew_area_' .. a.group
  if not s.ui.by_id(area) then return {missing = area, crew = before} end
  s.click(area)
  local card = 'mtb_crew_card_pick_' .. a.group .. ':' .. a.option
  if not s.ui.by_id(card) then return {missing = card, crew = before} end
  s.click(card)
  local after = I.crew({})
  return {area = area, card = card, before = before, after = after}
end
-- Malakai's side by its mark on the plan (the panel's own handler)
function I.side(a)
  local s = screen()
  open_ship()
  local id = 'mtb_side_' .. a.side
  if not s.ui.by_id(id) then return {missing = id, crew = I.crew({})} end
  s.click(id)
  return {id = id, crew = I.crew({})}
end
-- rail_probe (crew_hire_session.py PROBE): rows of the session pack on some seats for ONE battle, his weapon's seats named for the ammunition
-- module. a.rows {seat = battle_personalities key}, a.ammo_seats 'seat,seat'; a.off: both cleared. The seats written at once (the PendingBattle
-- bridge writes only when the model changed); the campaign Lua restarts after the battle and forgets the rows.
function I.rail_probe(a)
  local c = crew()
  if a.off then
    c.probe_seats = nil
    pcall(function() core:svr_save_string('mtb_ammo_probe_seats', '') end)
    return {off = true}
  end
  c.probe_seats = a.rows
  core:svr_save_string('mtb_ammo_probe_seats', a.ammo_seats or '')
  local ok = c.apply()
  local okp, plan = pcall(c.seat_plan)
  return {applied = ok, status = tostring(c.status), plan = okp and plan or flat(plan), ammo_seats = core:svr_load_string('mtb_ammo_probe_seats')}
end
function I.close()
  local s = screen()
  if s.is_open() then s.close() end
  return {open = s.is_open()}
end

-- the barge unit in the campaign after a battle: its strength (what the battle took) and the force's effect bundles
function I.barge()
  local out = {}
  local ok, err = pcall(function()
    local m = PP.malakai()
    -- the character after a battle (crew_hire_session.py L (campaign)): not wounded, still leading his force; read first, a wounded lord has none
    local okw, w = pcall(function() return m:is_wounded() end)
    if okw then out.wounded = w end      -- false stays false (an «and/or» would turn it into nil)
    local okf, f = pcall(function() return m:has_military_force() end)
    if okf then out.has_force = f end
    local units = m:military_force():unit_list()
    for i = 0, units:num_items() - 1 do
      local u = units:item_at(i)
      if u:unit_key() == 'mtb_dwf_cha_malakai_thunderbarge' then
        out.unit = u:unit_key()
        out.strength = u:percentage_proportion_of_full_strength()
      end
    end
    local c = crew()
    out.harpoon_off = m:military_force():has_effect_bundle('mtb_bundle_harpoon_off')
    out.on_barge = c and c.paying and c.paying() or nil
  end)
  if not ok then out.err = flat(err) end
  return out
end

-- ---------------------------------------------------------------- what the player sees (15.11 afternoon) ----------------------------------------------------------------
-- Every answer below is read from the game's own components (UIComponent GetStateText / GetTooltipText / Visible / VisibleFromRoot) or from the
-- game's own state (cm, the context), never from the mod's account of itself; the mod's own words are logged next to them, marked so.
local ST = _G.mtb_ch_state or {}          -- survives the next send (not a battle: the campaign Lua restarts after it)
_G.mtb_ch_state = ST
local sfind = string.find_lua or string.find
local function view() local s = screen(); return s and s.panel and s.panel.view end
local function uic_of(c) if type(c) == 'table' and c.uic then return c.uic end return c end
-- the text the game's component holds (the wrapper's own copy only when the game does not answer: marked)
local function drawn(c)
  if not c then return nil end
  local ok, t = pcall(function() return uic_of(c):GetStateText() end)
  if ok and type(t) == 'string' then return t end
  return nil
end
local function tip(c)
  if not c then return {} end
  local ok, t = pcall(function() return uic_of(c):GetTooltipText() end)
  if ok and type(t) == 'string' then return {text = t, from = 'game'} end
  return {text = type(c) == 'table' and c.tooltip or nil, from = 'wrapper (GetTooltipText: ' .. flat(t) .. ')'}
end
-- a wrapper component's box on the game's root (src/tww3_mtb_ship_uic.lua: x, y relative to the parent; the panel's holder at 0, 0)
local function box(c, pad)
  pad = pad or 0
  local x, y, p = 0, 0, c
  while p do x = x + (p.x or 0); y = y + (p.y or 0); p = p.parent end
  local out = {x = x - pad, y = y - pad, w = (c.w or 0) + 2 * pad, h = (c.h or 0) + 2 * pad}
  local ok, ax, ay = pcall(function() return uic_of(c):Position() end)
  if ok then out.game_x, out.game_y = ax, ay end
  return out
end
-- a pcall's answer as it is (false stays false; «a and b or c» turned a false answer into an error in run 20261115-091818: «dilemma waits ERR false»)
local function got(ok, v) if ok then return v end; return 'ERR ' .. flat(v) end
local function vis(u)
  if not u then return nil end
  local out = {}
  local ok1, a = pcall(function() return u:Visible() end)
  if ok1 then out.own = a and true or false end
  local ok2, b = pcall(function() return u:VisibleFromRoot() end)
  if ok2 then out.from_root = b and true or false end
  return out
end
-- the foot row as the game draws it: both its lines (src/tww3_mtb_ship_ui.lua UI.foot_lines: message, message2 when the text needs two), each
-- only when shown; their tooltip (the whole text when a line was cut); the box of both
local function foot_drawn(v)
  if not (v and v.message) then return nil, nil, nil end
  local parts, tipt = {}, nil
  for _, c in ipairs({v.message, v.message2}) do
    local on = vis(c.uic)
    local t = drawn(c)
    if on and on.own ~= false and t and t ~= '' then parts[#parts + 1] = t end
    local tt = tip(c).text
    if tt and tt ~= '' then tipt = tt end
  end
  local b = box(v.message, 6)
  if v.message2 then local b2 = box(v.message2, 6); b.h = math.max(b.y + b.h, b2.y + b2.h) - b.y end
  return table.concat(parts, ' '), tipt, b
end
local function root_ui() return core:get_ui_root() end

-- the mod's log file (src/tww3_mtb_campaign.lua file_log: tww3_mtb_log.txt in the game's folder; the fake keeps it in fake_log)
local function log_lines()
  if type(_G.fake_log) == 'table' then return _G.fake_log end
  local ok, f = pcall(function() return io.open('tww3_mtb_log.txt', 'r') end)
  if not ok or not f then return {} end
  local t = {}
  for line in f:lines() do t[#t + 1] = line end
  f:close()
  return t
end
function I.log_mark() local l = log_lines(); ST.log_n = #l; return {n = ST.log_n} end
function I.log_since(a)
  local l, out = log_lines(), {}
  local from = (ST.log_n or 0) + 1
  if from > #l + 1 then from = 1 end       -- the file started anew (the campaign Lua restarted)
  for i = from, #l do
    local line = tostring(l[i])
    if not a.has or sfind(line, a.has, 1, true) then out[#out + 1] = line end
  end
  return {lines = out, total = #l}
end

-- the panel as the game draws it: its holder's visibility, every window of ours still shown by its own flag, the top-most layer, the pickers,
-- the foot row's text as the game's component holds it; the game's moment (blocker) and the turn
-- the windows (a component on the hover or the click layer: a building's window, a unit's panel, the crew's choice) still shown by their own flag;
-- other top-most components (a place's glow) only listed: they draw with the panel's holder, and the layer is off while it is closed
local function windows_shown(s)
  local out, tops = {}, {}
  local function walk(c)
    if c.topmost and c.visible then
      if c.layer then out[#out + 1] = c.id else tops[#tops + 1] = c.id end
    end
    for _, k in ipairs(c.children or {}) do walk(k) end
  end
  if s and s.root then walk(s.root) end
  return out, tops
end
local function look()
  local s, v = screen(), view()
  local out = {is_open = s and s.is_open() or false}
  local r = find_uicomponent(root_ui(), 'mtb_ship_screen')
  out.root = r and vis(r) or 'none'
  out.topmost_on = (s and s.ui and s.ui.topmost_on) and s.ui.topmost_on() or false
  out.windows, out.topmost_shown = windows_shown(s)
  local pickers = {}
  for g, ar in pairs(v and v.crewAreas or {}) do
    local pv = ar.pick and vis(ar.pick.uic)
    if ar.open or (pv and pv.own) then pickers[#pickers + 1] = g end
  end
  out.pickers = pickers
  out.foot = v and (foot_drawn(v)) or nil
  if s and s.game and s.game.blocker then local ok, b = pcall(s.game.blocker); out.blocker = ok and (b or 'none') or ('ERR ' .. flat(b)) end
  out.turn = cm:turn_number()
  local okl, lt = pcall(function() return cm:is_local_players_turn(true) end)
  out.local_turn = okl and lt or nil
  return out
end
I.look = look

-- the turn end with the panel open: what the screen looks like a moment after Malakai's FactionTurnEnd (the AI's turn is running then)
function I.turn_watch_on()
  ST.turn_snaps = {}
  core:remove_listener('tww3_mtb_ch_turn_watch')
  core:add_listener('tww3_mtb_ch_turn_watch', 'FactionTurnEnd', function(c) return c:faction():name() == FACTION end, function()
    ST.turn_snaps[#ST.turn_snaps + 1] = {at = 'the event', look = look()}
    core:get_tm():real_callback(function()
      local ok, l = pcall(look)
      ST.turn_snaps[#ST.turn_snaps + 1] = {at = '0.6 s after the event', look = ok and l or {err = flat(l)}}
    end, 600, 'tww3_mtb_ch_turn_watch_late')
  end, true)
  return {on = true}
end
function I.turn_watch_read()
  core:remove_listener('tww3_mtb_ch_turn_watch')
  return {snaps = ST.turn_snaps or {}, now = look()}
end

-- the crew's picker of a place opened by its own area's click (no card clicked): the window a player has open
function I.open_picker(a)
  local s = screen()
  if not s.is_open() then local ok, e = s.open(); if not ok then return {opened = false, why = flat(e), look = look()} end end
  s.click('mtb_tab_ship')
  local v = view()
  local ar = v.crewAreas[a.group]
  if not (ar and ar.open) then s.click('mtb_crew_area_' .. a.group) end
  return {opened = true, look = look()}
end

-- the HUD's button of the mod (src/tww3_mtb_crew_ui.lua refresh_button) as the game draws it: state, the «!» mark, the tooltip; its box
local HUD_PATH = {'hud_campaign', 'faction_buttons_docker', 'button_group_management', 'button_mtb_crew'}
local function hud_button() return find_uicomponent(root_ui(), HUD_PATH[1], HUD_PATH[2], HUD_PATH[3], HUD_PATH[4]) end
function I.hud(a)
  local cu = _G.tww3_mtb_crew_ui or ENV.tww3_mtb_crew_ui
  if a.refresh and cu and cu.refresh_button then pcall(cu.refresh_button) end
  local b = hud_button()
  if not b then return {button = 'none'} end
  local out = {button = 'found'}
  local ok, st = pcall(function() return b:CurrentState() end)
  out.state = ok and st or nil
  out.visible = vis(b)
  local mark = find_uicomponent(b, 'alert')
  out.mark = mark and vis(mark) or 'none'
  out.tooltip = tip(b)
  local okp, x, y = pcall(function() return b:Position() end)
  local okb, w, h = pcall(function() return b:Bounds() end)
  out.box = {x = okp and x or nil, y = okp and y or nil, w = okb and w or nil, h = okb and h or nil}
  local s = screen()
  out.mod_says = s and s.button_state and s.button_state() or nil       -- the mod's own account: next to the game's, never instead
  if a.hover then pcall(function() b:SimulateMouseOn() end); out.hovered = true end
  return out
end
-- a click on the HUD's button: the game's SimulateLClick (what a click of the player sends, when the game sends it for an inactive button), then,
-- when the screen did not move, the button's own handler (src/tww3_mtb_crew_ui.lua on_click); the log says what the mod answered
function I.hud_click(a)
  local s = screen()
  local before = s.is_open()
  I.log_mark()
  local b = hud_button()
  local out = {before = before}
  if b then local ok, e = pcall(function() b:SimulateLClick() end); out.simulated = ok and 'sent' or flat(e) end
  out.after_simulated = s.is_open()
  out.log_simulated = I.log_since({}).lines
  if a.direct and out.after_simulated == before then
    local cu = _G.tww3_mtb_crew_ui or ENV.tww3_mtb_crew_ui
    I.log_mark()
    local ok, e = pcall(function() cu.on_click('button_mtb_crew') end)
    out.direct = ok and 'called' or flat(e)
    out.after_direct = s.is_open()
    out.log_direct = I.log_since({}).lines
  end
  out.look = look()
  return out
end
-- the screen's own open (S.open) while the game's moment is up: its answer
function I.try_open()
  local s = screen()
  local ok, why = s.open()
  local out = {ok = ok, why = why and flat(why) or nil, look = look()}
  return out
end

-- the game's moment: what the adapter says (src/tww3_mtb_game.lua blocker), what the model makes of it (M.can_open), and the game's own reads
-- under it: the events panel on the screen, the ui manager's flag, the dilemma's response, the turn
function I.blocker()
  local s = screen()
  local out = {}
  local ok, b = pcall(s.game.blocker)
  out.adapter = ok and (b or 'none') or ('ERR ' .. flat(b))
  local okc, c = pcall(s.M.can_open)
  out.can_open = okc and c or flat(c)
  local e = find_uicomponent(root_ui(), 'events')
  out.events = e and vis(e) or 'none'
  local uim = (function() local okm, m = pcall(function() return cm:get_campaign_ui_manager() end); return okm and m or nil end)()
  local oke, ev = pcall(function() return uim:is_event_panel_open() end)
  out.ui_manager_event_panel = got(oke, ev)
  local CUI = ENV.CampaignUI or _G.CampaignUI
  out.campaign_ui = CUI and 'present' or 'nil in this environment'
  local okd, d = pcall(function() return CUI.DoesEventTypeRequireResponse('faction_event_dilemmaevent_feed_target_dilemma_faction') end)
  out.dilemma_waits = got(okd, d)
  local okl, lt = pcall(function() return cm:is_local_players_turn(true) end)
  out.local_turn = okl and lt or nil
  out.turn = cm:turn_number()
  return out
end
-- ONE stock incident by script (no payload, no option rows in the game's data: db cdir_events_incident_payloads / _option_junctions). The game
-- issues it a moment later (run 20261115-091818: all three keys were tried in one call, none heard yet, all three came): the driver fires one key,
-- polls incident_read({keep = true}) and fires the next key only when nothing was heard
function I.incident(a)
  ST.incidents = {}
  core:remove_listener('tww3_mtb_ch_incident')
  core:add_listener('tww3_mtb_ch_incident', 'IncidentOccuredEvent', true, function(c)
    local okk, k = pcall(function() return c:dilemma() end)
    ST.incidents[#ST.incidents + 1] = okk and tostring(k) or 'issued'
  end, true)
  local ok, e = pcall(function() return cm:trigger_incident(FACTION, a.key, true) end)
  return {key = a.key, call = ok and tostring(e) or ('ERR ' .. flat(e)), heard = ST.incidents}
end
-- the game's PanelOpenedCampaign / PanelClosedCampaign 'events' and IncidentOccuredEvent as they come, with the game's real-time ms since the
-- watch came on (S4.4, S4.5: does the game send PanelClosedCampaign 'events' when the mod hides the message under the panel?). a.on starts it,
-- a.off ends it; either way the list so far
function I.events_watch(a)
  a = a or {}
  if a.on then
    ST.ev_seen, ST.ev_t0 = {}, os.clock()
    for _, ev in ipairs({{'PanelOpenedCampaign', 'opened'}, {'PanelClosedCampaign', 'closed'}, {'IncidentOccuredEvent', 'incident'}}) do
      core:remove_listener('tww3_mtb_ch_ev_' .. ev[2])
      core:add_listener('tww3_mtb_ch_ev_' .. ev[2], ev[1], true, function(c)
        local name = tostring(c and c.string)
        if ev[2] ~= 'incident' and name ~= 'events' then return end
        ST.ev_seen[#ST.ev_seen + 1] = ev[2] .. ' ' .. name .. ' at ' .. math.floor((os.clock() - (ST.ev_t0 or 0)) * 1000) .. ' ms'
      end, true)
    end
  end
  local seen = ST.ev_seen or {}
  if a.off then
    for _, n in ipairs({'opened', 'closed', 'incident'}) do core:remove_listener('tww3_mtb_ch_ev_' .. n) end
  end
  return {seen = seen}
end
function I.incident_read(a)
  if not (a and a.keep) then core:remove_listener('tww3_mtb_ch_incident') end
  return {heard = ST.incidents or {}, blocker = I.blocker(), look = look()}
end

-- ---------------- the game's event message, read and answered as the game holds it (run 20261115-091818) ----------------
-- The events panel holds SEVERAL components named button_accept (the tick of a plain message, events > button_set > accept_holder > button_accept,
-- the game's own scripts click it by that path: wh3_prologue_kislev_expedition_start.lua; a mission's footer: events > event_layouts > mission_active
-- > mission_complete > footer > button_accept) and dilemma choice buttons, most of them hidden in the layouts not in use. The game's find_uicomponent
-- returns the FIRST by name whatever its visibility: the old dismiss clicked a hidden one six times a call and the message stayed. The turn end's
-- path (tools/tests/end_turn.lua, dismiss_blockers.lua: mtb.find(name, true, events)) takes the first VISIBLE one, and dismissed. So here: only a
-- component visible from the root is clicked, found by a walk of the events panel alone (never the whole tree), its visible subtrees only.
local function uid(u) local ok, i = pcall(function() return u:Id() end); return ok and tostring(i) or '?' end
local function vfr(u) local ok, v = pcall(function() return u:VisibleFromRoot() end); return ok and v and true or false end
local function kids(u)
  local out = {}
  local okc, n = pcall(function() return u:ChildCount() end)
  if not okc or type(n) ~= 'number' then return out end
  for i = 0, n - 1 do
    local ok, c = pcall(function() return UIComponent(u:Find(i)) end)
    if ok and c then out[#out + 1] = c end
  end
  return out
end
local function path_of(u)
  local parts, p = {}, u
  for _ = 1, 14 do
    if not p then break end
    local id = uid(p)
    table.insert(parts, 1, id)
    if id == 'events' or id == 'root' then break end
    local ok, a = pcall(function() return p:Parent() end)
    if not ok or not a then break end
    local ok2, q = pcall(UIComponent, a)
    p = ok2 and q or nil
  end
  return table.concat(parts, ' > ')
end
-- every component named in names under u, with its visibility from the root (hidden subtrees walked too: the evidence of what the game holds)
local function all_named(u, names, out, depth)
  if depth > 14 then return out end
  local id = uid(u)
  if names[id] then out[#out + 1] = {c = u, id = id, visible = vfr(u)} end
  for _, k in ipairs(kids(u)) do all_named(k, names, out, depth + 1) end
  return out
end
-- the first component of this name visible from the root (as mtb.find(name, true, root)), visible subtrees only
local function vfind(u, name, depth)
  depth = depth or 0
  if depth > 14 or not vfr(u) then return nil end
  if uid(u) == name then return u end
  for _, k in ipairs(kids(u)) do local f = vfind(k, name, depth + 1); if f then return f end end
  return nil
end
local function events_panel() local e = find_uicomponent(root_ui(), 'events'); return e or nil end
-- A LARGE incident (events > event_layouts > incident_large, made from ui/campaign ui/incident_large.twui.xml; the events layout shows it while
-- IsLargeIncident and not IsRead) has neither: its footer holds button_ok (round, the tick icon, shown when Incident.ButtonText is empty) and
-- text_button (square with the incident's button text, shown when it is not), each with ContextCommandLeftClick
-- Component("756AD0ED-...").Close: the events panel's own Close, as the tick's. Run 20261127-225138: S4.8 and S4.3 found «no answer button
-- visible» under layout incident_large.
local ANSWERS = {button_accept = true, choice_button = true, button_ok = true, text_button = true}
-- the events panel as the game holds it: shown, the layouts shown, every answer button with its path and its visibility
function I.events_read()
  local e = events_panel()
  local out = {exists = e and true or false}
  if not e then return out end
  out.visible = vis(e)
  local lay = find_uicomponent(e, 'event_layouts')
  if lay then out.layouts = {}; for _, k in ipairs(kids(lay)) do if vfr(k) then out.layouts[#out.layouts + 1] = uid(k) end end end
  local list = {}
  for _, x in ipairs(all_named(e, ANSWERS, {}, 0)) do list[#list + 1] = {path = path_of(x.c), visible = x.visible} end
  out.answers = list
  local first = find_uicomponent(e, 'button_accept')
  out.first_by_name = first and {path = path_of(first), visible = vfr(first)} or 'none'
  local firstc = find_uicomponent(e, 'choice_button')
  out.first_choice_by_name = firstc and {path = path_of(firstc), visible = vfr(firstc)} or 'none'
  return out
end
-- ONE answer to the message on the screen, as the turn end answers it: a dilemma its first visible choice, a message its visible tick (the
-- game's path first), never a hidden component. The driver waits and calls again while the panel is up (the next queued message comes then).
function I.answer_one()
  local e = events_panel()
  if not (e and vfr(e)) then return {up = false} end
  local b, how = vfind(e, 'choice_button'), nil
  if b then how = path_of(b) end
  if not b then
    local tick = find_uicomponent(e, 'button_set', 'accept_holder', 'button_accept')
    if tick and vfr(tick) then b, how = tick, path_of(tick) end
  end
  if not b then b = vfind(e, 'button_accept'); how = b and path_of(b) or nil end
  if not b then
    -- the large incident's footer (incident_large > background > footer): button_ok or text_button, whichever the incident shows
    local large = find_uicomponent(e, 'incident_large')
    if large and vfr(large) then
      b = vfind(large, 'button_ok') or vfind(large, 'text_button')
      how = b and path_of(b) or nil
    end
  end
  if not b then return {up = true, clicked = false, why = 'no answer button visible', events = I.events_read()} end
  local okc, err = pcall(function() b:SimulateLClick() end)
  return {up = true, clicked = okc, how = how, state = (function() local ok, s = pcall(function() return b:CurrentState() end); return ok and s or nil end)(),
          err = (not okc) and flat(err) or nil}
end

-- the game's windows on the screen now, each read from the game's own components: the event message (events panel shown), a dilemma waiting, the
-- modal panels of the mod's blocker and the stock full-screen panels this session opens; the mod's blocker and the ui manager's flag beside them
local MODAL = {'diplomacy_dropdown', 'popup_pre_battle', 'popup_battle_results', 'settlement_captured', 'waiting_for_players'}
local STOCK = {'technology_panel', 'objectives_screen', 'finance_screen'}
function I.game_windows()
  local s = screen()
  local out = {up = {}, stock_up = {}}
  local e = events_panel()
  out.events = e and vis(e) or 'none'
  out.events_up = e and vfr(e) or false
  if out.events_up then
    local lay, shown = find_uicomponent(e, 'event_layouts'), {}
    if lay then for _, k in ipairs(kids(lay)) do if vfr(k) then shown[#shown + 1] = uid(k) end end end
    out.up[#out.up + 1] = 'the event message (events panel shown' .. (#shown > 0 and (', layout ' .. table.concat(shown, ', ')) or '') .. ')'
  end
  local CUI = ENV.CampaignUI or _G.CampaignUI
  local okd, d = pcall(function() return CUI.DoesEventTypeRequireResponse('faction_event_dilemmaevent_feed_target_dilemma_faction') end)
  out.dilemma_waits = okd and d or false
  if okd and d == true then out.up[#out.up + 1] = 'a dilemma waiting for its answer (CampaignUI.DoesEventTypeRequireResponse)' end
  for _, name in ipairs(MODAL) do
    local u = find_uicomponent(root_ui(), name)
    if u and vfr(u) then out.up[#out.up + 1] = 'the game\'s panel ' .. name end
  end
  for _, name in ipairs(STOCK) do
    local u = find_uicomponent(root_ui(), name)
    if u and vfr(u) then out.up[#out.up + 1] = 'the game\'s panel ' .. name; out.stock_up[#out.stock_up + 1] = name end
  end
  if s and s.game and s.game.blocker then local ok, b = pcall(s.game.blocker); out.blocker = ok and (b or 'none') or ('ERR ' .. flat(b)) end
  local okm, uim = pcall(function() return cm:get_campaign_ui_manager() end)
  local oke, ev = pcall(function() return uim:is_event_panel_open() end)
  out.ui_manager_event_panel = got(oke, ev)
  out.is_open = s and s.is_open and s.is_open() or false
  local okl, lt = pcall(function() return cm:is_local_players_turn(true) end)
  out.local_turn = okl and lt or nil
  return out
end

-- a stock HUD button that opens a stock full-screen panel (the game's own paths: wh3_prologue_kislev_expedition_interventions.lua), clicked as the
-- player's click arrives (SimulateLClick); its state before; the panel and the event message before
function I.stock_click(a)
  local b = root_ui()
  for _, n in ipairs(a.path) do b = b and find_uicomponent(b, n) or nil end
  local out = {path = table.concat(a.path, ' > '), found = b and true or false}
  if not b then return out end
  out.button = vis(b)
  local ok, st = pcall(function() return b:CurrentState() end)
  out.state = ok and st or nil
  out.tooltip = tip(b).text
  local p = find_uicomponent(root_ui(), a.panel)
  out.panel_before = p and vis(p) or 'none'
  local e = events_panel()
  out.events_before = e and vis(e) or 'none'
  if out.button and out.button.from_root then
    local okc, err = pcall(function() b:SimulateLClick() end)
    out.clicked = okc and 'sent' or flat(err)
  else
    out.clicked = 'not visible: not clicked'
  end
  return out
end
function I.stock_read(a)
  local p = find_uicomponent(root_ui(), a.panel)
  local e = events_panel()
  local s = screen()
  local out = {panel = p and vis(p) or 'none', events = e and vis(e) or 'none'}
  out.panel_up = p and vfr(p) or false
  out.events_up = e and vfr(e) or false
  local okm, uim = pcall(function() return cm:get_campaign_ui_manager() end)
  local okp, po = pcall(function() return uim:is_panel_open(a.panel) end)
  out.ui_manager_panel_open = got(okp, po)
  if s and s.game and s.game.blocker then local ok, b = pcall(s.game.blocker); out.blocker = ok and (b or 'none') or ('ERR ' .. flat(b)) end
  return out
end
-- closed by the game's own call (CampaignUI.ClosePanel, as the game's scripts close objectives_screen)
function I.stock_close(a)
  local CUI = ENV.CampaignUI or _G.CampaignUI
  local ok, err = pcall(function() CUI.ClosePanel(a.panel) end)
  return {closed_call = ok and 'called' or flat(err)}
end

-- E, F: the hired kind's unit window in the picker (the card under the mouse) and the picker's upkeep line, read back from the game's components
function I.unit_window(a)
  local s = screen()
  local r = I.open_picker({group = a.group})
  if not r.opened then return r end
  local v = view()
  local ar = v.crewAreas[a.group]
  if ar.buildPick then pcall(ar.buildPick) end
  local card = 'mtb_crew_card_pick_' .. a.group .. ':' .. a.option
  s.hover(card)
  local out = {card = card, hovered = s.ui.hovered and s.ui.hovered.id or nil}
  local slot
  for _, sl in ipairs(ar.slots or {}) do if sl.key == a.option then slot = sl end end
  local info = slot and slot.info
  if info and info.panel then
    out.window = vis(info.panel.uic)
    out.window_box = box(info.panel, 12)
    local rows = {}
    for k, row in pairs(info.rows or {}) do rows[k] = row.value and drawn(row.value) or nil end
    out.rows = rows
    out.ammo_text = info.rows and info.rows.ammo and drawn(info.rows.ammo.value) or nil
    out.ammo_note = info.ammoNote and drawn(info.ammoNote) or nil
    out.ammo_model = info.ammo        -- the panel's own numbers: logged beside, not used for the verdict
    -- every text of the window that says «с N до M» (the bonus line), as the game's components hold it
    -- and every text of the window (crew_places: the bonus lines of range, «в бою пока не действует» or not)
    local lines, texts = {}, {}
    local function walk(c)
      local t = c.text_layout and drawn(c) or nil
      if t and sfind(t, ' до ', 1, true) then lines[#lines + 1] = {id = c.id, text = t, box = box(c, 6)} end
      if t and t ~= '' then texts[#texts + 1] = t end
      for _, k in ipairs(c.children or {}) do walk(k) end
    end
    walk(info.panel)
    out.bonus_lines = lines
    out.texts = texts
  else
    out.window = 'none (no unit window made for ' .. card .. ')'
  end
  if ar.foot then out.upkeep_text = drawn(ar.foot); out.upkeep_box = box(ar.foot, 8) end
  out.look = look()
  return out
end

-- D: what a dismantle gives back, as the game's own slot says it (both expressions), as the adapter has it, and the faction's money now: the
-- treasury, the context's Income, the HUD's income label (the game's own number under the treasury); the panel's forecast (M.turn_gold) and its
-- treasury tooltip as the game's component holds it
function I.refund_read(a)
  local s = screen()
  local out = {key = a.key, treasury = gold()}
  local n
  local okg, slots = pcall(PP.slots)
  for i, k in ipairs(okg and slots or {}) do if k == a.key then n = i - 1 end end
  out.slot = n
  if n then
    local base = 'MilitaryForceContext.HordeContext.BuildingSlotList.At(' .. n .. ')'
    out.game_building_refund = PP.char(base .. '.BuildingContext.DismantleRefundAmount')
    out.game_slot_refund = PP.char(base .. '.DismantleRefundAmount')
    out.dismantling = PP.char(base .. '.IsDismantling')
  end
  local okr, r = pcall(s.game.dismantle_refund, a.key)
  out.adapter_refund = okr and r or flat(r)
  out.turn_gold = s.M.turn_gold()
  local okf, f = pcall(function()
    local fac = cm:get_faction(FACTION)
    local id = tostring(fac:command_queue_index())
    local function c(expr) local ok, x = pcall(common.get_context_value, 'CcoCampaignFaction', id, expr); return ok and x or nil end
    return {income = c('Income'), treasury_amount = c('TreasuryAmount')}
  end)
  out.faction = okf and f or flat(f)
  local di = find_uicomponent(root_ui(), 'dy_income')
  out.hud_income = di and drawn(di) or 'none'
  local v = view()
  if v and v.gold then out.gold_tooltip = tip(v.gold) end
  return out
end

-- C: the panel opened as the player opens it (the HUD's button: its handler), the foot row read at once from the game's component
function I.open_read(a)
  local s = screen()
  I.log_mark()
  local cu = _G.tww3_mtb_crew_ui or ENV.tww3_mtb_crew_ui
  local way, handler_opened, handler_err
  local blocker_before = (function() local ok, b = pcall(s.game.blocker); return ok and (b or 'none') or ('ERR ' .. flat(b)) end)()
  if cu and cu.on_click then
    local okh, e = pcall(function() cu.on_click('button_mtb_crew') end)
    handler_err = (not okh) and flat(e) or nil
    handler_opened = s.is_open()
    way = 'the HUD button handler'
  else
    way, handler_opened = 'no HUD handler (tww3_mtb_crew_ui.on_click missing)', false
  end
  -- the report is still read when the handler failed (S.open), but the step's verdict says the handler did not open it
  if not s.is_open() then s.open(); way = 'S.open, AFTER the HUD handler did not open it' end
  local v = view()
  local foot, ftip, fbox = foot_drawn(v)
  return {way = way, handler_opened = handler_opened, handler_err = handler_err, blocker_before = blocker_before, open = s.is_open(), foot = foot, foot_tip = ftip,
          foot_box = fbox, model_report = s.M.report(), model_message = s.M.message(), look = look()}
end
-- C in one call (run 20261115-095602: three round trips put the click at +1.24 s, after the panel's 1 s read time): the panel opened as I.open_read
-- opens it, its foot read, and the click on «Пусто» scheduled by the game's own timer a.click_ms later (the panel's read time is a real-time
-- callback too, READ_MS 1000 in src/tww3_mtb_ship_screen.lua); the click's foot and the seconds between the open and the click (os.clock in the
-- game) are kept for I.click_result
local function now_s() local ok, t = pcall(os.clock); return ok and t or nil end
function I.open_click(a)
  local t0 = now_s()
  local out = I.open_read(a)
  out.opened_at = t0
  ST.click = {scheduled_ms = a.click_ms}
  local ok, err = pcall(function()
    core:get_tm():real_callback(function()
      local okc, r = pcall(I.pick_read, {group = a.group, option = a.option})
      ST.click.result = okc and r or {err = flat(r)}
      local t1 = now_s()
      ST.click.after_s = (t0 and t1) and (t1 - t0) or nil
    end, a.click_ms, 'tww3_mtb_ch_report_click')
  end)
  out.scheduled = ok and 'scheduled' or flat(err)
  return out
end
function I.click_result() return ST.click or {} end

-- C: a click on a kind of the place's picker (the area, then the card, the panel's own handlers) and the foot row read right after
function I.pick_read(a)
  local s = screen()
  local v = view()
  if v and v.tab ~= 'ship' then s.click('mtb_tab_ship') end      -- a tab's click changes no line of the foot
  local ar = v and v.crewAreas[a.group]
  if not (ar and ar.open) then s.click('mtb_crew_area_' .. a.group) end
  s.click('mtb_crew_card_pick_' .. a.group .. ':' .. a.option)
  v = view()
  local foot, ftip = foot_drawn(v)
  return {foot = foot, foot_tip = ftip, model_report = s.M.report(), model_message = s.M.message(), log = I.log_since({has = 'report'}).lines}
end

-- D: the demolish's round button over the selected slot as the game holds it: shown, its tooltip, its box; hover: the game's SimulateMouseOn (the
-- game's own tooltip comes on a real mouse; whether a simulated one brings it is what the picture shows)
function I.raze_read(a)
  local s, v = screen(), view()
  local r = v and v.raze
  if not r then return {raze = 'none'} end
  local out = {shown = vis(r.uic), tooltip = tip(r), box = box(r, 60), ok = v.razeOk, selected = v.options}
  if v.options then out.model_preview = s.M.demolish_preview(v.options) end
  if a.hover then pcall(function() r.uic:SimulateMouseOn() end); out.hovered = true end
  return out
end

-- ---------------- stage 4 (docs/design/port-to-game.md 9.3): the stock horde tab, the message under the panel, a dilemma, no memreader ----------------
-- The stock horde tab of buildings and the army's tab, by their paths only (src/tww3_mtb_ship_uic.lua ENGINE.horde_tab_path: never a walk over
-- the game's components; a walk of the units panel broke the bindings, run 20261104-191037)
local function by_path(...) local ok, c = pcall(find_uicomponent, root_ui(), ...); return ok and c or nil end
local function horde_tab() return by_path('units_panel', 'main_units_panel', 'tabgroup', 'tab_horde_buildings') end
local function army_tab() return by_path('units_panel', 'main_units_panel', 'tabgroup', 'tab_army') end
local function state_of(u) if not u then return nil end; local ok, s = pcall(function() return u:CurrentState() end); return ok and s or nil end
-- the tab as the game holds it: shown (own flag, from the root), its state, the army tab's state, the horde's slots on the screen, the bindings
-- (Id() a string); the mod's own account beside (S.horde_tab_on, how often it hid the tab), never instead
function I.tab_read()
  local s = screen()
  local t, a = horde_tab(), army_tab()
  local out = {tab = t and vis(t) or 'none', tab_state = state_of(t), army = a and vis(a) or 'none', army_state = state_of(a)}
  local list = find_uicomponent(root_ui(), 'horde_slot_list')
  out.slots_on_screen = list and vfr(list) or false
  local okb, id = pcall(function() return core:get_ui_root():Id() end)
  out.bindings = okb and type(id) == 'string'
  local up = by_path('units_panel')
  out.units_panel = up and vis(up) or 'none'
  out.mod_says = {watch = s and s.horde_tab_on or false, hidden = s and s.horde_tab_hidden or 0}
  if s and s.game and s.game.malakai_selected then local ok, v = pcall(s.game.malakai_selected); out.malakai_selected = ok and v or ('ERR ' .. flat(v)) end
  return out
end
-- Malakai selected as the player selects him (the game's own command, tools/tests/prog_lib.lua select_malakai), no read in the same call
function I.select_malakai()
  local ok, e = pcall(function()
    pcall(function() CampaignUI.ClearSelection() end)
    common.call_context_command('CcoCampaignCharacter', tostring(PP.malakai():command_queue_index()), 'SelectAndZoom(false)')
  end)
  return {selected = ok, err = (not ok) and flat(e) or nil}
end
-- a tab of the units panel clicked as the player's click arrives (SimulateLClick); 'horde' only with the watch off (S4.2)
function I.tab_click(a)
  local u = a.tab == 'horde' and horde_tab() or army_tab()
  if not u then return {clicked = false, why = 'no ' .. tostring(a.tab) .. ' tab'} end
  local ok, e = pcall(function() u:SimulateLClick() end)
  return {clicked = ok, err = (not ok) and flat(e) or nil}
end
-- the screen's watch of the tab on or off (S.horde_tab): off shows the tab again (the panel's own failure path)
function I.tab_watch(a)
  local s = screen()
  s.horde_tab(a.on and true or false)
  return {on = s.horde_tab_on}
end
-- the panel closed by its own cross (the player's way: S.click of the cross, src/tww3_mtb_ship_screen.lua)
function I.cross()
  local s = screen()
  s.click('mtb_ship_close')
  return {open = s.is_open(), look = look()}
end
-- the game's events panel and the panel: what the player sees now
function I.message_read()
  local s = screen()
  local e = events_panel()
  local lay, shown = e and find_uicomponent(e, 'event_layouts') or nil, {}
  if lay then for _, k in ipairs(kids(lay)) do if vfr(k) then shown[#shown + 1] = uid(k) end end end
  local okb, b = pcall(I.blocker)
  return {events = e and vis(e) or 'none', layouts = shown, is_open = s and s.is_open() or false, look = look(), blocker = okb and b or {adapter = 'ERR ' .. flat(b)}}
end
-- the panel open (as the HUD's button opens it: its handler), then ONE incident: the message must go under the panel at once (the watch hides it
-- within 250 ms), the panel stays; the events panel read 0.5 s after the game heard the incident, by the game's own timer
function I.incident_open(a)
  ST.late = nil
  core:remove_listener('tww3_mtb_ch_incident_late')
  core:add_listener('tww3_mtb_ch_incident_late', 'IncidentOccuredEvent', true, function()
    core:remove_listener('tww3_mtb_ch_incident_late')
    pcall(function()
      core:get_tm():real_callback(function() local ok, m = pcall(I.message_read); ST.late = ok and m or {err = flat(m)} end, 500, 'tww3_mtb_ch_message_late')
    end)
  end, true)
  return I.incident(a)
end
function I.late_read() return {late = ST.late, heard = ST.incidents or {}, now = I.message_read()} end
-- ONE dilemma by script whose two choices change nothing (the game's own builder, as mc_cult_of_haendryk.lua makes its loan dilemma; both
-- payloads text_display dummy_do_nothing): the game's DilemmaIssuedEvent and its panel, nothing else
ST.dilemmas = ST.dilemmas or {}
function I.dilemma(a)
  ST.dilemmas = {}
  core:remove_listener('tww3_mtb_ch_dilemma')
  core:add_listener('tww3_mtb_ch_dilemma', 'DilemmaIssuedEvent', true, function(c)
    local okk, k = pcall(function() return c:dilemma() end)
    ST.dilemmas[#ST.dilemmas + 1] = okk and tostring(k) or 'issued'
  end, true)
  local ok, e = pcall(function()
    local d = cm:create_dilemma_builder(a.key)
    local p = cm:create_payload()
    for _, choice in ipairs({'FIRST', 'SECOND'}) do
      p:text_display('dummy_do_nothing')
      d:add_choice_payload(choice, p)
      p:clear()
    end
    cm:launch_custom_dilemma_from_builder(d, cm:get_faction(FACTION))
  end)
  return {key = a.key, call = ok and 'launched' or ('ERR ' .. flat(e)), heard = ST.dilemmas}
end
function I.dilemma_read() return {heard = ST.dilemmas or {}, blocker = I.blocker(), look = look(), hud = I.hud({refresh = true}), windows = I.game_windows()} end
-- S4.8 without memreader Plus, as the crew module stands when it cannot write the seats (its status 'stock: <why>', src/tww3_mtb_crew.lua
-- report; the adapter's crew_fixed reads it): set for this step only, put back after. NOT a launch without memreader: the module's own state
function I.crew_stock(a)
  local c = crew()
  if a.on then ST.crew_status = c.status; c.status = 'stock: session test (S4.8, no memreader simulated)'
  elseif ST.crew_status ~= nil then c.status = ST.crew_status; ST.crew_status = nil end
  local s = screen()
  if s.game and s.game.invalidate then pcall(s.game.invalidate) end
  return {status = tostring(c.status)}
end
-- the picker of a place opened and a kind's card clicked, everything read back from the game's components: the foot of the picker, the panel's foot
-- row, the gold, the model's order (the mod's own account, beside)
function I.pick_fixed(a)
  local s = screen()
  local before = gold()
  local r = I.open_picker({group = a.group})
  if not r.opened then return r end
  local v = view()
  local ar = v.crewAreas[a.group]
  local picker_foot = ar.foot and drawn(ar.foot) or nil
  local picker_tip = ar.foot and tip(ar.foot).text or nil
  s.click('mtb_crew_card_pick_' .. a.group .. ':' .. a.option)
  v = view()
  local foot, ftip = foot_drawn(v)
  return {picker_foot = picker_foot, picker_tip = picker_tip, foot = foot, foot_tip = ftip, gold_before = before, gold_after = gold(),
          order = s.M.crew_order(a.group), want_foot = s.M.CREW_FIXED_FOOT, hud = I.hud({refresh = true})}
end
-- S4.3 the army's own recruitment (the game's window, В7 (а)): the button by its path, its state; its click; the recruitment panel on the screen;
-- the first recruitable unit card shown (a walk of the recruitment panel's VISIBLE subtree only, its id ending in _recruitable), clicked; gold
local function ends(s, tail) return type(s) == 'string' and #s >= #tail and ssub(s, #s - #tail + 1) == tail end
local function vfind_tail(u, tail, depth)
  depth = depth or 0
  if depth > 12 or not vfr(u) then return nil end
  if ends(uid(u), tail) then return u end
  for _, k in ipairs(kids(u)) do local f = vfind_tail(k, tail, depth + 1); if f then return f end end
  return nil
end
local RECRUIT_BUTTON = {'units_panel', 'main_units_panel', 'button_group_army', 'button_recruitment'}
local RECRUIT_PANELS = {'units_recruitment', 'recruitment_docker', 'recruitment_options'}
function I.recruit_open()
  local b = by_path(RECRUIT_BUTTON[1], RECRUIT_BUTTON[2], RECRUIT_BUTTON[3], RECRUIT_BUTTON[4]) or find_uicomponent(root_ui(), 'button_recruitment')
  local out = {button = b and vis(b) or 'none', state = state_of(b), gold = gold()}
  if b and vfr(b) then local ok, e = pcall(function() b:SimulateLClick() end); out.clicked = ok and 'sent' or flat(e) else out.clicked = 'not visible: not clicked' end
  return out
end
function I.recruit_read(a)
  local out = {gold = gold(), panels = {}}
  local panel
  for _, n in ipairs(RECRUIT_PANELS) do
    local p = find_uicomponent(root_ui(), n)
    out.panels[n] = p and vis(p) or 'none'
    if p and vfr(p) and not panel then panel = p; out.panel = n end
  end
  if a and a.click and panel then
    local card = vfind_tail(panel, '_recruitable')
    out.card = card and path_of(card) or 'none shown'
    if card then local ok, e = pcall(function() card:SimulateLClick() end); out.card_clicked = ok and 'sent' or flat(e) end
  end
  local okq, q = pcall(function() return PP.malakai():military_force():unit_list():num_items() end)
  out.units = okq and q or nil
  return out
end
function I.recruit_close()
  local CUI = ENV.CampaignUI or _G.CampaignUI
  local ok = false
  for _, n in ipairs(RECRUIT_PANELS) do ok = pcall(function() CUI.ClosePanel(n) end) or ok end
  return {closed = ok}
end
-- the bindings after the tab's watch ran for turns (port_probe.lua's canary: the game's strings, the root, the turn) and the tab's own Id
function I.canary()
  local out = {}
  local function check(label, fn) local ok, v = pcall(fn); out[label] = ok and (v and true or false) or ('ERR ' .. flat(v)) end
  check('sub_lua', function() return ssub('abcdef', 2, 3) == 'bc' end)
  check('game string.sub', function() return string.sub('abcdef', 2, 3) == 'bc' end)
  check('root Id string', function() return type(core:get_ui_root():Id()) == 'string' end)
  check('root Width number', function() return type(core:get_ui_root():Width()) == 'number' end)
  check('turn_number number', function() return type(cm:turn_number()) == 'number' end)
  check('the horde tab Id string', function() local t = horde_tab(); return t == nil or type(t:Id()) == 'string' end)
  check('the army tab state string', function() local t = army_tab(); return t == nil or type(t:CurrentState()) == 'string' end)
  local s = screen()
  out.watch = s and s.horde_tab_on or false
  out.hidden = s and s.horde_tab_hidden or 0
  out.turn = cm:turn_number()
  return out
end

-- ---------------------------------------------------------------- the places (session crew_places, 28.11.2026) ----------------------------------------------------------------
-- The hull as the GAME holds it: the land unit's pointer to its mount row (the hull's look: harpoon or not, patches over the bays that are not there),
-- read from the game's database through memreader Plus, read only: the same walk as the crew module's write_mounts (src/tww3_mtb_crew.lua), the
-- offset found by the pointer's value among the rows of CONFIG.hull_mounts. The mod's own code (its rule over its get()) is logged beside, marked so.
-- The fake game has no memory: it answers with what its recorder of the crew module's write holds (fake_hull_code), marked «fake».
local DB_ROOT = '48 8B 0D ?? ?? ?? ?? 4C 8B C0 48 8B 91 ?? ?? ?? ?? 48 8B CB E8 ?? ?? ?? ?? 48 85 C0 74 ?? 48 8B 0D ?? ?? ?? ?? 48 89 81'
local TABLE_MARK = '48 8D 41 28 48 89 02 48 8B 41 58 49 89 00 C3'
local function db_tables(mr)
  local root, count = mr.find_pattern(DB_ROOT)
  if count ~= 1 then error('database pattern matched ' .. tostring(count) .. ' times') end
  local mark, mark_count = mr.find_pattern(TABLE_MARK)
  if mark_count ~= 1 then error('table pattern matched ' .. tostring(mark_count) .. ' times') end
  local app = mr.add(mr.add(root, 7), mr.read_int32(root, 3, true))
  local db = mr.read_pointer(mr.read_pointer(app, 0), mr.read_int32(root, 13, true))
  local found = {}
  for i = 0, 1812 - 1 do
    local t = mr.read_pointer(db, i * 0x38)
    if not mr.is_null(t) and mr.read_chain(t, 0, 0) == mark then found[mr.read_string(mr.read_pointer(t, 0x58), 0)] = t end
  end
  return found
end
local function db_row(mr, t, key)
  local node = mr.map_find_key(mr.add(t, 0x28), key)
  if not node then error('no row ' .. key) end
  local _, data = mr.read_array(t, 0x08)
  return mr.read_pointer(data, mr.read_uint32(node, 0x20) * 8)
end
function I.hull_read()
  local c = crew()
  local cfg = c and c.config and c.config() or {}
  local out = {mounts = cfg.hull_mounts}
  local okg, choice = pcall(c.get)
  if okg and cfg.groups then
    out.mod_code = (choice.harpoon == cfg.groups.harpoon.start and 'n' or 'h') .. (choice.cannons == 'none' and 'c' or '')
      .. ((choice.bombs == 'none' or choice.bombs == 'empty') and 'b' or '')
    out.mod_choice = choice
  end
  local mr = _G.memreader_plus
  if not mr then
    if _G.fake_hull_code ~= nil then out.from, out.code = 'fake (the recorder of the crew module\'s write)', _G.fake_hull_code
    else out.from, out.err = 'none', 'no memreader Plus' end
    out.row = out.code and (cfg.hull_mounts or {})[out.code] or nil
    return out
  end
  local ok, err = pcall(function()
    local found = db_tables(mr)
    if not (found.land_units and found.mounts) then error('tables not found') end
    local lu = db_row(mr, found.land_units, cfg.land_unit)
    local by_ptr = {}
    for code, key in pairs(cfg.hull_mounts or {}) do by_ptr[tostring(db_row(mr, found.mounts, key))] = code end
    for o = 0, 0x400, 8 do
      local code = by_ptr[tostring(mr.read_pointer(lu, o))]
      if code then out.offset, out.code = o, code; break end
    end
    out.from = 'memory (land unit ' .. tostring(cfg.land_unit) .. ')'
    if not out.code then out.err = 'no pointer of a hull mount row in the land unit (0..0x400)' end
  end)
  if not ok then out.from, out.err = 'memory', flat(err) end
  out.row = out.code and (cfg.hull_mounts or {})[out.code] or nil
  return out
end

-- Each place as the panel DRAWS it (the game's components: own visibility, the texts they hold), never the model's word: on the ship tab the
-- place's area, its empty layer, the kind's layer shown on the blueprint (crew_<g>_<kind>), the sketch of a kind coming, the tags; the parts of
-- the drawing at their stage (pencil / build / ink); beside the tree the row of the place (padlock, name, the state line, its tooltip). a.groups.
function I.place_read(a)
  local s = screen()
  if not s.is_open() then local ok, e = s.open(); if not ok then return {opened = false, why = flat(e)} end end
  -- an open picker first closed by its own cross, as the player does (a click elsewhere only closes it: src/tww3_mtb_ship_ui.lua click)
  for g, ar in pairs((view() or {}).crewAreas or {}) do if ar.open then s.click('mtb_crew_close_' .. g) end end
  -- the rows beside the tree are painted only while the buildings tab is shown (src/tww3_mtb_ship_ui.lua refresh: paintShipColumn when not
  -- ship): read there first, then the ship tab's blueprint
  s.click('mtb_tab_tree')
  if s.panel and s.panel.refresh then pcall(s.panel.refresh) end
  local rows_read = {}
  do
    local v0 = view()
    local col0 = v0.column
    for _, g in ipairs(a.groups or {}) do
      local row = col0 and col0.rows and col0.rows[g]
      if row then
        -- the tooltip as the game's own component holds it (GetTooltipText; tip_from 'game'), the wrapper's only when the game would not answer
        local t = tip(row.hit)
        rows_read[g] = {padlock = vis(uic_of(row.padlock)), name = drawn(row.name), state = drawn(row.state), tip = t.text, tip_from = t.from,
                        waiting = vis(uic_of(row.waiting)), box = box(row.hit, 4)}
      end
      local set = col0 and col0.crew and col0.crew[g]
      if set then
        local shown = {}
        for k, c in pairs(set.layers or {}) do local x = vis(uic_of(c)); if x and x.own then shown[#shown + 1] = k end end
        table.sort(shown)
        rows_read[g] = rows_read[g] or {}
        rows_read[g].mini_layers = shown
      end
    end
  end
  s.click('mtb_tab_ship')
  if s.panel and s.panel.refresh then pcall(s.panel.refresh) end
  local v = view()
  local out = {opened = true, places = {}, parts = {}, mini_parts = {}}
  local function shown_keys(set)
    local keys = {}
    for k, c in pairs(set or {}) do local x = vis(uic_of(c)); if x and x.own then keys[#keys + 1] = k end end
    table.sort(keys)
    return keys
  end
  local function stage_of(layers)
    local st = {}
    for _, name in ipairs({'pencil', 'build', 'ink'}) do
      local c = layers and layers[name]
      if c then local x = vis(uic_of(c)); if x and x.own then st[#st + 1] = name end end
    end
    return table.concat(st, '+')
  end
  for part, layers in pairs(v.layers or {}) do out.parts[part] = stage_of(layers) end
  local col = v.column
  for part, layers in pairs(col and col.layers or {}) do out.mini_parts[part] = stage_of(layers) end
  for _, g in ipairs(a.groups or {}) do
    local ar = v.crewAreas and v.crewAreas[g]
    local p = {}
    if ar then
      p.area = vis(uic_of(ar.area))
      p.empty = ar.empty and vis(uic_of(ar.empty)) or 'none'
      p.layers = shown_keys(ar.layers)
      local known = {}
      for k in pairs(ar.layers or {}) do known[#known + 1] = k end
      table.sort(known)
      p.known_layers = known
      p.sketches = shown_keys(ar.sketches)
      p.tags = shown_keys(ar.tags)
      p.area_box = box(ar.area, 10)
    else
      p.area = 'none (no crew area of ' .. g .. ' on the ship tab)'
    end
    p.row = rows_read[g]
    out.places[g] = p
  end
  out.look = look()
  return out
end
-- a tab of the panel by its own click ('ship' | 'tree'): the picture of the rows beside the tree after place_read
function I.show_tab(a)
  local s = screen()
  if not s.is_open() then local ok, e = s.open(); if not ok then return {opened = false, why = flat(e)} end end
  for g, ar in pairs((view() or {}).crewAreas or {}) do if ar.open then s.click('mtb_crew_close_' .. g) end end
  s.click('mtb_tab_' .. a.tab)
  if s.panel and s.panel.refresh then pcall(s.panel.refresh) end
  return {opened = true}
end

-- this file's own smoke: every read once, protected
function CH.smoke()
  local lines = {}
  for _, name in ipairs({'crew', 'barge', 'look', 'hud', 'log_mark', 'game_windows', 'tab_read', 'canary', 'message_read', 'hull_read'}) do
    local ok, r = protect(I[name], {})
    lines[#lines + 1] = 'S\t' .. name .. '\t' .. (ok and 'ok' or ('ERR ' .. flat(r)))
  end
  return table.concat(lines, '\n')
end

function CH.run(name, args)
  local scr = screen()
  if scr and scr.game and scr.game.invalidate then pcall(scr.game.invalidate) end
  local fn = I[name]
  local out
  if not fn then out = {ok = false, err = 'no item ' .. tostring(name)}
  else
    local ok, res = protect(fn, args or {})
    out = {ok = ok, data = ok and res or nil, err = (not ok) and tostring(res) or nil}
  end
  out.item = name
  local okj, text = pcall(J, out)
  if not okj or type(text) ~= 'string' then text = '{"ok":false,"item":"' .. tostring(name) .. '","err":"encoder failed"}' end
  return text
end

return 'ready'
