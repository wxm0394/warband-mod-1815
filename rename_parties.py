import re

renames_exact = {
    "Mazen": "Waterloo",
    "Hanun": "Quatre_Bras",
    "Bree": "Ligny",
    "Opitter": "Wavre",
    "Solt": "Sombreffe",
    "Ilvia": "Plancenoit",
    "Ruldi": "La_Haye_Sainte",
    "Dashbigha": "Genappe",
    "Pagundur": "Mont-Saint-Jean",
    "Glunmar": "Frasnes",
    "Tash_Kulun": "Beaumont",
    "Buillin": "Gembloux",
    "Lovie": "Tournai",
    "Cont": "Aachen",
    "Couthof": "Philippeville",
    "Dozingem": "Avesnes-sur-Helpe",
    "Antewerpen_II": "Dinant",
    "Hasselt_II": "Maastricht",
    "Caudry_II": "Le_Quesnoy",
    "Nivelles_II": "Braine-le-Comte",
    "Nivelles_III": "Chapelle-Saint-Lambert",
    "Cassel_village": "Bergues",
    "Ath_village": "Enghien",
    "Brakel_II": "Seneffe",
    "Brakel_III": "Fosses-la-Ville",
    "Dour_II": "Boussu",
    "Diksmuide_II": "Veurne_Outworks",
    "Ramskapelle_II": "Nieuwpoort",
    "Bray-Dunes_II": "Petit-Fort-Philippe",
    "Pezelhoek": "Bonn",
    "Licge": "Liège",
    "Hazebrouk": "Hazebrouck",
    "Armenticres": "Armentières",
    "Haubourin": "Haubourdin",
    "Bambrai": "Cambrai",
    "Mechelan": "Mechelen",
    "Wargem": "Waregem",
    "Roselare": "Roeselare",
    "Secin": "Seclin",
    "Raisemes": "Raismes",
    "Fieurus": "Fleurus",
    "Zeebrogge": "Zeebrugge"
}

with open('parties.txt', 'r', encoding='utf-8', errors='ignore') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if line.startswith(' 1 '):
        parts = line.split()
        if len(parts) > 5:
            party_name = parts[4]
            if party_name in renames_exact:
                new_name = renames_exact[party_name]
                # Replace exactly the 5th token
                parts[4] = new_name
                lines[i] = " " + " ".join(parts) + " \n"

with open('parties.txt', 'w', encoding='utf-8') as f:
    f.writelines(lines)
