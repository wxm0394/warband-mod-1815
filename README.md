# Europe 1815: Hundred Days (Mount & Blade: Warband 1.174 Mod)

Native Python 3.11+ Module System, deterministic build pipeline, 4-layer static validator, SHA-256 verified Release asset distribution, and automated CI for **Europe 1815** (Warband 1.171 / 1.174 Linux & Windows, zero WSE required).

---

## 1. Quick Start

### 1.1 克隆并拉取大资源（完整可运行环境）

为了保持 Git 仓库轻量且避免 Git LFS 流量配额限制，Phase 1–4 大体积二进制资源（原始约 1.09 GiB，`.tar.zst` 压缩分卷合计约 575.6 MiB）通过 **GitHub Release + SHA-256 校验清单** (`assets.lock.json`) 分发。

```bash
# 1. 克隆仓库到 Warband 的 Modules 目录（或克隆后软链接过去）
git clone https://github.com/wxm0394/warband-mod-1815.git "1815"
cd "1815"

# 2. 一次性配置 Plan B 合并驱动（推荐开发者运行）
bash tools/setup_git.sh

# 3. 下载并校验 Phase 1–4 资源分卷（仅依赖 Python 3 标准库 + zstd 或 python zstandard）
python3 tools/fetch_assets.py

# 4. 构建与全量审计
bash build.sh
```

> **离线 / 校验常用参数**：
> - `python3 tools/fetch_assets.py --check`：仅逐文件校验 SHA-256，不下载（缺失或损坏返回非零）。
> - `python3 tools/fetch_assets.py --from dist`：从本地目录离线还原分卷。
> - `python3 tools/fetch_assets.py --only core`：仅拉取核心 BRF + 音乐卷（跳过贴图卷）。
> - `python3 tools/fetch_assets.py --lock-only`：仅校验 `assets.lock.json` 结构与哈希格式（CI 使用）。

### 1.2 启动游戏

将本仓库目录置于 `<Warband 安装目录>/Modules/1815` 下，启动 Mount & Blade: Warband 启动器并选择 **`1815`**（`Europe 1815`）即可。

---

## 2. 构建模式说明 (`build.sh` & `tools/pipeline.py`)

`build.sh` 支持从**任意工作目录**调用，默认开启 `set -euo pipefail`，审计或校验失败会直接非零退出：

| 命令 | 适用场景 | 执行内容 |
|---|---|---|
| `bash build.sh` / `--mode=auto` | 默认自动探测 | 若存在 `Resource/` 则等价 `full-build`；否则等价 `source-only` |
| `bash build.sh --mode=full-build` | 完整本地安装 | 语法检查 + `process_all.py` + 严格 `validate`（含全部 BRF/OGG）+ `audit_assets.py` |
| `bash build.sh --mode=source-only` | CI / 纯源码环境 | 语法检查 + `process_all.py` + `validate --skip-large-assets`（跳过审计） |
| `bash build.sh --mode=quick` | 本地快速迭代 | 语法检查 + `process_all.py` + `validate --skip-large-assets`（不因未下载大资源报错） |

其他常用命令：

```bash
# 运行自动化 unit/regression/4-layer 测试
pytest -v tests

# 无污染校验 Module_system/*.py 与已提交 32 个根目录 *.txt / ID_*.py 是否逐字节同步
python3 tools/check_sync.py

# Pipeline CLI
python3 tools/pipeline.py build --check-id-drift --report /tmp/build-report.json
python3 tools/pipeline.py validate --report /tmp/validate-report.json
```

---

## 3. 仓库架构与编译产物策略（方案 B / 方案 A）

- **`Module_system/`** (Python 3.11+ UTF-8 Module System)：
  - `process_all.py`: 单进程快速编译器（`O(1)` `find_object` 缓存、`ID_items.py` / `ID_scene_props.py` 自动引导、内置 4 层硬校验门禁）。
  - `build_module.py` & `build_module.bat`: 29 步独立进程构建脚本，支持 `--check-id-drift`。
  - `core/validation.py`: 4 层静态校验（Layer 1 重复 ID、Layer 2 兵种装备/弹药/升级 DAG、Layer 3 控制流 `try` 块平衡、Layer 4 简中本地化与 `Data/font_data.xml` 字形覆盖）。
- **`tools/`**:
  - `pipeline.py`: 统一工程入口（`build`、`validate`、`audit`、`package`）。
  - `fetch_assets.py` / `pack_assets.py`: 基于 `assets.lock.json` 的标准库分卷下载器与确定性打包器。
  - `check_sync.py`: 在临时目录编译并逐字节核对 32 个产物 `.txt` 与 `ID_*.py`。
  - `audit_assets.py`: 全量本地二进制资产交叉审计（DDS / BRF / Shader / SceneObj）。
  - `setup_git.sh` / `switch_to_plan_a.sh`: Git `merge=ours` 配置与产物管理切 A 脚本。
- **`tests/`**: `pytest` 单元测试与 4 层回归测试。
- **`.github/workflows/`**:
  - `ci.yml`: Cone-mode sparse checkout CI（`compileall`、`pytest`、`check_sync.py`、`pipeline.py build --check-id-drift`、`fetch_assets.py --lock-only`、`pipeline.py validate --skip-large-assets`）。
  - `release.yml`: 手动或 `v*` Tag 触发，打包可运行发布包与 SHA-256 manifest。

**编译产物管理（当前为方案 B，支持一键切换方案 A）**：
- 当前采用 **方案 B** 过渡：`Module_system` 编译输出的 32 个根目录 `.txt` 仍跟踪入库，并在 `.gitattributes` 仅对该 32 个文件配置 `-diff merge=ours`，配合 `tools/setup_git.sh` 与 `tools/check_sync.py` 防冲突、防漂移。
- 当打包链路稳定后，可按 [docs/BUILD_ARTIFACTS.md](docs/BUILD_ARTIFACTS.md) 切换为 **方案 A**（源码单一真源，不再入库 32 个 `.txt`）。

---

## 4. 大资源清单与分卷 (`assets.lock.json`)

Release Tag `assets-v0.1.0` 共包含 **6 个确定性分卷**（1775 个文件）：

| 分卷名 | 包含内容 | 文件数 | 压缩后大小 |
|---|---|---:|---:|
| `assets-core-v0.1.0.tar.zst` | `module.ini` 声明的 12 个 Phase 1–4 `.brf` + `music.txt` 引用的 9 个 `.ogg` | 21 | 84.57 MiB |
| `assets-textures-01-v0.1.0.tar.zst` | Phase 3/4 未入库贴图分卷 1 (`Textures/*.dds`) | 574 | 149.55 MiB |
| `assets-textures-02-v0.1.0.tar.zst` | Phase 3/4 未入库贴图分卷 2 (`Textures/*.dds`) | 559 | 147.53 MiB |
| `assets-textures-03-v0.1.0.tar.zst` | Phase 3/4 未入库贴图分卷 3 (`Textures/*.dds`) | 547 | 167.00 MiB |
| `assets-textures-04-v0.1.0.tar.zst` | Phase 3/4 未入库贴图分卷 4 (`Textures/*.dds`) | 63 | 26.95 MiB |
| `assets-phase5-nw-v0.1.0.tar.zst` | Phase 5 拿破仑战争战场全量迁移补充包（2 个 Linux GLSL 安全 `.brf` + 9 张缺失 `.dds`） | 11 | 12.67 MiB |

- **14 个 Phase 1–5 BRF**：`phase1_taverns_1815.brf`、`phase1_map_icons_1815.brf`、`phase2a_weapons_1815.brf`、`phase2a_civilians_1815.brf`、`phase2b_uniforms_major_1815.brf`、`phase2b_uniforms_dutch_1815.brf`、`phase2b_uniforms_german_1815.brf`、`phase3_waterloo_props_1815.brf`、`phase3_laigle_cities_1815.brf`、`phase3_palaces_interiors_1815.brf`、`phase4_forts_1815.brf`、`phase4_cities16_1815.brf`、`phase5_nw_tier3_mat.brf`、`phase5_nw_tier3_geo.brf`。
- **31 张自定义战斗地图 + 16 张大地图野战随机池 + 44 座大地图棱堡/海防要塞外景**：完整迁入《拿破仑战争》一、二、三梯队全部 28 张历史战场与星形要塞（含自动障碍雕刻烘焙 AI Mesh、跨 Mod `spr_*` / `flora_kinds.txt` 重映射与简繁英德法土六语地名）；自定义战斗合计 16 张野战/登陆图 + 15 张要塞攻防图；大地图除 4 座已精修据点（列日、沙勒罗瓦、尼韦勒、四臂村）外，其余 44 座原版中世纪城堡外景（`castle_*_exterior`）已全部按海岸/内陆地理替换为 19 世纪拿破仑棱堡与堑壕防线（完整支持攻城强攻、守军出击、庭院漫步与典狱长劫狱）。
- **9 个 `.ogg` 音乐**：`beethoven_symphony_5_1.ogg`、`chopin_polonaise_military.ogg`、`franz_schubert_marche_militaire.ogg`、`mozart_eine_kleine_nachtmusik_allegro.ogg`、`rossini_william_tell_overture.ogg`、`strauss_radetzky_march.ogg`、`tchaikovsky_overture_1812.ogg`、`vivaldi_winter_allegro.ogg`、`wagner_ride_of_the_valkyries.ogg`（`music.txt` 中的引擎占位符 `cant_find_this.ogg` 已显式豁免）。
- 完整文件级 SHA-256 与分卷校验和见 `assets.lock.json`；发布流程见 [docs/RELEASING.md](docs/RELEASING.md)。
