with open('scripts.txt', 'r') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if line.startswith(' 86 22 1') and '1257' in line:
        lines[i] = line.replace(' 1257 ', ' 1815 ')
        break

with open('scripts.txt', 'w') as f:
    f.writelines(lines)
