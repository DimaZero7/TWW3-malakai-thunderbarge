-- Modular crew experiments (docs/design/modular-crew.md). Prepended to the crew_*.lua scenarios by tools/crew_lua.py.
-- Reads the game's tables through memreader Plus and writes only the seat list of our own land unit, nothing else.
local mr = _G.memreader_plus
local LAND_UNIT = "mtb_dwf_cha_malakai_thunderbarge"
local DB_ROOT = '48 8B 0D ?? ?? ?? ?? 4C 8B C0 48 8B 91 ?? ?? ?? ?? 48 8B CB E8 ?? ?? ?? ?? 48 85 C0 74 ?? 48 8B 0D ?? ?? ?? ?? 48 89 81'
local TABLE_VT = '48 8D 41 28 48 89 02 48 8B 41 58 49 89 00 C3'
local SLOTS, SLOT_SIZE = 1812, 0x38
local C = {mr = mr, LAND_UNIT = LAND_UNIT}

local function db()
  local root, count = mr.find_pattern(DB_ROOT)
  if count ~= 1 then error("database pattern matched " .. tostring(count)) end
  local app = mr.add(mr.add(root, 7), mr.read_int32(root, 3, true))
  return mr.read_pointer(mr.read_pointer(app, 0), mr.read_int32(root, 13, true))
end

local cached = {}
function C.table(name)
  if cached[name] then return cached[name] end
  local d, vt = db(), mr.find_pattern(TABLE_VT)
  for i = 0, SLOTS - 1 do
    local t = mr.read_pointer(d, i * SLOT_SIZE)
    if not mr.is_null(t) and mr.read_chain(t, 0, 0) == vt then
      cached[mr.read_string(mr.read_pointer(t, 0x58), 0)] = t
    end
  end
  return cached[name] or error("no table " .. name)
end

function C.row(table_name, key)
  local t = C.table(table_name)
  local node = mr.map_find_key(mr.add(t, 0x28), key)
  if not node then error("no key " .. key .. " in " .. table_name) end
  local index = mr.read_uint32(node, 0x20)
  local size, data = mr.read_array(t, 0x08, true)
  return mr.read_pointer(data, index * 8), index
end

-- The seat list of the land unit: capacity, size, data pointer.
function C.seats(unit_key)
  local lu = C.row("land_units", unit_key or LAND_UNIT)
  local cap, size = mr.read_uint32(lu, 0x48), mr.read_uint32(lu, 0x4c)
  local data = mr.read_pointer(lu, 0x50)
  local out = {cap = cap, size = size, data = data, lu = lu, seats = {}}
  for i = 0, size - 1 do
    local p = mr.read_pointer(data, i * 0x18)
    out.seats[i + 1] = {i = i, key = mr.read_string(p, 8), ptr = p, ap = C.ap(data, i)}
  end
  return out
end

-- The attachment point of element i. The element holds a pointer to the name.
function C.ap(data, i)
  local a = mr.read_pointer(data, i * 0x18 + 8)
  if mr.is_null(a) then return nil end
  local ok, s = pcall(mr.read_string, a, 0)
  return ok and s or nil
end

-- seats_map: {ap_name = personality_key}. Fails before any write if the list does not look right.
function C.apply(seats_map)
  local s = C.seats()
  if s.size ~= 29 or s.cap ~= 29 then error("seat list is " .. s.size .. "/" .. s.cap .. ", not 29") end
  local done, wanted = {}, 0
  for _ in pairs(seats_map) do wanted = wanted + 1 end
  local known = 0
  for _, seat in ipairs(s.seats) do
    if seat.ap and seats_map[seat.ap] then known = known + 1 end
  end
  if known ~= wanted then error("only " .. known .. " of " .. wanted .. " seats found") end
  for _, seat in ipairs(s.seats) do
    if seat.ap and seats_map[seat.ap] then
      local p = C.row("battle_personalities", seats_map[seat.ap])
      if mr.read_string(p, 8) ~= seats_map[seat.ap] then error("row check failed for " .. seats_map[seat.ap]) end
      mr.write(s.data, seat.i * 0x18, p)
      done[#done + 1] = seat.ap .. "=" .. seats_map[seat.ap]
    end
  end
  return done
end

function C.list()
  local s = C.seats()
  local lines = {"size " .. s.size .. " cap " .. s.cap}
  for _, seat in ipairs(s.seats) do lines[#lines + 1] = seat.i .. " " .. tostring(seat.ap) .. " " .. seat.key end
  return table.concat(lines, "\n")
end

-- In a battle: script unit of the land unit and the game's unit behind it.
function C.lord_unit()
  local alliances = bm:alliances()
  for a = 1, alliances:count() do
    local armies = alliances:item(a):armies()
    for i = 1, armies:count() do
      local us = armies:item(i):units()
      for j = 1, us:count() do
        if us:item(j):type() == LAND_UNIT then return us:item(j) end
      end
    end
  end
end

function C.battle_unit(u)
  local lu = C.row("land_units", LAND_UNIT)
  local base = mr.ud_topointer(u)
  local function try(p, off)
    local ok, v = pcall(mr.read_pointer, p, off)
    if ok and not mr.is_null(v) then return v end
  end
  local function is_unit(p)
    return p and try(p, 0x50) == lu
  end
  if is_unit(base) then return base, "self" end
  for _, off in ipairs({8, 0x10, 0x18, 0x20, 0x28}) do
    local p = try(base, off)
    if is_unit(p) then return p, off end
    if p then
      for _, off2 in ipairs({0, 8, 0x10, 0x18}) do
        local q = try(p, off2)
        if is_unit(q) then return q, off * 256 + off2 end
      end
    end
  end
end

-- What each living man of the lord's unit really has: the live pointers man -> seat -> row -> stats -> weapon.
function C.men()
  local u = C.lord_unit()
  if not u then return "no lord" end
  local bu, how = C.battle_unit(u)
  if not bu then return "no battle unit, script object at " .. mr.tostring(mr.ud_topointer(u)) end
  local lines = {"script " .. u:number_of_men_alive() .. "/" .. u:initial_number_of_men() .. " via " .. tostring(how)}
  local pos = u:position()
  lines[#lines + 1] = string.format("unit at %.1f %.1f %.1f bearing %.0f", pos:get_x(), pos:get_y(), pos:get_z(), u:bearing())
  local function where(m)
    local ok, x, y, z = pcall(function() return mr.read_float(m, 0x88), mr.read_float(m, 0x8c), mr.read_float(m, 0x90) end)
    return ok and string.format("at %.1f %.1f %.1f", x, y, z) or "at ?"
  end
  for _, vec_off in ipairs({0x110, 0x180}) do
    local size = mr.read_uint32(bu, vec_off + 4)
    local data = mr.read_pointer(bu, vec_off + 8)
    lines[#lines + 1] = string.format("vector %x: %d", vec_off, size)
    for i = 0, size - 1 do
      local m = mr.read_pointer(data, i * 8)
      local ok, text = pcall(function()
        local e = mr.read_pointer(m, 0xb70)
        if mr.is_null(e) then return "no seat" end
        local p = mr.read_pointer(e, 0)
        local ap = mr.read_pointer(e, 8)
        local w, st = "-", mr.read_pointer(p, 0x38)
        if not mr.is_null(st) then
          local mw = mr.read_pointer(st, 0x20)
          w = mr.is_null(mw) and "no_missile" or tostring(select(2, pcall(mr.read_string, mw, 8)))
        end
        local va = mr.read_pointer(p, 0x28)
        return tostring(mr.is_null(ap) and "?" or mr.read_string(ap, 0)) .. " " .. mr.read_string(p, 8) .. " var=" .. (mr.is_null(va) and "-" or mr.read_string(va, 0x18)) .. " anim=" .. mr.read_string(p, 0x18) .. " w=" .. w
      end)
      lines[#lines + 1] = i .. " " .. (ok and text or "not a seated man") .. " " .. where(m)
    end
  end
  return table.concat(lines, "\n")
end

-- Vectors of the battle unit with about 29 entries whose entries have a seat pointer: where the riders are kept.
function C.vectors()
  local u = C.lord_unit()
  local bu = C.battle_unit(u)
  local out = {}
  for off = 0x60, 0x400, 8 do
    local ok, cap, size, data = pcall(function()
      return mr.read_uint32(bu, off), mr.read_uint32(bu, off + 4), mr.read_pointer(bu, off + 8)
    end)
    if ok and size >= 1 and size <= cap and cap <= 4096 and not mr.is_null(data) then
      local ok2, key = pcall(function()
        local m = mr.read_pointer(data, 0)
        local e = mr.read_pointer(m, 0xb70)
        return mr.read_string(mr.read_pointer(e, 0), 8)
      end)
      out[#out + 1] = string.format("%x size %d %s", off, size, ok2 and tostring(key) or "-")
    end
  end
  return table.concat(out, "\n")
end

local function vec(x, y, z)
  local v = battle_vector:new(); v:set_x(x); v:set_y(y); v:set_z(z); return v
end

-- Camera relative to the lord: f forward, r right, u up; t* the point looked at.
function C.camera(f, r, up, tf, tr, tu, fov)
  local u = C.lord_unit()
  local p = u:position()
  local b = u:bearing() * 3.14159265 / 180
  local function world(a, c, d)
    return p:get_x() + math.sin(b) * a + math.cos(b) * c, p:get_y() + d, p:get_z() + math.cos(b) * a - math.sin(b) * c
  end
  local cx, cy, cz = world(f, r, up)
  local tx, ty, tz = world(tf, tr, tu)
  bm:camera():move_to(vec(cx, cy, cz), vec(tx, ty, tz), 0, false, fov or 40)
  return bm:get_current_phase_name()
end

-- Seats' places relative to the unit (forward, right, up), read from men_*.txt of a battle with the barge still.
local SEAT_AT = {ap_captain = {-4.5, 0, 4.4}, ap_cannon_left = {6.9, -1.8, 1.4}, ap_cannon_right = {6.9, 1.8, 1.4}, ap_cupola_front = {4.2, 0, 24.9}, ap_cupola_rear = {-6.2, 0, 24.7}, bow = {8, 0, 4}, cup_mid = {-1, 0, 24.9}, centre = {0, 0, 4}}

-- Camera at dist metres from a seat. az: degrees from the barge's bow, negative = its left side; el: degrees above the seat.
function C.camera_seat(name, dist, az, el, fov)
  local s = SEAT_AT[name] or error("no seat " .. name)
  local u = C.lord_unit()
  local p = u:position()
  local bearing = u:bearing() * 3.14159265 / 180
  local x = p:get_x() + math.sin(bearing) * s[1] + math.cos(bearing) * s[2]
  local y = p:get_y() + s[3]
  local z = p:get_z() + math.cos(bearing) * s[1] - math.sin(bearing) * s[2]
  local b, e = bearing + az * 3.14159265 / 180, el * 3.14159265 / 180
  local cx, cy, cz = x + math.sin(b) * math.cos(e) * dist, y + math.sin(e) * dist, z + math.cos(b) * math.cos(e) * dist
  bm:camera():move_to(vec(cx, cy, cz), vec(x, y, z), 0, false, fov)
  return string.format("seat %.1f %.1f %.1f camera %.1f %.1f %.1f", x, y, z, cx, cy, cz)
end

-- Where each seat's man stands now (world x, y, z of the first man found on it, as C.men reads them): the frames of a seat are placed from
-- these, not from the unit's bearing, so the side and the deck's height are the battle's own (tools/tests/crew_hire_session.py, 15.11).
function C.seat_positions()
  local u = C.lord_unit()
  if not u then return {} end
  local bu = C.battle_unit(u)
  local out = {}
  if not bu then return out end
  for _, vec_off in ipairs({0x110, 0x180}) do
    local size = mr.read_uint32(bu, vec_off + 4)
    local data = mr.read_pointer(bu, vec_off + 8)
    for i = 0, size - 1 do
      pcall(function()
        local m = mr.read_pointer(data, i * 8)
        local e = mr.read_pointer(m, 0xb70)
        if mr.is_null(e) then return end
        local ap = mr.read_pointer(e, 8)
        if mr.is_null(ap) then return end
        local name = mr.read_string(ap, 0)
        if not out[name] then out[name] = {x = mr.read_float(m, 0x88), y = mr.read_float(m, 0x8c), z = mr.read_float(m, 0x90)} end
      end)
    end
  end
  return out
end

-- The first man (P: C.seat_positions) other than the seat's own whose body (a column 0.35 m round, 0.3..1.5 m above his feet) the line from the
-- camera (c) to the point looked at (t) passes through, short of the last 0.6 m: «<seat> at <metres> from the camera», or nil.
function C.occluder(P, seat, cx, cy, cz, tx, ty, tz)
  local dx, dy, dz = tx - cx, ty - cy, tz - cz
  local len = math.sqrt(dx * dx + dy * dy + dz * dz)
  if len < 0.7 then return nil end
  local steps = math.max(8, math.floor(len / 0.15))
  local stop = (len - 0.6) / len
  for name, m in pairs(P) do
    if name ~= seat then
      for i = 0, steps do
        local k = i / steps
        if k > stop then break end
        local x, y, z = cx + dx * k, cy + dy * k, cz + dz * k
        local hx, hz = x - m.x, z - m.z
        if hx * hx + hz * hz < 0.35 * 0.35 and y >= m.y + 0.3 and y <= m.y + 1.5 then
          return string.format("%s at %.1f m from the camera", name, k * len)
        end
      end
    end
  end
  return nil
end

-- A camera in the frame of one seat: out = away from the seat across the deck (seat minus across, level), fwd = from the aft neighbour's seat to
-- the forward one's (made square to out), up = the world's; f, o, u the camera's offsets from the seat's man (his feet) in metres, lf, lo, lu the
-- point looked at. The unit's bearing is used for fwd only when a neighbour's seat is not read.
function C.seat_camera(seat, across, aft, fwd, f, o, u, lf, lo, lu, fov)
  local P = C.seat_positions()
  local s, a = P[seat], P[across]
  if not (s and a) then return "no position for " .. (s and across or seat) end
  local ox, oz = s.x - a.x, s.z - a.z
  local ol = math.sqrt(ox * ox + oz * oz)
  if ol < 0.5 then return "the seats " .. seat .. " and " .. across .. " are " .. string.format("%.2f", ol) .. " m apart" end
  ox, oz = ox / ol, oz / ol
  local fx, fz
  local b0, b1 = P[aft], P[fwd]
  if b0 and b1 then
    fx, fz = b1.x - b0.x, b1.z - b0.z
  else
    local b = C.lord_unit():bearing() * 3.14159265 / 180
    fx, fz = math.sin(b), math.cos(b)
  end
  local d = fx * ox + fz * oz
  fx, fz = fx - d * ox, fz - d * oz
  local fl = math.sqrt(fx * fx + fz * fz)
  if fl < 0.01 then return "no forward direction" end
  fx, fz = fx / fl, fz / fl
  local cx, cy, cz = s.x + f * fx + o * ox, s.y + u, s.z + f * fz + o * oz
  local tx, ty, tz = s.x + lf * fx + lo * ox, s.y + lu, s.z + lf * fz + lo * oz
  -- the geometry checked before the camera moves (run 20261115-095602): the barge's centre line halfway between the seat and the one across;
  -- the camera on the seat's side, at least MARGIN farther from the line than the seat (outside its rail), the point looked at between the
  -- camera and the line. Otherwise «misplaced» and no move. o < 0 (27.11: a frame from the deck behind him): the camera over the deck, between
  -- the far rail and the seat's own (at least 0.5 m inboard of it), at least 2.5 m above his feet, the point looked at farther out than the camera
  local MARGIN = 1.5
  local mx, mz = (s.x + a.x) / 2, (s.z + a.z) / 2
  local ds = (s.x - mx) * ox + (s.z - mz) * oz
  local dc = (cx - mx) * ox + (cz - mz) * oz
  local dt = (tx - mx) * ox + (tz - mz) * oz
  if o < 0 then
    if not (dc <= ds - 0.5 and dc >= -ds and u >= 2.5 and dt > dc) then
      return string.format("misplaced: from the centre line the seat %.2f m, the camera %.2f m (wanted inboard, %.2f..%.2f, at least 2.5 m up: %.1f), the point looked at %.2f m (wanted beyond the camera)",
        ds, dc, -ds, ds - 0.5, u, dt)
    end
  elseif not (dc >= ds + MARGIN and dt >= 0 and dt <= dc) then
    return string.format("misplaced: from the centre line the seat %.2f m, the camera %.2f m (wanted at least %.2f, its side), the point looked at %.2f m (wanted 0..%.2f)",
      ds, dc, ds + MARGIN, dt, dc)
  end
  -- another man of the barge between the camera and him (run 20261127-215653: «from_deck» showed a neighbour's back): «occluded», no move
  local by = C.occluder(P, seat, cx, cy, cz, tx, ty, tz)
  if by then return "occluded: " .. by end
  bm:camera():move_to(vec(cx, cy, cz), vec(tx, ty, tz), 0, false, fov or 30)
  return string.format("seat %s at %.1f %.1f %.1f, out %.2f %.2f, fwd %.2f %.2f; camera %.1f %.1f %.1f -> %.1f %.1f %.1f fov %s", seat, s.x, s.y, s.z,
    ox, oz, fx, fz, cx, cy, cz, tx, ty, tz, tostring(fov))
end

-- A camera at a proven overview position (C.camera's f, r, up relative to the lord: data/crew_cycle.json «deck», «right») looking at a seat's
-- man from his memory position (lu above his feet), with a narrow field of view: a frame of him that does not depend on the seat's own frame.
function C.camera_to_seat(f, r, up, seat, lu, fov)
  local P = C.seat_positions()
  local s = P[seat]
  if not s then return "no position for " .. seat end
  local u = C.lord_unit()
  local p = u:position()
  local b = u:bearing() * 3.14159265 / 180
  local cx, cy, cz = p:get_x() + math.sin(b) * f + math.cos(b) * r, p:get_y() + up, p:get_z() + math.cos(b) * f - math.sin(b) * r
  local by = C.occluder(P, seat, cx, cy, cz, s.x, s.y + lu, s.z)
  if by then return "occluded: " .. by end
  bm:camera():move_to(vec(cx, cy, cz), vec(s.x, s.y + lu, s.z), 0, false, fov)
  return string.format("seat %s at %.1f %.1f %.1f; camera %.1f %.1f %.1f fov %s", seat, s.x, s.y, s.z, cx, cy, cz, tostring(fov))
end

local function nearest_enemy(up)
  local best, best_d
  local armies = _G.mtb_crew_enemy:armies()
  for i = 1, armies:count() do
    local us = armies:item(i):units()
    for j = 1, us:count() do
      local e = us:item(j)
      if e:number_of_men_alive() > 0 then
        local ep = e:position()
        local dx, dz = ep:get_x() - up:get_x(), ep:get_z() - up:get_z()
        local d = math.sqrt(dx * dx + dz * dz)
        if not best_d or d < best_d then best, best_d = e, d end
      end
    end
  end
  return best, best_d
end

-- Side-keeping (tools/tests/crew_hire_session.py rail probe, _G.mtb_order_side = {side = 'right' | 'left', dist = metres}): the barge does not
-- attack; it flies to the point dist metres from the nearest enemy on the line from itself to the enemy, turned so that the enemy is abeam on
-- that side (the unit's right is (cos b, -sin b) for its bearing b, as C.camera has it), and holds there; the order is given again when the enemy
-- moved more than 15 m from where it was ordered against. Every poll counts whether the enemy is on that side (its direction within 45 degrees of
-- the beam) and within dist + 30 m: the summary's proof that the probe's side was the one in the fight.
function C.order_side()
  local O, uc = _G.mtb_order_side, _G.mtb_crew_uc
  local u = C.lord_unit()
  local up = u:position()
  local best, best_d = nearest_enemy(up)
  O.polls = (O.polls or 0) + 1
  if not best then return "no enemy" end
  local ep = best:position()
  local dx, dz = (ep:get_x() - up:get_x()) / best_d, (ep:get_z() - up:get_z()) / best_d
  local sign = O.side == "left" and -1 or 1
  local b = u:bearing() * math.pi / 180
  local rx, rz = math.cos(b) * sign, -math.sin(b) * sign       -- the wanted side's beam of the barge as it is turned now
  local abeam = dx * rx + dz * rz
  if abeam > 0.7071 and best_d <= O.dist + 30 then O.good = (O.good or 0) + 1 end
  O.last = string.format("enemy %.0f m, %s beam cos %.2f", best_d, O.side, abeam)
  local moved = O.ex and math.sqrt((ep:get_x() - O.ex) ^ 2 + (ep:get_z() - O.ez) ^ 2) or 1e9
  -- arrived (within 12 m of the goal) with the enemy on the OTHER beam: the order's angle is not the bearing's convention; turn it round once
  local at_goal = O.gx and math.sqrt((up:get_x() - O.gx) ^ 2 + (up:get_z() - O.gz) ^ 2) < 12
  if at_goal and abeam < -0.5 and not O.flipped then
    O.flip, O.flipped, moved = not O.flip, true, 1e9
  end
  if moved > 15 then
    -- the bearing whose side beam points at the enemy: (cos b, -sin b) * sign = (dx, dz)
    local want = math.atan2(-dz * sign, dx * sign) * 180 / math.pi + (O.flip and 180 or 0)
    local gx, gz = ep:get_x() - dx * O.dist, ep:get_z() - dz * O.dist
    uc:goto_location_angle_width(battle_vector:new(gx, ep:get_y(), gz), want, 20, true)
    O.ex, O.ez, O.gx, O.gz, O.orders = ep:get_x(), ep:get_z(), gx, gz, (O.orders or 0) + 1
  end
  return "side " .. O.last
end

-- The nearest living enemy unit. A far target ignores attack_unit (the stock AI does not answer either), so: move there, then attack.
function C.order()
  local uc = _G.mtb_crew_uc
  if not uc then return "no controller" end
  if _G.mtb_order_side then return C.order_side() end
  local u = C.lord_unit()
  local up = u:position()
  local best, best_d = nearest_enemy(up)
  if not best then return "no enemy" end
  if best_d > 120 then
    uc:goto_location(best:position(), true)
    return "moving " .. math.floor(best_d)
  end
  uc:attack_unit(best, true, true)
  return "attacking " .. math.floor(best_d)
end

-- Ammo, kills, health of the lord's unit, from the script API and the unit panel's context.
function C.stats()
  local u = C.lord_unit()
  local function cco(k)
    local ok, v = pcall(function() return common.get_context_value("CcoBattleUnit", tostring(u:unique_ui_id()), k) end)
    return ok and tostring(v) or "err"
  end
  local near
  local alliances = bm:alliances()
  local ours
  for a = 1, alliances:count() do
    local armies = alliances:item(a):armies()
    for i = 1, armies:count() do
      local us = armies:item(i):units()
      for j = 1, us:count() do
        if us:item(j):type() == LAND_UNIT then ours = a end
      end
    end
  end
  local armies = alliances:item(3 - ours):armies()
  local up = u:position()
  for i = 1, armies:count() do
    local us = armies:item(i):units()
    for j = 1, us:count() do
      local ep = us:item(j):position()
      local dx, dz = ep:get_x() - up:get_x(), ep:get_z() - up:get_z()
      local d = math.sqrt(dx * dx + dz * dz)
      if not near or d < near then near = d end
    end
  end
  return "near=" .. tostring(near and math.floor(near)) .. " men=" .. u:number_of_men_alive() .. " pct=" .. cco("PrimaryAmmoPercent") .. " kills=" .. cco("NumKills") .. " hp=" .. cco("HealthValue") .. "/" .. cco("HealthMax") .. " ents=" .. cco("NumEntities")
end
_G.mtb_crew = C
