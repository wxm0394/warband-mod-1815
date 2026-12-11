import math
import numpy as np
from PIL import Image

print("--- 基于战团原生网格拓扑雕刻 1815 比利时与法国大地图 ---")

with open('/home/wxm/GOG Games/Mount Blade Warband/game/Modules/1815/map_backup_old_calradia.txt', 'r') as in_f:
    nv = int(in_f.readline().strip())
    raw_verts = [list(map(float, in_f.readline().strip().split())) for _ in range(nv)]
    nf = int(in_f.readline().strip())
    raw_faces = [list(map(int, in_f.readline().strip().split())) for _ in range(nf)]

print(f"载入原生网格模板: {nv} 顶点, {nf} 面片")

img_path = '/home/wxm/.gemini/antigravity/brain/2747103a-308d-41c6-8ed3-ffd8a922fba3/.user_uploaded/media_1789106522307.jpg'
sat_img = Image.open(img_path)
sat_arr = np.array(sat_img)
img_h, img_w, _ = sat_arr.shape

def to_pixel(gx, gy):
    px = int(round(3.984 * gx + 0.200 * gy + 533.0))
    py = int(round(0.015 * gx - 2.512 * gy + 251.0))
    px = max(0, min(img_w - 1, px))
    py = max(0, min(img_h - 1, py))
    return px, py

coast_pts = [
    (-250.0, 10.0),
    (-180.0, 20.0),
    (-145.0, 25.0),
    (-135.0, 40.0),
    (-125.0, 48.0), # 加来外海
    (-118.0, 56.0), # 敦刻尔克外海
    (-112.0, 62.0), # 格拉夫林外海
    (-102.0, 65.0), # 德潘讷/科克赛德海滨
    (-85.0, 73.0),  # 奥斯滕德海滨
    (-65.0, 76.0),  # 泽布吕赫/布鲁日出海口
    (-40.0, 78.0),  # 斯海尔德河口外侧
    (-10.0, 78.0),
    (15.0, 75.0),   # 安特卫普以北水界
    (50.0, 85.0),
    (180.0, 120.0),
    (400.0, 150.0)
]

def dist_to_coastline(x, y):
    min_d = 999.0
    is_sea = False
    for k in range(len(coast_pts) - 1):
        p1 = coast_pts[k]
        p2 = coast_pts[k+1]
        vx = p2[0] - p1[0]
        vy = p2[1] - p1[1]
        L = math.hypot(vx, vy)
        if L == 0: continue
        nx, ny = -vy / L, vx / L
        t = max(0.0, min(1.0, ((x - p1[0]) * vx + (y - p1[1]) * vy) / (L * L)))
        px = p1[0] + t * vx
        py = p1[1] + t * vy
        d = math.hypot(x - px, y - py)
        s_d = (x - px) * nx + (y - py) * ny
        if d < min_d:
            min_d = d
            is_sea = (s_d > 0)
            
    if -30 < x < 10 and 66 < y < 75:
        if math.hypot(x - (-10), y - 71) < 14:
            is_sea = True
            min_d = 0.0
            
    return -min_d if is_sea else min_d

sambre = [(-15.0, -50.0), (-5.0, -45.0), (3.0, -40.0), (11.5, -35.0), (22.0, -32.0), (35.0, -30.0)]
meuse = [(30.0, -70.0), (31.0, -58.0), (33.0, -48.0), (35.0, -30.0), (45.0, -22.0), (52.0, -16.0), (58.0, -10.0), (60.0, 5.0), (58.0, 20.0), (55.0, 35.0)]
scheldt = [(-50.0, -55.0), (-42.0, -50.0), (-35.0, -48.0), (-32.0, -35.0), (-30.0, -10.0), (-30.0, 15.0), (-25.0, 45.0), (-8.0, 46.0), (10.0, 52.0), (12.0, 65.0)]
rhine = [(65.0, -45.0), (62.0, -28.0), (70.0, -10.0), (78.0, 5.0), (85.0, 20.0), (92.0, 40.0)]
rivers = [sambre, meuse, scheldt, rhine]

def dist_to_rivers(x, y):
    min_r_dist = 999.0
    for r in rivers:
        for k in range(len(r) - 1):
            p1 = r[k]
            p2 = r[k+1]
            vx = p2[0] - p1[0]
            vy = p2[1] - p1[1]
            L2 = vx*vx + vy*vy
            if L2 == 0: continue
            t = max(0.0, min(1.0, ((x - p1[0])*vx + (y - p1[1])*vy) / L2))
            px = p1[0] + t * vx
            py = p1[1] + t * vy
            d = math.hypot(x - px, y - py)
            if d < min_r_dist: min_r_dist = d
    return min_r_dist

bridges = [
    (11.5, -35.0), (35.0, -30.0), (58.0, -10.0), (33.0, -48.0), (-35.0, -48.0), (-25.0, 45.0), (10.0, 52.0)
]

new_verts = []
for i, (x, y, _) in enumerate(raw_verts):
    if x < -185 or x > 185 or y < -150 or y > 150:
        c_dist = dist_to_coastline(x, y)
        if c_dist < 0:
            z = 0.0
        elif x > 180 or y < -145:
            z = 8.0
        else:
            z = 1.0
    else:
        c_dist = dist_to_coastline(x, y)
        if c_dist < -1.0:
            z = 0.0
        else:
            flanders_factor = max(0.0, min(1.0, (x - (-110)) / 100.0))
            se_dist = (x - (-10.0)) * 0.6 + (-25.0 - y) * 0.8
            
            if se_dist > 0:
                base_z = 2.5 + (se_dist / 80.0)**1.3 * 9.5
                if x > 40 and y < -10:
                    eifel_bump = math.exp(-((x - 60)**2 + (y - (-35))**2) / 600.0) * 3.5
                    base_z += eifel_bump
            else:
                base_z = 1.0 + flanders_factor * 1.8 + math.sin(x*0.12)*0.4 + math.cos(y*0.14)*0.4
                
            dist_waterloo = math.hypot(x - 8.0, y - (-18.0))
            if dist_waterloo < 12.0:
                ridge = math.exp(-((x - 8.0)**2 / 30.0 + (y - (-18.0))**2 / 12.0)) * 1.2
                base_z += ridge
                
            if c_dist < 4.0:
                shore_t = max(0.0, c_dist / 4.0)
                base_z = base_z * shore_t + 0.3 * (1.0 - shore_t)
                
            r_dist = dist_to_rivers(x, y)
            if r_dist < 2.5 and base_z > 1.2:
                dip = (1.0 - r_dist / 2.5) * min(2.0, base_z - 0.8)
                base_z -= dip
                
            z = max(0.2, base_z)
            
    new_verts.append((x, y, z))

print("顶点高程更新完毕。")

new_faces = []
for i, f in enumerate(raw_faces):
    t_old, flg, three, v1, v2, v3 = f
    cx = (new_verts[v1][0] + new_verts[v2][0] + new_verts[v3][0]) / 3.0
    cy = (new_verts[v1][1] + new_verts[v2][1] + new_verts[v3][1]) / 3.0
    cz = (new_verts[v1][2] + new_verts[v2][2] + new_verts[v3][2]) / 3.0
    
    c_dist = dist_to_coastline(cx, cy)
    
    if cx < -180 or cx > 180 or cy < -145 or cy > 145:
        if c_dist < 0 or cx < -140:
            t = 0
        elif cx > 150 or cy < -130:
            t = 1
        else:
            t = 3
    else:
        if c_dist < -0.8:
            t = 0
        else:
            r_dist = dist_to_rivers(cx, cy)
            is_ford = any(math.hypot(cx - bx, cy - by) < 3.0 for bx, by in bridges)
            
            if is_ford and r_dist < 2.2:
                t = 7 # 桥梁 (rt_bridge = 7)
            elif r_dist < 1.2:
                t = 8 # 河流 (rt_river = 8)
            else:
                px, py = to_pixel(cx, cy)
                pixel_rgb = sat_arr[py, px]
                r, g, b = int(pixel_rgb[0]), int(pixel_rgb[1]), int(pixel_rgb[2])
                
                is_soignes = (math.hypot(cx - 12.0, cy - (-10.0)) < 9.0)
                is_mormal = (math.hypot(cx - (-22.0), cy - (-60.0)) < 8.0)
                is_sat_forest = (g > r + 3 and g > b and r < 70 and g < 90)
                in_ardennes = (cy < -28.0 and cx > 5.0) or (cy < -15.0 and cx > 40.0)
                
                if cz > 9.5:
                    t = 1 # 山脉 (rt_mountain = 1)
                elif in_ardennes:
                    t = 11 if (is_sat_forest or cz > 5.0) else 3 # 森林 (rt_forest = 11)
                elif is_soignes or is_mormal or (is_sat_forest and cz > 2.0):
                    t = 11 # 森林 (rt_forest = 11)
                else:
                    t = 3  # 平原 (rt_plain = 3)
                    
    new_faces.append((t, flg, three, v1, v2, v3))

from collections import Counter
t_counts = Counter(f[0] for f in new_faces)
print("新生成地图材质分布统计 (全部符合 Warband 原生规范):")
print(t_counts)

out_path = '/home/wxm/GOG Games/Mount Blade Warband/game/Modules/1815/map.txt'
with open(out_path, 'w') as out_file:
    out_file.write(f"{len(new_verts)}\n")
    for v in new_verts:
        out_file.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    out_file.write(f"{len(new_faces)}\n")
    for f_item in new_faces:
        out_file.write(f"{f_item[0]} {f_item[1]} {f_item[2]} {f_item[3]} {f_item[4]} {f_item[5]}\n")

print(f"【大功告成】已成功写入原生拓扑兼容 map.txt: {out_path}")
