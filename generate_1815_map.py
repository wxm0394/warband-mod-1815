import math
import numpy as np
from PIL import Image

def generate_map():
    print("--- 正在依据历史卫星地图构建 1815 战团大地图几何网格 (map.txt) ---")
    
    # 1. 确定大地图边界与网格分辨率
    # 完美覆盖：西起加来/敦刻尔克海峡，东达莱茵河/科布伦茨，北至北海/安特卫普，南抵阿韦讷/色当
    X_MIN = -145.0
    X_MAX = 95.0
    Y_MIN = -85.0
    Y_MAX = 85.0
    
    NX = 160
    NY = 120
    
    xs = np.linspace(X_MIN, X_MAX, NX)
    ys = np.linspace(Y_MIN, Y_MAX, NY)
    
    # 载入用户提供的卫星参考图
    img_path = '/home/wxm/.gemini/antigravity/brain/2747103a-308d-41c6-8ed3-ffd8a922fba3/.user_uploaded/media_1789106522307.jpg'
    sat_img = Image.open(img_path)
    sat_arr = np.array(sat_img)
    img_h, img_w, _ = sat_arr.shape

    # 游戏坐标 (gx, gy) 映射到卫星图像素 (px, py)
    def to_pixel(gx, gy):
        px = int(round(3.984 * gx + 0.200 * gy + 533.0))
        py = int(round(0.015 * gx - 2.512 * gy + 251.0))
        px = max(0, min(img_w - 1, px))
        py = max(0, min(img_h - 1, py))
        return px, py

    # 2. 精确北海与西斯海尔德河口海岸线样条
    # 紧贴加来、敦刻尔克、奥斯滕德、泽布吕赫外侧，确保所有沿海据点安全落于陆地海滩
    coast_pts = [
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
        (15.0, 75.0),   # 安特卫普以北荷兰群岛水界
        (95.0, 85.0)
    ]
    
    def dist_to_coastline(x, y):
        min_d = 999.0
        is_sea = False
        
        for k in range(len(coast_pts) - 1):
            p1 = coast_pts[k]
            p2 = coast_pts[k+1]
            vx = p2[0] - p1[0]
            vy = p2[1] - p1[1]
            seg_len = math.hypot(vx, vy)
            if seg_len == 0: continue
            nx = -vy / seg_len
            ny = vx / seg_len
            
            t = ((x - p1[0]) * vx + (y - p1[1]) * vy) / (seg_len * seg_len)
            t = max(0.0, min(1.0, t))
            proj_x = p1[0] + t * vx
            proj_y = p1[1] + t * vy
            
            dist = math.hypot(x - proj_x, y - proj_y)
            signed_dist = (x - proj_x) * nx + (y - proj_y) * ny
            if dist < min_d:
                min_d = dist
                is_sea = (signed_dist > 0)
                
        # 斯海尔德河口海湾内切水域 (安特卫普北侧三角洲)
        if -30 < x < 10 and 66 < y < 75:
            if math.hypot(x - (-10), y - 71) < 14:
                is_sea = True
                min_d = 0.0
                
        return -min_d if is_sea else min_d

    # 3. 历史主干河流走向 (桑布尔河、马斯河、斯海尔德河、莱茵河、摩泽尔河)
    sambre = [
        (-15.0, -50.0), (-5.0, -45.0), (3.0, -40.0), (11.5, -35.0), (22.0, -32.0), (35.0, -30.0)
    ]
    meuse = [
        (30.0, -70.0), (31.0, -58.0), (33.0, -48.0), (35.0, -30.0), (45.0, -22.0), (52.0, -16.0),
        (58.0, -10.0), (60.0, 5.0), (58.0, 20.0), (55.0, 35.0)
    ]
    scheldt = [
        (-50.0, -55.0), (-42.0, -50.0), (-35.0, -48.0), (-32.0, -35.0), (-30.0, -10.0),
        (-30.0, 15.0), (-25.0, 45.0), (-8.0, 46.0), (10.0, 52.0), (12.0, 65.0)
    ]
    rhine = [
        (65.0, -45.0), (62.0, -28.0), (70.0, -10.0), (78.0, 5.0), (85.0, 20.0), (92.0, 40.0)
    ]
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
                proj_x = p1[0] + t * vx
                proj_y = p1[1] + t * vy
                d = math.hypot(x - proj_x, y - proj_y)
                if d < min_r_dist:
                    min_r_dist = d
        return min_r_dist

    # 关键渡口/桥梁 (保证玩家骑马能跨河通行)
    bridges = [
        (11.5, -35.0), # 沙勒罗瓦桑布尔河渡口
        (35.0, -30.0), # 那慕尔两河交汇桥梁
        (58.0, -10.0), # 列日马斯河要塞桥梁
        (33.0, -48.0), # 迪南马斯河石桥
        (-35.0, -48.0), # 瓦朗谢讷斯海尔德河桥
        (-25.0, 45.0), # 根特水网浅滩
        (10.0, 52.0),  # 安特卫普港口过水路
    ]

    # 4. 生成三维顶点高程 Z(x, y)
    vertices = []
    height_grid = np.zeros((NY, NX), dtype=np.float32)
    
    for j in range(NY):
        y = ys[j]
        for i in range(NX):
            x = xs[i]
            c_dist = dist_to_coastline(x, y)
            
            if c_dist < -1.0:
                # 海洋区域：水面绝对水平
                z = 0.0
            else:
                # 陆地地形起伏计算：
                # (1) 西北部 (佛兰德斯沿海低地): 极度平坦 (Z ≈ 0.8 ~ 1.8)
                # (2) 中部 (布拉班特/埃诺/滑铁卢波状高原): 缓坡起伏 (Z ≈ 2.2 ~ 4.5)
                # (3) 东南半壁 (阿登森林高原与艾菲尔山地): 地势陡升 (Z ≈ 5.0 ~ 14.5)
                
                flanders_factor = max(0.0, min(1.0, (x - (-110)) / 100.0))
                # 沿东南对角线走向阿登高原递增
                se_dist = (x - (-10.0)) * 0.6 + (-25.0 - y) * 0.8
                
                if se_dist > 0:
                    base_z = 2.5 + (se_dist / 80.0)**1.3 * 9.5
                    # 艾菲尔山脉东段局部隆起
                    if x > 40 and y < -10:
                        eifel_bump = math.exp(-((x - 60)**2 + (y - (-35))**2) / 600.0) * 3.5
                        base_z += eifel_bump
                else:
                    # 佛兰德斯与布拉班特温和起伏原野
                    base_z = 1.0 + flanders_factor * 1.8 + math.sin(x*0.12)*0.4 + math.cos(y*0.14)*0.4
                    
                # 滑铁卢决战山脊 (Mont-Saint-Jean Ridge)
                # 位于 x ≈ 8.0, y ≈ -18.0
                dist_waterloo = math.hypot(x - 8.0, y - (-18.0))
                if dist_waterloo < 12.0:
                    ridge = math.exp(-((x - 8.0)**2 / 30.0 + (y - (-18.0))**2 / 12.0)) * 1.2
                    base_z += ridge
                    
                # 滩头海岸平滑入海
                if c_dist < 4.0:
                    shore_t = max(0.0, c_dist / 4.0)
                    base_z = base_z * shore_t + 0.3 * (1.0 - shore_t)
                    
                # 河流河谷下切下陷
                r_dist = dist_to_rivers(x, y)
                if r_dist < 2.5 and base_z > 1.2:
                    dip = (1.0 - r_dist / 2.5) * min(2.0, base_z - 0.8)
                    base_z -= dip
                    
                z = max(0.2, base_z)
                
            height_grid[j, i] = z
            vertices.append((x, y, z))

    print(f"顶点构建完毕: 共 {len(vertices)} 顶点。高程最低 {height_grid.min():.2f}, 最高 {height_grid.max():.2f}")

    # 5. 生成三角面片与地貌生态材质分级
    faces = []
    
    for j in range(NY - 1):
        y_mid = (ys[j] + ys[j+1]) / 2.0
        for i in range(NX - 1):
            x_mid = (xs[i] + xs[i+1]) / 2.0
            
            v_bl = j * NX + i
            v_br = j * NX + (i + 1)
            v_tr = (j + 1) * NX + (i + 1)
            v_tl = (j + 1) * NX + i
            
            c_dist = dist_to_coastline(x_mid, y_mid)
            px, py = to_pixel(x_mid, y_mid)
            pixel_rgb = sat_arr[py, px]
            r, g, b = int(pixel_rgb[0]), int(pixel_rgb[1]), int(pixel_rgb[2])
            
            # (1) 海洋
            if c_dist < -0.8:
                terrain = 15 if c_dist < -15.0 else 0
            else:
                # (2) 河流与过河浅滩
                r_dist = dist_to_rivers(x_mid, y_mid)
                is_ford = any(math.hypot(x_mid - bx, y_mid - by) < 3.0 for bx, by in bridges)
                        
                if is_ford and r_dist < 2.0:
                    terrain = 6 # 浅滩/桥梁 (Bridge/Ford)
                elif r_dist < 1.2:
                    terrain = 7 # 河流 (River)
                else:
                    # (3) 陆地植被与山地判定
                    z_avg = (height_grid[j, i] + height_grid[j, i+1] + height_grid[j+1, i] + height_grid[j+1, i+1]) / 4.0
                    
                    # 索瓦尼森林 (布鲁塞尔南侧，掩护滑铁卢战场的山毛榉森林)
                    is_soignes = (math.hypot(x_mid - 12.0, y_mid - (-10.0)) < 9.0)
                    # 莫尔马勒森林 (阿韦讷/勒凯努瓦要塞以南的古老森林)
                    is_mormal = (math.hypot(x_mid - (-22.0), y_mid - (-60.0)) < 8.0)
                    
                    # 卫星图暗绿森林识别
                    is_sat_forest = (g > r + 3 and g > b and r < 70 and g < 90)
                    
                    # 阿登高原地界 (桑布尔-马斯河以南与以东)
                    in_ardennes = (y_mid < -28.0 and x_mid > 5.0) or (y_mid < -15.0 and x_mid > 40.0)
                    
                    if z_avg > 9.5:
                        terrain = 1 if (r_dist > 3.0 and z_avg > 11.0) else 8 # 高峰与山地
                    elif in_ardennes:
                        terrain = 10 if (is_sat_forest or z_avg > 5.5) else 3 # 阿登密林 vs 谷地耕地
                    elif is_soignes or is_mormal or (is_sat_forest and z_avg > 2.0):
                        terrain = 10 # 平原森林 (索瓦尼/莫尔马勒森林)
                    else:
                        terrain = 3  # 温带平原 (佛兰德斯、布拉班特、埃诺、阿图瓦开阔耕地)
                        
            # 严格保持逆时针正面法线朝上 (+Z)
            # Tri 1: (v_bl, v_br, v_tr)
            faces.append((terrain, 0, 3, v_bl, v_br, v_tr))
            # Tri 2: (v_bl, v_tr, v_tl)
            faces.append((terrain, 0, 3, v_bl, v_tr, v_tl))

    print(f"面片构建完毕: 共 {len(faces)} 面片。")
    
    t_counts = {}
    for f in faces:
        t_counts[f[0]] = t_counts.get(f[0], 0) + 1
    print("地形材质分布统计:", t_counts)
    
    # 写入最终的 map.txt
    out_path = '/home/wxm/GOG Games/Mount Blade Warband/game/Modules/1815/map.txt'
    with open(out_path, 'w') as f:
        f.write(f"{len(vertices)}\n")
        for v in vertices:
            f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
        f.write(f"{len(faces)}\n")
        for f_data in faces:
            f.write(f"{f_data[0]} {f_data[1]} {f_data[2]} {f_data[3]} {f_data[4]} {f_data[5]}\n")
            
    print(f"【成功】已生成完全适配骑砍 1815 Mod 的原生 map.txt 文件:\n{out_path}")

if __name__ == '__main__':
    generate_map()
