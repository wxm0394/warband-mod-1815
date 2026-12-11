with open('map.txt', 'r') as f:
    lines = f.readlines()

for i in range(len(lines)):
    # Faces start after the vertex list. We can just check lines that start with '7 ' and have 6 integers.
    # Actually, face lines are like '7 0 3 5295 5079 5296'
    parts = lines[i].split()
    if len(parts) == 6 and parts[0] == '7' and parts[1] == '0' and parts[2] == '3':
        lines[i] = '8' + lines[i][1:]

with open('map.txt', 'w') as f:
    f.writelines(lines)

print("Fixed map.txt by converting all Bridge (7) faces back to River (8).")
