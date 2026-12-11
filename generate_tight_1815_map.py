import math
import numpy as np

print("Generating clean grid map for 1815...")

min_x, max_x = -160.0, 110.0
min_y, max_y = -105.0, 105.0
step = 0.9

nx = int(round((max_x - min_x) / step)) + 1
ny = int(round((max_y - min_y) / step)) + 1

# From previous sculpt logic:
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
            
    # Zeeland estuaries rough approximation
    if -30 < x < 10 and 66 < y < 75:
        if math.hypot(x - (-10), y - 71) < 14:
            is_sea = True
            min_d = 0.0
            
    return -min_d if is_sea else min_d

sambre = [(-15.0, -50.0), (-5.0, -45.0), (3.0, -40.0), (11.5, -35.0), (22.0, -32.0), (35.0, -30.0)]
meuse = [(30.0, -75.0), (31.0, -58.0), (33.0, -48.0), (35.0, -30.0), (45.0, -22.0), (52.0, -16.0), (58.0, -10.0), (60.0, 5.0), (58.0, 20.0), (55.0, 35.0), (53.0, 75.0)]
scheldt = [(-50.0, -75.0), (-42.0, -50.0), (-35.0, -48.0), (-32.0, -35.0), (-30.0, -10.0), (-30.0, 15.0), (-25.0, 45.0), (-8.0, 46.0), (10.0, 52.0), (12.0, 65.0), (15.0, 75.0)]
rhine = [(65.0, -75.0), (62.0, -45.0), (62.0, -28.0), (70.0, -10.0), (78.0, 5.0), (85.0, 20.0), (92.0, 40.0)]
moselle = [(35.0, -75.0), (45.0, -60.0), (62.0, -28.0)] # Joins Rhine roughly at Koblenz
rivers = [sambre, meuse, scheldt, rhine, moselle]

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

vertices = []
for iy in range(ny):
    for ix in range(nx):
        x = min_x + ix * step
        y = min_y + iy * step
        
        c_dist = dist_to_coastline(x, y)
        if c_dist < -1.0:
            z = 0.0
        else:
            # Base land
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
        
        # Determine terrain
        if c_dist < -0.8:
            t = 0 # Water
            z = 0.0
        else:
            r_dist = dist_to_rivers(x, y)
            if r_dist < 1.2:
                t = 8 # River
                z = 0.0
            else:
                in_ardennes = (y < -28.0 and x > 5.0) or (y < -15.0 and x > 40.0)
                if z > 9.5:
                    t = 1 # Mountain
                elif in_ardennes:
                    t = 11 if (z > 5.0) else 3 # Forest
                else:
                    t = 3 # Plain
                    
        # Add random forest patches
        if t == 3 and np.random.rand() < 0.05:
            t = 11
                    
        vertices.append((x, y, z, t))

faces = []
# Grid topology
for iy in range(ny - 1):
    for ix in range(nx - 1):
        v1 = iy * nx + ix
        v2 = iy * nx + ix + 1
        v3 = (iy + 1) * nx + ix
        v4 = (iy + 1) * nx + ix + 1
        
        # M&B CCW normal is (v2-v1)x(v3-v1) = +Z
        # So v1, v2, v3 is CCW
        # Triangle 1: v1, v2, v3
        t1 = vertices[v1][3] if vertices[v1][3] != 3 else vertices[v2][3]
        faces.append((t1, 0, 3, v1, v2, v3))
        
        # Triangle 2: v3, v2, v4 
        # (v2-v3)x(v4-v3) = (1, -1) x (1, 0) -> (0,0,1). 
        t2 = vertices[v4][3] if vertices[v4][3] != 3 else vertices[v2][3]
        faces.append((t2, 0, 3, v3, v2, v4))

# Write to map.txt
out_path = '/home/wxm/GOG Games/Mount Blade Warband/game/Modules/1815/map.txt'
with open(out_path, 'w') as f:
    f.write(f"{len(vertices)}\n")
    for v in vertices:
        f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    f.write(f"{len(faces)}\n")
    for face in faces:
        f.write(f"{face[0]} {face[1]} {face[2]} {face[3]} {face[4]} {face[5]}\n")

print(f"Map generated successfully with {len(vertices)} vertices and {len(faces)} faces.")
print(f"Suggested bounds for module.ini: map_min_x={min_x}, map_max_x={max_x}, map_min_y={min_y}, map_max_y={max_y}")
