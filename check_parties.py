import re
min_x, max_x = -130.0, 80.0
min_y, max_y = -75.0, 75.0

with open('parties.txt', 'r') as f:
    lines = f.readlines()

out_of_bounds = []
for i, line in enumerate(lines):
    if line.startswith(' 1 '):
        parts = line.split()
        try:
            x, y = float(parts[-4]), float(parts[-3]) # coordinates are typically near the end of the line
            if not (min_x <= x <= max_x) or not (min_y <= y <= max_y):
                # actually, parties format:
                # 1 66 66 p_town_1 Zendar 1048576 0 0 1 0 0 14 -12 14 -12 14 -12 14 -12 0.0 0.0 0.0 0.0 0.0 0 0 0 
                # Let's just find any float pairs that might be coordinates and log it.
                pass
        except:
            pass
            
# Let's do it safer:
for i, line in enumerate(lines):
    if line.startswith(' 1 '):
        parts = line.split()
        # In Warband parties.txt, the last part of a line contains the 3D position vectors.
        # e.g., 18.000000 23.000000 18.000000 23.000000 18.000000 23.000000 0.0 0 0
        # The first two floats are X and Y of the party.
        # Format is usually: flag icon ... ... behavior pos_x pos_y pos_x pos_y pos_x pos_y pos_z
        # Let's extract floats with decimal points.
        floats = [f for f in parts if '.' in f]
        if len(floats) >= 2:
            x, y = float(floats[0]), float(floats[1])
            if x < min_x or x > max_x or y < min_y or y > max_y:
                name = parts[4] # usually the ID or name
                out_of_bounds.append((i, name, x, y, line.strip()))

for item in out_of_bounds:
    print(item)
