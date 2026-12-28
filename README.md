# Europe 1815: Hundred Days (Mount & Blade: Warband 1.174 Mod)

Native Python 3.11+ Module System, deterministic build pipeline, 4-layer static validator, and automated CI for **Europe 1815** (Warband 1.171 / 1.174 Linux & Windows).

## 1. Repository & Modular Architecture

- **`Module_system/`** (Python 3.11+ UTF-8 Module System):
  - `process_all.py`: Single-process fast compiler with `O(1)` `find_object` cache, automatic `ID_items.py`/`ID_scene_props.py` bootstrap, and built-in 4-layer validation gate.
  - `build_module.py` & `build_module.bat`: CWD-independent 29-step builder with fail-fast error handling and `--check-id-drift` guard.
  - `core/validation.py`: 4-layer hard validator (`SystemExit(1)` on any failure):
    1. **Layer 1**: Duplicate ID checks across all 17 canonical Warband tables (`items`, `troops`, `scripts`, `scenes`, `scene_props`, `mission_templates`, `game_menus`, `quests`, `parties`, `sounds`, `particle_systems`, `animations`, `presentations`, `meshes`, `tableau_materials`, `factions`, `party_templates`).
    2. **Layer 2**: Troop inventory bounds, firearm-vs-cartridge pairing invariant, troop upgrade DAG integrity (0 invalid targets, 0 cycles), and 1815 era-gear hygiene on campaign guards/elders.
    3. **Layer 3**: Exact `try_begin` / `try_for_*` / `try_end` control-flow block balance across all 6 opcode-bearing modules.
    4. **Layer 4**: CNS localization integrity (`languages/cns/*.csv` duplicate keys, 100% real-item key coverage, and `Data/font_data.xml` glyph verification).
- **`tools/`**:
  - `pipeline.py`: Unified CLI (`build`, `validate`, `audit`, `package`) with 5 cloud-safe deterministic quality gates and SHA256 JSON reports.
  - `audit_assets.py`: Full local binary asset cross-checker (BRF/DDS/Shader/SceneObj).
  - `build_1815_historical_map.py`: Single deterministic 1815 Europe campaign map generator.
  - `generate_vauban_fort_brf.py`: Vauban star-fort BRF generator.
  - `archive/`: Archived historical one-off migration/patching scripts kept for provenance.
- **`tests/`**: `pytest` unit & regression test suite covering all 4 validation layers, troop gear regressions, and `module.ini` invariants.
- **`.github/workflows/ci.yml`**: Cone-mode sparse checkout CI running `compileall`, `pytest`, `pipeline.py build --check-id-drift`, `git diff --exit-code`, and `pipeline.py validate`.

## 2. Quick Build & Verification

```bash
# Full syntax check + single-process fast build + 4-layer validation + quality gates
bash build.sh --mode=source-only

# Run automated pytest suite
pytest -v tests

# Run pipeline CLI with ID drift check and JSON report
python3 tools/pipeline.py build --check-id-drift --report /tmp/build-report.json
python3 tools/pipeline.py validate --report /tmp/validate-report.json
```

## 3. Local Binary Asset Overlay (Phase 1–4)

To keep GitHub clones lightweight and within repository size limits, the heavy Phase 1–4 binary asset overhaul (~459 MiB) stays local-only and is **not** committed to Git. CI runs in `source-only` sparse-checkout mode, while a runnable game installation requires overlaying the local Phase 1–4 asset pack into `Resource/`, `Textures/`, `SceneObj/`, `Music/`, and `Sounds/`.

Required local-only BRFs declared in `module.ini` (12 files):
- **Phase 1**: `phase1_taverns_1815.brf`, `phase1_map_icons_1815.brf`
- **Phase 2A/2B**: `phase2a_weapons_1815.brf`, `phase2a_civilians_1815.brf`, `phase2b_uniforms_major_1815.brf`, `phase2b_uniforms_dutch_1815.brf`, `phase2b_uniforms_german_1815.brf`
- **Phase 3**: `phase3_waterloo_props_1815.brf`, `phase3_laigle_cities_1815.brf`, `phase3_palaces_interiors_1815.brf`
- **Phase 4**: `phase4_forts_1815.brf`, `phase4_cities16_1815.brf`

Required local-only Phase 1 music tracks declared in `music.txt` (9 `.ogg` files):
- `beethoven_symphony_5_1.ogg`, `chopin_polonaise_military.ogg`, `franz_schubert_marche_militaire.ogg`, `mozart_eine_kleine_nachtmusik_allegro.ogg`, `rossini_william_tell_overture.ogg`, `strauss_radetzky_march.ogg`, `tchaikovsky_overture_1812.ogg`, `vivaldi_winter_allegro.ogg`, `wagner_ride_of_the_valkyries.ogg`

On a full local installation, run `bash build.sh --mode=full-build` to execute both the source gates and `tools/pipeline.py audit`.
