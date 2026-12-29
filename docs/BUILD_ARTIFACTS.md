# 编译产物管理说明（方案 B 过渡 & 切换方案 A）

本仓库由 `Module_system/*.py` 编译生成 **32 个根目录 `.txt` 文件**（以及 `Module_system/ID_*.py`）：

```text
actions.txt           conversation.txt      dialog_states.txt     factions.txt
info_pages.txt        item_kinds1.txt       map_icons.txt         menus.txt
meshes.txt            mission_templates.txt music.txt             particle_systems.txt
parties.txt           party_templates.txt   postfx.txt            presentations.txt
quests.txt            quick_strings.txt     scene_props.txt       scenes.txt
scripts.txt           simple_triggers.txt   skills.txt            skins.txt
sounds.txt            strings.txt           tableau_materials.txt tag_uses.txt
triggers.txt          troops.txt            variable_uses.txt     variables.txt
```

> **注意**：根目录的 `map.txt`、`game_variables.txt`、`requirements.txt` 以及 `languages/` 下的 `.csv` **不是** `Module_system` 编译产物，不受下述策略影响。

---

## 当前状态：方案 B（产物入库 + 冲突防护 + CI 同步校验）

为了让玩家或外部工具可直接从源码仓库加载，当前仍保留这 32 个 `.txt` 在 Git 跟踪中，但通过三层机制防止脏 diff 与不同步：

1. **`.gitattributes`**：仅对上述 32 个根路径文件设置 `-diff merge=ours`，避免 PR diff 被大段编译产物淹没，并在分支合并冲突时自动保留当前分支版本（之后重新编译即可）。
2. **本地 Git 驱动配置**：克隆后运行一次：
   ```bash
   bash tools/setup_git.sh
   ```
   等价于执行 `git config merge.ours.driver true`。
3. **无污染同步门禁**：
   ```bash
   python3 tools/check_sync.py
   ```
   该脚本会在临时目录重新执行 `Module_system/process_all.py`，与仓库内已提交的 32 个 `.txt` 及 `ID_*.py` 逐字节比对；任何未同步都会返回非零并阻断 CI。

**日常开发原则**：永远只改 `Module_system/*.py`，修改后跑 `./build.sh`（或 `python3 tools/pipeline.py build`）并把重新生成的 `.txt` 一并提交；切勿用外部编辑器直接改根目录 `.txt` 而不回写源码。

---

## 未来切换：方案 A（源码单一真源，`.txt` 不入库）

当 Release 打包流水线（`.github/workflows/release.yml`）稳定运行几个版本后，可切换为方案 A，彻底消除并行 PR 的 `.txt` 冲突：

### 1. 预览将要执行的变更（默认 dry-run）
```bash
bash tools/switch_to_plan_a.sh
```

### 2. 正式执行切换
```bash
bash tools/switch_to_plan_a.sh --apply
```
该脚本只会把上述 **32 个编译产物** 从 Git 索引中移除（`git rm --cached` 保留本地文件）并添加到 `.gitignore`，不会动 `map.txt`、`game_variables.txt` 或 `requirements.txt`。

### 3. 同步更新 CI 与文档
1. 在 `.github/workflows/ci.yml` 中移除 `python3 tools/check_sync.py` 与 `git diff --exit-code -- '*.txt'` 校验步骤，保留 `python3 tools/pipeline.py build && python3 tools/pipeline.py validate --skip-large-assets`。
2. 玩家安装不再直接拉源码根目录，而是下载 `release.yml` 产物（已包含编译好的 32 个 `.txt`）叠加 `assets-v*` 资源包。
3. 提交变更：
   ```bash
   git commit -m "chore: switch compiled root *.txt artifacts to Plan A (CI-built)"
   ```

### 回退到方案 B
如需恢复跟踪，从 `.gitignore` 删除 `# Plan A:` 区块后执行 `git add <32个txt文件>` 并恢复 `ci.yml` 中的 `tools/check_sync.py` 步骤即可。
