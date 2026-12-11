coords = {
    "Waterloo": (8.0, -14.0),
    "Quatre_Bras": (8.0, -38.0),
    "Ligny": (22.0, -40.0),
    "Wavre": (20.0, -15.0),
    "Sombreffe": (24.0, -38.0),
    "Plancenoit": (12.0, -22.0),
    "La_Haye_Sainte": (8.5, -18.0),
    "Genappe": (8.0, -30.0),
    "Mont-Saint-Jean": (8.0, -16.0),
    "Frasnes": (8.0, -42.0),
    "Beaumont": (5.0, -55.0),
    "Gembloux": (26.0, -25.0),
    "Tournai": (-32.0, -25.0),
    "Aachen": (65.0, -5.0),
    "Philippeville": (20.0, -60.0),
    "Avesnes-sur-Helpe": (-5.0, -65.0),
    "Dinant": (32.0, -55.0),
    "Maastricht": (52.0, -10.0),
    "Le_Quesnoy": (-20.0, -55.0),
    "Braine-le-Comte": (-10.0, -25.0),
    "Chapelle-Saint-Lambert": (15.0, -20.0),
    "Bergues": (-110.0, 55.0),
    "Enghien": (-15.0, -15.0),
    "Seneffe": (0.0, -35.0),
    "Fosses-la-Ville": (25.0, -45.0),
    "Boussu": (-22.0, -45.0),
    "Veurne_Outworks": (-95.0, 60.0),
    "Nieuwpoort": (-85.0, 68.0),
    "Petit-Fort-Philippe": (-112.0, 60.0),
    "Bonn": (85.0, 20.0)
}

with open('parties.txt', 'r', encoding='utf-8', errors='ignore') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if line.startswith(' 1 '):
        parts = line.split()
        if len(parts) > 5:
            party_name = parts[4]
            if party_name in coords:
                x, y = coords[party_name]
                # Format: ... pos_x pos_y pos_x pos_y pos_x pos_y 0.0 ...
                # find the first float
                idx = 0
                for j, p in enumerate(parts):
                    if '.' in p:
                        idx = j
                        break
                
                if idx > 0 and len(parts) >= idx + 6:
                    for j in range(idx, idx+6, 2):
                        parts[j] = f"{x:.6f}"
                        parts[j+1] = f"{y:.6f}"
                    lines[i] = " " + " ".join(parts) + " \n"

with open('parties.txt', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print("Coordinates updated successfully for 1815 Mod!")
