import re

min_x, max_x = -120.0, 70.0
min_y, max_y = -65.0, 65.0

with open('parties.txt', 'r') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if line.startswith(' 1 '):
        parts = line.split()
        floats = [f for f in parts if '.' in f]
        if len(floats) >= 2:
            x, y = float(floats[0]), float(floats[1])
            if x < min_x or x > max_x or y < min_y or y > max_y:
                # clamp
                new_x = max(min_x, min(max_x, x))
                new_y = max(min_y, min(max_y, y))
                # The line format ends with: pos_x pos_y pos_x pos_y pos_x pos_y 0.0 ...
                # Let's replace the floats string. This is a bit tricky, let's just replace all occurrences of old_x and old_y if they have identical precision.
                # Actually, the format is exact.
                
                # A safer approach:
                # We find the index of the first float in parts
                idx = 0
                for j, p in enumerate(parts):
                    if '.' in p:
                        idx = j
                        break
                
                if idx > 0 and len(parts) >= idx + 6:
                    for j in range(idx, idx+6, 2):
                        parts[j] = f"{new_x:.6f}"
                        parts[j+1] = f"{new_y:.6f}"
                        
                    lines[i] = " " + " ".join(parts) + " \n"

with open('parties.txt', 'w') as f:
    f.writelines(lines)
