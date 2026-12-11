import re
with open('/home/wxm/项目/map-editor/apps/map_editor/map_editor.py', 'r') as f:
    content = f.read()

# Fix the broken name replace
content = content.replace("name = name.replace('{!}', '')", "name = f_parts[2].replace('_', ' ').replace('{!}', '')")

# Inject script reading
script_read_code = """            except Exception as e:
                print("解析 factions.txt 失败:", e)

        # [INJECTED] Read scripts.txt
        self.scripts_filepath = os.path.join(os.path.dirname(filepath), "scripts.txt")
        self.script_ops = []
        self.party_faction_indices = {}
        if os.path.exists(self.scripts_filepath):
            with open(self.scripts_filepath, 'r') as f:
                self.scripts_lines = f.readlines()
            if len(self.scripts_lines) > 3:
                self.script_ops = self.scripts_lines[3].strip().split()
                for k in range(len(self.script_ops)):
                    if self.script_ops[k] == '1' and k+4 < len(self.script_ops):
                        if self.script_ops[k+1] == '3' and self.script_ops[k+2].startswith('93674872249306'):
                            c_val = int(self.script_ops[k+3])
                            if c_val >= 648518346341351424:
                                p_idx = c_val - 648518346341351424
                                self.party_faction_indices[p_idx] = k+4
"""
content = content.replace('            except Exception as e:\n                print("解析 factions.txt 失败:", e)', script_read_code)

# Inject faction overriding
override_code = """
            p_idx = (i - 2) // 2
            true_faction_id = parts[8]
            if p_idx in self.party_faction_indices:
                fac_val = self.script_ops[self.party_faction_indices[p_idx]]
                if fac_val.startswith("432345564227567"):
                    true_faction_id = fac_val.replace("432345564227567", "")

            p = {
                'index': i,
                'id': raw_id,
                'name': raw_name,
                'display_name': display_name,
                'category': cat,
                'angle': angle,
                'faction_id': true_faction_id,
                'faction_name': self.faction_names.get(true_faction_id, f"Faction {true_faction_id}"),
                'p_idx': p_idx,
"""

target = """            p = {
                'index': i,
                'id': raw_id,
                'name': raw_name,
                'display_name': display_name,
                'category': cat,
                'angle': angle,
                'faction_id': parts[8],
                'faction_name': self.faction_names.get(parts[8], f"Faction {parts[8]}"),"""

content = content.replace(target, override_code)

# Inject saving scripts
save_code = """                    # 写回第二行角度数据，保留桥梁及实体的精确朝向
                    if 'angle' in p and p['index'] + 1 < len(self.original_parties_lines):
                        self.original_parties_lines[p['index'] + 1] = f"{p['angle']:.6f}\\n"

                with open(self.parties_filepath, 'w', encoding='utf-8') as f:
                    f.writelines(self.original_parties_lines)

            # [INJECTED] Save scripts.txt
            if hasattr(self, 'scripts_filepath') and hasattr(self, 'script_ops') and self.script_ops:
                self.scripts_lines[3] = " " + " ".join(self.script_ops) + " \\n"
                with open(self.scripts_filepath, 'w') as f:
                    f.writelines(self.scripts_lines)
"""

save_target = """                    # 写回第二行角度数据，保留桥梁及实体的精确朝向
                    if 'angle' in p and p['index'] + 1 < len(self.original_parties_lines):
                        self.original_parties_lines[p['index'] + 1] = f"{p['angle']:.6f}\\n"

                with open(self.parties_filepath, 'w', encoding='utf-8') as f:
                    f.writelines(self.original_parties_lines)"""

content = content.replace(save_target, save_code)

# Fix on_faction_changed to update scripts
faction_change_code = """    def on_faction_changed(self, index):
        if not hasattr(self, 'current_selected_party') or not self.current_selected_party:
            return
        faction_id = self.combo_properties_faction.itemData(index)
        faction_name = self.combo_properties_faction.currentText()
        if faction_id and self.current_selected_party.get('faction_id') != faction_id:
            self.current_selected_party['faction_id'] = faction_id
            self.current_selected_party['faction_name'] = faction_name
            self.current_selected_party['parts'][8] = faction_id

            # [INJECTED] Update scripts
            p_idx = self.current_selected_party.get('p_idx')
            if hasattr(self, 'party_faction_indices') and p_idx in self.party_faction_indices:
                fac_token_idx = self.party_faction_indices[p_idx]
                self.script_ops[fac_token_idx] = "432345564227567" + faction_id

"""

faction_target = """    def on_faction_changed(self, index):
        if not hasattr(self, 'current_selected_party') or not self.current_selected_party:
            return
        faction_id = self.combo_properties_faction.itemData(index)
        faction_name = self.combo_properties_faction.currentText()
        if faction_id and self.current_selected_party.get('faction_id') != faction_id:
            self.current_selected_party['faction_id'] = faction_id
            self.current_selected_party['faction_name'] = faction_name
            self.current_selected_party['parts'][8] = faction_id
"""
content = content.replace(faction_target, faction_change_code)

with open('/home/wxm/项目/map-editor/apps/map_editor/map_editor.py', 'w') as f:
    f.write(content)
print("Patch applied.")
