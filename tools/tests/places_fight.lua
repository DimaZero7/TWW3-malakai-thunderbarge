-- The places' battle (tools/tests/crew_places_session.py through tools/crew_cycle.py Session.battle: prelude, order_code, until_code, harpoon).
-- crew_lib (C) is prepended, crew_fight.lua gave the lord's unit a controller (_G.mtb_crew_uc) and named the enemy (_G.mtb_crew_enemy), and
-- ammo_fight.lua's keep_enemy holds the enemy still and unkillable, so the distance is ours and the fight lasts as long as the places need.
--
-- What makes each place fire (the old ammunition battles of 03.11, run 20261103-131208, proved every one of them this way):
--   the rail's rifles, the bow guns (ap_cannon_left/right) and the cupolas' grenades or axes: a standoff at 45..95 m (70 m ordered), inside every
--     gun's range (the shortest, the axes and the boosted bow cannon, 100..110 m), the barge turned by its own movement;
--   the guns that have not fired 40 s into the standoff: the barge sent over the target for a moment (their angle may be wrong at the standoff);
--   the bomb bays (four hatches in the keel, the bombs fall straight down): the barge over the enemy (attack_unit flies it over the target),
--     once the standoff's guns fired or 60 battle seconds passed; back to the standoff when the bombs fell;
--   the harpoon (an ability, «Копьё Грунгни», once a battle, 300 m): the player's click on it, which is the unit controller's
--     perform_special_ability on the nearest enemy (P.harpoon, called by the driver once the crew fired); its use is read back as
--     can_perform_special_ability true before, false after.
local P = _G.mtb_places or {}
_G.mtb_places = P
local floor = math.floor

local function now() return bm:time_elapsed_ms() / 1000 end
local function enemies()
  local out = {}
  local armies = _G.mtb_crew_enemy:armies()
  for i = 1, armies:count() do
    local us = armies:item(i):units()
    for j = 1, us:count() do out[#out + 1] = us:item(j) end
  end
  return out
end
local function nearest()
  local up = C.lord_unit():position()
  local best, best_d
  for _, unit in ipairs(enemies()) do
    if unit:number_of_men_alive() > 0 then
      local p = unit:position()
      local dx, dz = p:get_x() - up:get_x(), p:get_z() - up:get_z()
      local d = math.sqrt(dx * dx + dz * dz)
      if not best_d or d < best_d then best, best_d = unit, d end
    end
  end
  return best, best_d, up
end
local function ammo() return (tww3_mtb_ammo and tww3_mtb_ammo.read and tww3_mtb_ammo.read()) or {} end
local function fired(g) local r = ammo()[g]; return (r and r.shots and r.shots > 0) and true or false end
local function wants(g) for _, x in ipairs(P.want or {}) do if x == g then return true end end; return false end

-- the groups that must fire (comma list: cannons, bombs, cupolas, malakai, rifles) and the harpoon's ability key ('' none)
function P.setup(groups, harpoon_key)
  P.want = {}
  for g in string.gmatch(groups or '', '[^,%s]+') do P.want[#P.want + 1] = g end
  P.harpoon_key = (harpoon_key ~= nil and harpoon_key ~= '') and harpoon_key or nil
  P.t0, P.stand_at, P.moved, P.phase, P.harpoon_fired, P.harpoon_before = nil, nil, nil, 'standoff', nil, nil
  local lord = C.lord_unit()
  local have = P.harpoon_key and lord and lord:can_perform_special_ability(P.harpoon_key)
  return 'places: want ' .. table.concat(P.want, ',') .. '; harpoon ' .. tostring(P.harpoon_key) .. ' can now ' .. tostring(have)
end

function P.order()
  local target, d, up = nearest()
  if not target then return 'no enemy' end
  local uc = _G.mtb_crew_uc
  local t = now()
  P.t0 = P.t0 or t
  if d > 120 and P.phase ~= 'over' then
    uc:goto_location(target:position(), true)
    return 'moving ' .. floor(d)
  end
  local stand_done = (not wants('cannons') or fired('cannons')) and (not wants('cupolas') or fired('cupolas'))
  if wants('bombs') and not fired('bombs') and (stand_done or t - P.t0 > 60) then
    P.phase = 'over'
    uc:attack_unit(target, true, true)
    return 'over ' .. floor(d)
  end
  if P.phase == 'over' then P.phase, P.stand_at = 'standoff', nil end
  P.stand_at = P.stand_at or t
  if wants('cannons') and not fired('cannons') and t - P.stand_at > 40 and t - (P.moved or 0) > 25 then
    P.moved = t
    uc:attack_unit(target, true, true)
    return 'over for the guns ' .. floor(d)
  end
  if d < 45 or d > 95 then
    local p = target:position()
    local dx, dz = up:get_x() - p:get_x(), up:get_z() - p:get_z()
    local len = math.max(d, 1)
    local goal = battle_vector:new()
    goal:set_x(p:get_x() + dx / len * 70)
    goal:set_y(up:get_y())
    goal:set_z(p:get_z() + dz / len * 70)
    uc:goto_location(goal, true)
    return 'to 70 m from ' .. floor(d)
  end
  return 'holding ' .. floor(d)
end

-- the harpoon once, on the nearest enemy within max_range (its 300 m less a margin): «fired …» or «wait: …». ground: the call at the target's
-- position (the driver's second try when the unit-targeted call left the ability ready)
function P.harpoon(max_range, ground)
  if not P.harpoon_key then return 'wait: no harpoon in the plan' end
  if P.harpoon_fired and not ground then return 'wait: already fired' end
  local lord = C.lord_unit()
  local target, d = nearest()
  if not target then return 'wait: no enemy' end
  if d > max_range then return 'wait: the nearest enemy at ' .. floor(d) .. ' m' end
  local can = lord:can_perform_special_ability(P.harpoon_key)
  if not can then return 'wait: can_perform_special_ability false at ' .. floor(d) .. ' m' end
  local ok, err
  if ground then
    ok, err = pcall(function() _G.mtb_crew_uc:perform_special_ability_ground(P.harpoon_key, target:position()) end)
  else
    ok, err = pcall(function() _G.mtb_crew_uc:perform_special_ability(P.harpoon_key, target) end)
  end
  if not ok then
    local ok2, err2 = pcall(function() _G.mtb_crew_uc:perform_special_ability_ground(P.harpoon_key, target:position()) end)
    if not ok2 then return 'wait: the call failed: ' .. tostring(err) .. ' / ' .. tostring(err2) end
  end
  P.harpoon_fired = true
  P.harpoon_before = {can = can, d = floor(d), t = now(), target = target:type()}
  return 'fired ' .. (ground and 'at the ground under ' or 'at ') .. target:type() .. ' ' .. floor(d) .. ' m (can before true)'
end
function P.harpoon_after()
  local lord = C.lord_unit()
  return 'can after ' .. tostring(lord:can_perform_special_ability(P.harpoon_key)) .. ', ' .. floor(now() - ((P.harpoon_before or {}).t or now())) .. ' s after the call'
end

-- «done» once every wanted group counted a shot and the harpoon is out; else what is missing
function P.done()
  local missing = {}
  for _, g in ipairs(P.want or {}) do if not fired(g) then missing[#missing + 1] = g end end
  if P.harpoon_key and not P.harpoon_fired then missing[#missing + 1] = 'harpoon' end
  if #missing == 0 then return 'done' end
  return 'wait ' .. table.concat(missing, ',')
end

return 'places helpers loaded'
