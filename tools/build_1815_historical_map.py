#!/usr/bin/env python3
"""
Build a historically grounded 1815 Waterloo-Flanders-Belgium-Rhineland map
on the existing map.txt mesh topology + update Module_system/module_parties.py
and module.ini camera bounds.

Projection (1:1 true aspect ratio at 50.65N):
  x = (lon - 4.80) * 38.0
  y = (lat - 50.65) * 59.5
"""
import math
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "Module_system"))
import module_parties as mp  # noqa: E402

LON0, LAT0 = 4.80, 50.65
SX, SY = 38.0, 59.5


def proj(lon, lat):
    return (round((lon - LON0) * SX, 2), round((lat - LAT0) * SY, 2))


# ----------------------------------------------------------------------------
# 1. Historical Lat/Lon for all 22 Towns & 48 Castles (1815 Theater)
#    Format: pid: (lon, lat, optional_new_name)
# ----------------------------------------------------------------------------
HISTORICAL_CENTERS = {
    # --- 22 TOWNS ---
    "town_1":  (3.06, 50.63, None),          # Lille (France)
    "town_2":  (4.35, 50.85, None),          # Brussel (Britain/Allied HQ)
    "town_3":  (2.49, 50.80, None),          # Cassel
    "town_4":  (2.83, 50.65, None),          # Fleurbaix
    "town_5":  (2.67, 50.82, None),          # Abele
    "town_6":  (2.85, 50.90, None),          # Boezing (Boezinge)
    "town_7":  (2.96, 50.87, None),          # Sint jan (Sint-Jan near Ypres)
    "town_8":  (2.55, 50.90, None),          # Killem
    "town_9":  (2.49, 50.97, None),          # Warhem
    "town_10": (2.77, 50.94, None),          # Pezelhoek
    "town_11": (4.86, 50.82, None),          # Kouten (Tienen/Leuven-East, Prussia)
    "town_12": (4.65, 51.38, None),          # Lovie -> placed in Dutch North Brabant border (fac_kingdom_4)
    "town_13": (5.18, 50.68, None),          # Galge bossen (Prussia, east of Leuven)
    "town_14": (2.72, 51.02, None),          # Cont -> West Flanders (fac_kingdom_3)
    "town_15": (2.60, 50.76, None),          # Kast (Caestre, Flanders)
    "town_16": (2.63, 50.63, None),          # Couthof -> French Flanders (fac_kingdom_1)
    "town_17": (2.71, 50.88, None),          # Dozingem -> West Flanders near Poperinge (fac_kingdom_3)
    "town_18": (2.89, 50.84, "Ypres"),       # was duplicate Pezelhoek -> Ypres (Ieper)
    "town_19": (6.13, 49.61, None),          # Luxembourg
    "town_20": (6.64, 49.75, None),          # Trier
    "town_21": (7.60, 50.36, None),          # Koblenz
    "town_22": (8.27, 49.99, None),          # Mainz

    # --- 48 CASTLES ---
    "castle_1":  (4.40, 51.22, "Antwerp"),      # Antewerp -> Antwerp
    "castle_2":  (5.34, 50.93, None),           # Hasselt
    "castle_3":  (5.57, 50.63, "Liege"),        # Licge -> Liege
    "castle_4":  (4.87, 50.47, None),           # Namur
    "castle_5":  (4.44, 50.41, None),           # Charleroi
    "castle_6":  (3.95, 50.45, None),           # Mons
    "castle_7":  (3.22, 51.21, None),           # Brugge
    "castle_8":  (3.33, 51.00, None),           # Tielt
    "castle_9":  (3.26, 50.83, None),           # Kortrijk
    "castle_10": (2.92, 51.23, None),           # Oostende
    "castle_11": (3.20, 51.33, "Zeebrugge"),    # Zeebrogge -> Zeebrugge
    "castle_12": (3.72, 51.05, None),           # Gent
    "castle_13": (4.78, 51.59, "Breda"),        # was duplicate Antewerpen -> Breda (Netherlands)
    "castle_14": (6.08, 50.78, "Aachen"),       # was duplicate Hasselt -> Aachen (German Alliance)
    "castle_15": (2.38, 51.03, None),           # Dunkerque
    "castle_16": (2.54, 50.72, "Hazebrouck"),   # Hazebrouk -> Hazebrouck
    "castle_17": (2.88, 50.69, "Armentieres"),  # Armenticres -> Armentieres
    "castle_18": (2.99, 50.61, None),           # Haubourin (Haubourdin)
    "castle_19": (3.19, 50.66, None),           # Hem
    "castle_20": (3.17, 50.69, None),           # Roubaix
    "castle_21": (3.52, 50.36, None),           # Valenciennes
    "castle_22": (3.23, 50.18, "Cambrai"),      # Bambrai -> Cambrai
    "castle_23": (3.41, 50.12, None),           # Caudry
    "castle_24": (4.05, 50.02, None),           # Fourmies
    "castle_25": (3.40, 50.33, None),           # Denain
    "castle_26": (2.13, 50.99, None),           # Gravelines
    "castle_27": (3.97, 50.28, None),           # Maubeuge
    "castle_28": (3.29, 49.85, "Saint-Quentin"),# was duplicate Caudry -> Saint-Quentin
    "castle_29": (3.08, 50.37, None),           # Douai
    "castle_30": (4.48, 51.03, "Mechelen"),     # Mechelan -> Mechelen
    "castle_31": (4.33, 50.60, None),           # Nivelles
    "castle_32": (4.70, 50.88, None),           # Leuven
    "castle_33": (4.95, 51.32, None),           # Turnhout
    "castle_34": (3.60, 50.84, None),           # Oudenaarde
    "castle_35": (4.10, 51.03, None),           # Dendermonde
    "castle_36": (4.57, 51.13, None),           # Lier
    "castle_37": (3.43, 50.89, "Waregem"),      # Wargem -> Waregem
    "castle_38": (4.07, 50.58, None),           # Soignies
    "castle_39": (4.45, 50.57, "Quatre Bras"),  # was duplicate Nivelles -> Quatre Bras
    "castle_40": (3.78, 50.63, None),           # Ath
    "castle_41": (3.21, 50.74, None),           # Mouscron
    "castle_42": (2.96, 50.49, None),           # Carvin
    "castle_43": (2.78, 50.29, None),           # Arras
    "castle_44": (2.66, 51.07, None),           # Veurne
    "castle_45": (3.13, 51.31, None),           # Blankenberge
    "castle_46": (3.99, 51.10, None),           # Lokeren
    "castle_47": (4.21, 51.13, None),           # Temse
    "castle_48": (3.12, 50.95, "Roeselare"),    # Roselare -> Roeselare
}

# Compute projected coords and gently separate any pair closer than 3.6 units
center_coords = {pid: list(proj(lon, lat)) for pid, (lon, lat, _) in HISTORICAL_CENTERS.items()}
center_names = {pid: name for pid, (_, _, name) in HISTORICAL_CENTERS.items() if name}

# Iterative repulsion for very close neighbors (e.g. Hem/Roubaix/Lille, Blankenberge/Zeebrugge)
MIN_CENTER_DIST = 4.2
pids_sorted = sorted(center_coords.keys())
for _ in range(40):
    moved = False
    for i in range(len(pids_sorted)):
        for j in range(i + 1, len(pids_sorted)):
            p1, p2 = pids_sorted[i], pids_sorted[j]
            dx = center_coords[p2][0] - center_coords[p1][0]
            dy = center_coords[p2][1] - center_coords[p1][1]
            d = math.hypot(dx, dy)
            if d < MIN_CENTER_DIST:
                if d < 1e-4:
                    dx, dy, d = 1.0, 0.0, 1.0
                push = (MIN_CENTER_DIST - d) * 0.52
                nx, ny = dx / d, dy / d
                center_coords[p1][0] -= nx * push
                center_coords[p1][1] -= ny * push
                center_coords[p2][0] += nx * push
                center_coords[p2][1] += ny * push
                moved = True
    if not moved:
        break

# ----------------------------------------------------------------------------
# 2. Define Real 1815 European Coastline, Rivers, Fords, Forests & Highlands
# ----------------------------------------------------------------------------
# North Sea coastline (lon, lat) running SW -> NE; anything NW (above/left) of this polyline is Ocean (terrain=0)
COAST_LONLAT = [
    (0.00, 50.45),   # English Channel far west
    (1.60, 50.85),   # Boulogne / Cap Gris-Nez
    (1.85, 50.98),   # Calais
    (2.10, 51.02),   # Gravelines coast
    (2.38, 51.08),   # Dunkerque coast
    (2.65, 51.15),   # De Panne / Veurne coast
    (2.91, 51.27),   # Oostende coast
    (3.13, 51.36),   # Blankenberge coast
    (3.25, 51.39),   # Zeebrugge / Knokke coast
    (3.55, 51.48),   # Walcheren / Vlissingen
    (3.95, 51.85),   # Zeeland / Hook of Holland
    (4.30, 52.15),   # The Hague
    (4.75, 52.65),   # North Holland
    (5.50, 53.30),   # Frisian coast
    (8.50, 54.00),   # North Sea east
]

def catmull_rom_chain(pts, subdiv=6):
    """Smooth Catmull-Rom spline interpolation through control points."""
    if len(pts) < 3:
        return pts
    ext = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(subdiv):
            t = s / float(subdiv)
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(pts[-1])
    return out

COAST_XY = catmull_rom_chain([proj(lon, lat) for lon, lat in COAST_LONLAT], subdiv=8)


def is_north_sea(x, y):
    """Returns True if (x, y) is northwest (seaward) of the North Sea coastline."""
    # Find segment in COAST_XY containing x
    if x <= COAST_XY[0][0]:
        return y > COAST_XY[0][1]
    if x >= COAST_XY[-1][0]:
        return y > COAST_XY[-1][1]
    for i in range(len(COAST_XY) - 1):
        x0, y0 = COAST_XY[i]
        x1, y1 = COAST_XY[i + 1]
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0) if abs(x1 - x0) > 1e-6 else 0.0
            coast_y = y0 + t * (y1 - y0)
            return y > coast_y
    return False


# Major 1815 Rivers as (lon, lat) polylines + half-width in map units
RIVERS_LONLAT = [
    # Rhine (South of Mainz -> Mainz -> Koblenz -> Bonn -> Cologne -> Dusseldorf -> Arnhem -> Rotterdam)
    (2.2, [(8.35, 49.00), (8.32, 49.55), (8.27, 49.99), (7.88, 50.00), (7.60, 50.36),
           (7.10, 50.73), (6.96, 50.94), (6.77, 51.23), (6.30, 51.65), (5.90, 51.95),
           (5.10, 51.92), (4.10, 51.95)]),
    # Moselle (South of Trier -> Trier -> Koblenz)
    (1.7, [(6.15, 49.10), (6.35, 49.45), (6.64, 49.75), (7.05, 50.00), (7.35, 50.18), (7.60, 50.36)]),
    # Meuse / Maas (South -> Dinant -> Namur -> Liege -> Maastricht -> Roermond -> Venlo -> Rhine delta)
    (1.8, [(4.75, 49.60), (4.90, 50.10), (4.87, 50.47), (5.25, 50.52), (5.57, 50.63),
           (5.69, 50.85), (5.85, 51.15), (6.16, 51.37), (5.75, 51.78), (5.10, 51.92)]),
    # Sambre (Maubeuge -> Charleroi -> Namur)
    (1.5, [(3.75, 50.10), (3.97, 50.28), (4.44, 50.41), (4.87, 50.47)]),
    # Scheldt / Escaut (Cambrai -> Valenciennes -> Tournai -> Oudenaarde -> Gent -> Antwerp -> North Sea)
    (1.6, [(3.23, 50.18), (3.52, 50.36), (3.39, 50.61), (3.60, 50.84), (3.72, 51.05),
           (4.10, 51.03), (4.40, 51.22), (4.15, 51.38), (3.65, 51.45)]),
]
RIVERS_XY = [(w, catmull_rom_chain([proj(lon, lat) for lon, lat in pts], subdiv=6)) for w, pts in RIVERS_LONLAT]

# 14 Historic River Crossings (Fords + Bridge_1..14)
CROSSINGS_LONLAT = [
    (8.27, 49.99),  # Bridge_1: Mainz (Rhine)
    (7.60, 50.36),  # Bridge_2: Koblenz (Rhine/Moselle)
    (7.10, 50.73),  # Bridge_3: Bonn (Rhine)
    (6.77, 51.23),  # Bridge_4: Dusseldorf (Rhine)
    (6.64, 49.75),  # Bridge_5: Trier (Moselle)
    (7.12, 50.05),  # Bridge_6: Bernkastel/Cochem (Moselle)
    (4.87, 50.47),  # Bridge_7: Namur (Meuse/Sambre)
    (5.57, 50.63),  # Bridge_8: Liege (Meuse)
    (5.69, 50.85),  # Bridge_9: Maastricht (Meuse)
    (4.44, 50.41),  # Bridge_10: Charleroi (Sambre)
    (3.97, 50.28),  # Bridge_11: Maubeuge (Sambre)
    (3.52, 50.36),  # Bridge_12: Valenciennes (Scheldt)
    (3.72, 51.05),  # Bridge_13: Gent (Scheldt)
    (4.40, 51.22),  # Bridge_14: Antwerp (Scheldt)
]
CROSSINGS_XY = [proj(lon, lat) for lon, lat in CROSSINGS_LONLAT]


def dist_point_to_segment(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    c1 = vx * wx + vy * wy
    if c1 <= 0:
        return math.hypot(px - ax, py - ay)
    c2 = vx * vx + vy * vy
    if c2 <= c1:
        return math.hypot(px - bx, py - by)
    t = c1 / c2
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def dist_to_rivers(x, y):
    """Returns (min_dist_ratio, raw_dist) where ratio = dist / half_width (< 1.0 means inside river)."""
    best_ratio = 999.0
    best_d = 999.0
    for w, pts in RIVERS_XY:
        for i in range(len(pts) - 1):
            d = dist_point_to_segment(x, y, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
            if d < best_d:
                best_d = d
            r = d / w
            if r < best_ratio:
                best_ratio = r
    return best_ratio, best_d


def near_crossing(x, y, radius=5.2):
    for cx, cy in CROSSINGS_XY:
        if math.hypot(x - cx, y - cy) <= radius:
            return True
    return False


# Ensure no center sits in North Sea or inside a river channel (unless on a ford, even better keep centers on land!)
def is_walkable_land_for_settlement(x, y, margin=2.8):
    if is_north_sea(x, y) or is_north_sea(x - margin, y + margin):
        return False
    ratio, raw_d = dist_to_rivers(x, y)
    if ratio < 1.35 and not near_crossing(x, y, radius=3.5):
        return False
    return True


for pid in pids_sorted:
    x, y = center_coords[pid]
    if not is_walkable_land_for_settlement(x, y, margin=2.2):
        # Spiral search for closest dry land spot (preferring south/east away from coast/river)
        found = False
        for r in [1.5, 3.0, 4.5, 6.0, 8.0]:
            for ang_deg in range(0, 360, 15):
                rad = math.radians(ang_deg)
                nx, ny = x + r * math.cos(rad), y + r * math.sin(rad)
                if is_walkable_land_for_settlement(nx, ny, margin=2.5):
                    # Also check not overlapping another center
                    if all(math.hypot(nx - center_coords[o][0], ny - center_coords[o][1]) >= 3.5 for o in pids_sorted if o != pid):
                        center_coords[pid] = [round(nx, 2), round(ny, 2)]
                        found = True
                        break
            if found:
                break

# ----------------------------------------------------------------------------
# 3. Assign & Place all 110 Villages around their original nearest parent center
# ----------------------------------------------------------------------------
old_centers = {}
for p in mp.parties:
    if p[0].startswith(("town_", "castle_")):
        old_centers[p[0]] = p[9]

# Bind each village to its nearest old center (excluding the 4 old OOB towns at 175,175)
valid_old_centers = {k: v for k, v in old_centers.items() if abs(v[0]) < 150 and abs(v[1]) < 140}
village_parent = {}
parent_villages = {k: [] for k in center_coords}
for p in mp.parties:
    if p[0].startswith("village_"):
        vx, vy = p[9]
        best_c = min(valid_old_centers.keys(), key=lambda c: math.hypot(vx - valid_old_centers[c][0], vy - valid_old_centers[c][1]))
        village_parent[p[0]] = best_c
        parent_villages[best_c].append(p[0])

village_coords = {}
occupied = [(x, y) for x, y in center_coords.values()]

for parent_pid, vlist in parent_villages.items():
    px, py = center_coords[parent_pid]
    for idx, vpid in enumerate(vlist):
        base_ang = (idx * 137.5) % 360.0
        placed = False
        for r in [4.5, 6.5, 8.5, 11.0, 14.0, 18.0, 22.0, 27.0, 33.0]:
            for step in range(24):
                ang = math.radians(base_ang + step * 15.0)
                nx, ny = px + r * math.cos(ang), py + r * math.sin(ang)
                if not (-125 <= nx <= 145 and -82 <= ny <= 75):
                    continue
                if not is_walkable_land_for_settlement(nx, ny, margin=2.2):
                    continue
                if all(math.hypot(nx - ox, ny - oy) >= 3.2 for ox, oy in occupied):
                    village_coords[vpid] = [round(nx, 2), round(ny, 2)]
                    occupied.append((nx, ny))
                    placed = True
                    break
            if placed:
                break
        if not placed:
            raise RuntimeError(f"Could not place {vpid} near {parent_pid} ({px}, {py})")

# ----------------------------------------------------------------------------
# 4. Place Special Parties (main_party, Bridges, Training Grounds, Spawn Points)
# ----------------------------------------------------------------------------
SPECIAL_COORDS = {
    "main_party": proj(4.35, 50.79),                # Just south of Brussels (Waterloo road!)
    "training_ground": proj(4.15, 50.72),           # Near Halle/Brussel
    "training_ground_1": proj(4.65, 51.25),         # Near Antwerp/Turnhout
    "training_ground_2": proj(3.55, 50.95),         # Near Gent/Oudenaarde
    "training_ground_3": proj(6.30, 50.55),         # Near Aachen/Eifel
    "training_ground_4": proj(4.55, 50.15),         # Southern Belgium
    "training_ground_5": proj(2.70, 50.52),         # Artois/French Flanders
    "looter_spawn_point": proj(3.85, 50.75),        # Central Hainaut
    "steppe_bandit_spawn_point": proj(7.20, 50.55), # Rhineland hills
    "taiga_bandit_spawn_point": proj(5.45, 51.15),  # Kempen / Limburg
    "forest_bandit_spawn_point": proj(5.40, 50.10), # Ardennes forest
    "mountain_bandit_spawn_point": proj(6.85, 50.10), # Eifel highlands
    "sea_raider_spawn_point_1": proj(2.55, 51.05),  # Flanders coast
    "sea_raider_spawn_point_2": proj(3.30, 51.28),  # Zeebrugge/Brugge coast
    "desert_bandit_spawn_point": proj(7.70, 49.85), # Hunsruck / Palatinate
    "zendar": proj(4.40, 51.15),
    "salt_mine": proj(4.95, 50.35),
    "four_ways_inn": proj(4.45, 50.50),
    "test_scene": proj(4.35, 50.70),
    "battlefields": proj(4.40, 50.68),
    "dhorak_keep": proj(3.25, 50.25),
}
for i, (cx, cy) in enumerate(CROSSINGS_XY, 1):
    SPECIAL_COORDS[f"Bridge_{i}"] = (round(cx, 2), round(cy, 2))

# Make sure spawn points & training grounds are on dry land
for spid in list(SPECIAL_COORDS.keys()):
    if spid.startswith("Bridge_"):
        continue
    sx, sy = SPECIAL_COORDS[spid]
    if not is_walkable_land_for_settlement(sx, sy, margin=2.2):
        for r in [2.0, 4.0, 6.0, 9.0]:
            ok = False
            for ang_deg in range(0, 360, 20):
                nx, ny = sx + r * math.cos(math.radians(ang_deg)), sy + r * math.sin(math.radians(ang_deg))
                if is_walkable_land_for_settlement(nx, ny, margin=2.5):
                    SPECIAL_COORDS[spid] = (round(nx, 2), round(ny, 2))
                    ok = True
                    break
            if ok:
                break

# ----------------------------------------------------------------------------
# 5. Rebuild map.txt terrain, smooth coastline/river boundary vertices & elevation
# ----------------------------------------------------------------------------
def compute_elevation(x, y):
    if is_north_sea(x, y):
        return 0.0
    ratio, raw_d = dist_to_rivers(x, y)
    if ratio < 1.1:
        return 0.0
    z = 0.45
    d_ard = math.hypot((x - 28.0) / 42.0, (y + 38.0) / 26.0)
    if d_ard < 1.2:
        z += 3.8 * (0.5 * (1.0 + math.cos(math.pi * min(1.0, d_ard / 1.2))))
    d_eif = math.hypot((x - 95.0) / 48.0, (y + 32.0) / 34.0)
    if d_eif < 1.2:
        z += 4.6 * (0.5 * (1.0 + math.cos(math.pi * min(1.0, d_eif / 1.2))))
    z += 0.25 * math.sin(x * 0.07) * math.cos(y * 0.07)
    if raw_d < 5.0:
        z *= max(0.15, (raw_d - 1.5) / 3.5)
    return max(0.2, round(z, 6))


def is_forest(x, y):
    if math.hypot((x - 28.0) / 36.0, (y + 38.0) / 22.0) < 0.95:
        return True
    if math.hypot((x - 92.0) / 40.0, (y + 32.0) / 28.0) < 0.90:
        return True
    if math.hypot((x + 15.0) / 7.5, (y - 5.5) / 5.5) < 1.0:
        return True
    if math.hypot((x - 10.0) / 18.0, (y - 36.0) / 10.0) < 0.85:
        return True
    if (math.sin(x * 0.08 + y * 0.05) + 0.6 * math.cos(x * 0.15 - y * 0.11 + 1.2) + 0.4 * math.sin(x * 0.27 + y * 0.21)) > 1.25 and y < 40:
        return True
    return False


PROTECTED_PTS = list(center_coords.values()) + list(village_coords.values()) + [
    v for k, v in SPECIAL_COORDS.items() if not k.startswith("Bridge_")
]


def near_protected(x, y, r=2.6):
    for px, py in PROTECTED_PTS:
        if abs(x - px) < r and abs(y - py) < r and math.hypot(x - px, y - py) < r:
            return True
    return False


def closest_point_on_polyline(px, py, pts):
    best_d = 1e9
    best_pt = (px, py)
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        vx_, vy_ = bx - ax, by - ay
        l2 = vx_ * vx_ + vy_ * vy_
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * vx_ + (py - ay) * vy_) / l2))
        qx, qy = ax + t * vx_, ay + t * vy_
        d = math.hypot(px - qx, py - qy)
        if d < best_d:
            best_d = d
            best_pt = (qx, qy)
    return best_d, best_pt


import subprocess
orig_map_txt = subprocess.check_output(["git", "show", "616162d:map.txt"], cwd=REPO_ROOT).decode("utf-8")
mlines = orig_map_txt.splitlines()

n_verts = int(mlines[0].strip())
vx = [0.0] * n_verts
vy = [0.0] * n_verts
for i in range(n_verts):
    parts = mlines[i + 1].split()
    vx[i] = float(parts[0])
    vy[i] = float(parts[1])

n_faces = int(mlines[n_verts + 1].strip())
face_verts = []
vert_faces = [[] for _ in range(n_verts)]
for fi in range(n_faces):
    parts = mlines[n_verts + 2 + fi].split()
    v0, v1, v2 = int(parts[3]), int(parts[4]), int(parts[5])
    face_verts.append((v0, v1, v2))
    vert_faces[v0].append(fi)
    vert_faces[v1].append(fi)
    vert_faces[v2].append(fi)

def tri_area2(a, b, c):
    return (vx[b] - vx[a]) * (vy[c] - vy[a]) - (vy[b] - vy[a]) * (vx[c] - vx[a])

orig_sign = [1 if tri_area2(a, b, c) >= 0 else -1 for (a, b, c) in face_verts]

def classify_face(v0, v1, v2):
    cx = (vx[v0] + vx[v1] + vx[v2]) / 3.0
    cy = (vy[v0] + vy[v1] + vy[v2]) / 3.0
    if near_protected(cx, cy, r=2.6):
        return 11 if is_forest(cx, cy) else 3
    if is_north_sea(cx, cy):
        return 0
    ratio, _ = dist_to_rivers(cx, cy)
    if ratio < 1.0:
        return 7 if near_crossing(cx, cy, radius=5.2) else 8
    return 11 if is_forest(cx, cy) else 3

face_t = [classify_face(a, b, c) for (a, b, c) in face_verts]

def try_move_vert(vi, nx, ny, min_area=0.30):
    ox, oy = vx[vi], vy[vi]
    vx[vi], vy[vi] = nx, ny
    for fi in vert_faces[vi]:
        a, b, c = face_verts[fi]
        if tri_area2(a, b, c) * orig_sign[fi] < min_area:
            vx[vi], vy[vi] = ox, oy
            return False
    return True

# Build boundary vertex sets & boundary edge adjacency
coast_verts = set()
river_bank_verts = set()
coast_adj = {}
river_adj = {}
edge_faces = {}
for fi, (a, b, c) in enumerate(face_verts):
    for u, w in ((a, b), (b, c), (c, a)):
        key = (u, w) if u < w else (w, u)
        edge_faces.setdefault(key, []).append(fi)

for (u, w), flist in edge_faces.items():
    if len(flist) != 2:
        continue
    t1, t2 = face_t[flist[0]], face_t[flist[1]]
    if (t1 == 0) != (t2 == 0):
        coast_verts.add(u); coast_verts.add(w)
        coast_adj.setdefault(u, set()).add(w)
        coast_adj.setdefault(w, set()).add(u)
    elif (t1 in (7, 8)) != (t2 in (7, 8)) and t1 != 0 and t2 != 0:
        river_bank_verts.add(u); river_bank_verts.add(w)
        river_adj.setdefault(u, set()).add(w)
        river_adj.setdefault(w, set()).add(u)

# Snap coastline vertices directly onto smooth COAST_XY spline
for vi in coast_verts:
    d, (qx, qy) = closest_point_on_polyline(vx[vi], vy[vi], COAST_XY)
    if d < 2.6:
        try_move_vert(vi, qx, qy, min_area=0.25)

# 8 passes of Laplacian smoothing along coastline & river bank chains (removes all sharp sawtooth teeth!)
for _ in range(8):
    moves = {}
    for vi in coast_verts:
        nbrs = coast_adj.get(vi, ())
        if len(nbrs) == 2:
            n1, n2 = tuple(nbrs)
            moves[vi] = (0.45 * vx[vi] + 0.275 * (vx[n1] + vx[n2]),
                         0.45 * vy[vi] + 0.275 * (vy[n1] + vy[n2]))
    for vi, (tx, ty) in moves.items():
        try_move_vert(vi, tx, ty, min_area=0.20)

    rmoves = {}
    for vi in river_bank_verts:
        if vi in coast_verts:
            continue
        nbrs = river_adj.get(vi, ())
        if len(nbrs) == 2:
            n1, n2 = tuple(nbrs)
            rmoves[vi] = (0.40 * vx[vi] + 0.30 * (vx[n1] + vx[n2]),
                          0.40 * vy[vi] + 0.30 * (vy[n1] + vy[n2]))
    for vi, (tx, ty) in rmoves.items():
        try_move_vert(vi, tx, ty, min_area=0.20)

# Gently relax 1-ring interior neighbors so adjacent triangles stay well-proportioned
all_bnd = coast_verts | river_bank_verts
ring1 = set()
vert_nbrs = {}
for (u, w) in edge_faces.keys():
    vert_nbrs.setdefault(u, set()).add(w)
    vert_nbrs.setdefault(w, set()).add(u)
for vi in all_bnd:
    for nb in vert_nbrs.get(vi, ()):
        if nb not in all_bnd:
            ring1.add(nb)

for _ in range(3):
    moves = {}
    for vi in ring1:
        nbrs = vert_nbrs.get(vi, ())
        if len(nbrs) >= 3:
            ax = sum(vx[n] for n in nbrs) / len(nbrs)
            ay = sum(vy[n] for n in nbrs) / len(nbrs)
            moves[vi] = (0.55 * vx[vi] + 0.45 * ax, 0.55 * vy[vi] + 0.45 * ay)
    for vi, (tx, ty) in moves.items():
        try_move_vert(vi, tx, ty, min_area=0.20)

inverted = sum(1 for fi, (a, b, c) in enumerate(face_verts) if tri_area2(a, b, c) * orig_sign[fi] <= 0)
assert inverted == 0, f"Found {inverted} inverted triangles!"

map_path = os.path.join(REPO_ROOT, "map.txt")
new_vert_lines = [str(n_verts)]
for i in range(n_verts):
    z = 0.0 if (i in coast_verts or i in river_bank_verts) else compute_elevation(vx[i], vy[i])
    new_vert_lines.append(f"{vx[i]:.6f} {vy[i]:.6f} {z:.6f}")

terrain_stats = {}
new_face_lines = [str(n_faces)]
for fi, (v0, v1, v2) in enumerate(face_verts):
    t = face_t[fi]
    terrain_stats[t] = terrain_stats.get(t, 0) + 1
    new_face_lines.append(f"{t} 0 3 {v0} {v1} {v2}")

with open(map_path, "w", encoding="utf-8") as f:
    f.write("\n".join(new_vert_lines + new_face_lines) + "\n")
print("Rebuilt SMOOTH map.txt terrain stats:", sorted(terrain_stats.items()), f"(coast_verts={len(coast_verts)}, river_bank_verts={len(river_bank_verts)}, inverted=0)")

# ----------------------------------------------------------------------------
# 6. Update Module_system/module_parties.py with new coordinates & clean names
# ----------------------------------------------------------------------------
all_new_coords = {}
all_new_coords.update({k: tuple(v) for k, v in center_coords.items()})
all_new_coords.update({k: tuple(v) for k, v in village_coords.items()})
all_new_coords.update(SPECIAL_COORDS)

mp_path = os.path.join(REPO_ROOT, "Module_system", "module_parties.py")
with open(mp_path, "r", encoding="utf-8") as f:
    mp_lines = f.readlines()

updated_parties = 0
renamed_parties = 0
# Match party lines: ("pid","Name", ..., (x, y), ...
party_id_pat = re.compile(r'^(\s*\(\s*)"([A-Za-z0-9_]+)"(\s*,\s*)"([^"]*)"(.*)$')
coord_pat = re.compile(r'\(\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*\)')

for i, line in enumerate(mp_lines):
    m = party_id_pat.match(line)
    if not m:
        continue
    prefix, pid, sep, old_name, rest = m.groups()
    if pid in all_new_coords:
        nx, ny = all_new_coords[pid]
        new_name = center_names.get(pid, old_name)
        if new_name != old_name:
            renamed_parties += 1
        # Replace the FIRST (x, y) tuple in `rest` (which is the party's coordinate tuple)
        new_rest, cnt = coord_pat.subn(f"({nx:.2f}, {ny:.2f})", rest, count=1)
        if cnt == 1:
            mp_lines[i] = f'{prefix}"{pid}"{sep}"{new_name}"{new_rest}\n'
            updated_parties += 1

with open(mp_path, "w", encoding="utf-8") as f:
    f.writelines(mp_lines)
print(f"Updated {updated_parties} party coordinates and {renamed_parties} party names in module_parties.py")

# ----------------------------------------------------------------------------
# 7. Update module.ini camera bounds to frame the 1815 Theater cleanly
# ----------------------------------------------------------------------------
ini_path = os.path.join(REPO_ROOT, "module.ini")
with open(ini_path, "r", encoding="utf-8") as f:
    ini = f.read()

ini = re.sub(r"map_min_x\s*=\s*-?\d+(?:\.\d+)?", "map_min_x   = -135", ini)
ini = re.sub(r"map_max_x\s*=\s*-?\d+(?:\.\d+)?", "map_max_x   =  155", ini)
ini = re.sub(r"map_min_y\s*=\s*-?\d+(?:\.\d+)?", "map_min_y   = -90", ini)
ini = re.sub(r"map_max_y\s*=\s*-?\d+(?:\.\d+)?", "map_max_y   =  85", ini)
with open(ini_path, "w", encoding="utf-8") as f:
    f.write(ini)
print("Updated module.ini camera bounds: X=[-135, 155], Y=[-90, 85]")
