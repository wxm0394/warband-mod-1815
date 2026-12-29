# 发布与分支清理指南

本文档记录如何发布大资源包（`assets-v0.1.0`）、模块版本（`v0.1.0`）以及清理历史分支。

---

## 1. 发布大资源包 (`assets-v0.1.0`)

`assets.lock.json` 当前指向 Release Tag `assets-v0.1.0`（共 5 个分卷，合计 1764 个文件、约 575.6 MiB）。

### 1.1 生成并校验本地分卷

如果尚未打包（或源素材有更新），在已放入 `.assets-src/`（或指定 `--src`）的环境中运行：

```bash
python3 tools/pack_assets.py --src .assets-src --out dist --lock assets.lock.json --version 0.1.0
```

当前已生成的 `dist/` 分卷校验和如下（与 `assets.lock.json` 一致）：

| 文件 | 文件数 | 大小 (Bytes) | SHA-256 |
|---|---:|---:|---|
| `dist/assets-core-v0.1.0.tar.zst` | 21 | 88674241 | `26464caa6458f43543749475a2ed23a8dada4e8537fcb16ab8fe04f90e9ee2ae` |
| `dist/assets-textures-01-v0.1.0.tar.zst` | 574 | 156810678 | `cbdb96993e01ca8d98ea7a5479ffb8bc7b32fe2dbea1794e3547877d0fe63853` |
| `dist/assets-textures-02-v0.1.0.tar.zst` | 559 | 154694761 | `8e2d0d2602431e8b9a1e4b88dfbb4e8f48c2341f268cbad0a0835a211ff6bc67` |
| `dist/assets-textures-03-v0.1.0.tar.zst` | 547 | 175115667 | `cf77cc81310ca4f1dabb49cd1eca5091493b08d39c245b2d59aeb80b8f7ab3dd` |
| `dist/assets-textures-04-v0.1.0.tar.zst` | 63 | 28261570 | `760740da61923bcee28773c59ad9025ca639a8da53b0d121c7ea0e7847859be1` |

> **注**：写死到 Release Notes 时建议直接从 `assets.lock.json` 导出真实 SHA-256 列表：
> ```bash
> python3 -c "import json; d=json.load(open('assets.lock.json')); print('\n'.join(f'- \`{a[\"name\"]}\`: \`{a[\"sha256\"]}\` ({a[\"size\"]} bytes)' for a in d['archives']))" > /tmp/assets-notes.md
> ```

### 1.2 上传到 GitHub Release

确保已登录 GitHub CLI (`gh auth status`)，且 `assets.lock.json` 已合入 `main`：

```bash
python3 -c "import json; d=json.load(open('assets.lock.json')); print('## Phase 1-4 Asset Archives (v' + d['version'] + ')\n\n' + '\n'.join(f'- \`{a[\"name\"]}\` ({len(a[\"files\"])} files, {a[\"size\"]} bytes): \`{a[\"sha256\"]}\`' for a in d['archives']))" > /tmp/assets-release-notes.md

gh release create assets-v0.1.0 \
  dist/assets-core-v0.1.0.tar.zst \
  dist/assets-textures-01-v0.1.0.tar.zst \
  dist/assets-textures-02-v0.1.0.tar.zst \
  dist/assets-textures-03-v0.1.0.tar.zst \
  dist/assets-textures-04-v0.1.0.tar.zst \
  --title "Europe 1815 Phase 1-4 Assets (v0.1.0)" \
  --notes-file /tmp/assets-release-notes.md
```

### 1.3 端到端联网验证

在任意临时目录或干净克隆目录测试下载与校验：

```bash
python3 tools/fetch_assets.py --root /tmp/verify-1815-assets
python3 tools/fetch_assets.py --root /tmp/verify-1815-assets --check
```

---

## 2. 发布模块版本 (`v0.1.0`)

1. 确认 `main` 上 CI 全绿，且本地运行通过：
   ```bash
   python3 tools/check_sync.py
   pytest -v tests
   ```
2. 创建附注 Tag 并推送，自动触发 `.github/workflows/release.yml`：
   ```bash
   git tag -a v0.1.0 -m "Europe 1815 v0.1.0"
   git push origin v0.1.0
   ```
3. 如需在 Release 中附带完整 Phase 1–4 整合包（前提：`assets-v0.1.0` 已发布），可在 GitHub Actions 页面手动触发 `Release Warband 1815 Module` 工作流并勾选 `fetch_large_assets=true`、填写 `tag=v0.1.0`。

---

## 3. 历史分支清理建议

清理前先核对已合并到 `origin/main` 的远端分支，切勿盲删未合并特性分支：

```bash
git fetch origin --prune
git branch -r --merged origin/main | grep -vE 'origin/(main|HEAD)'
```

确认列表无误后可按需删除已合并分支，并在 GitHub 仓库 `Settings -> General -> Pull Requests` 勾选 **Automatically delete head branches**。

---

## TODO：开源授权与仓库元数据

- [ ] **添加 `LICENSE` 文件**：选定开源协议后补充根目录 `LICENSE`（建议明确区分自研 Python/Module System 代码协议与社区/原版游戏美术音频资源权属边界）。
- [ ] **完善 GitHub 仓库信息**：在 GitHub 仓库页面补充 Description、Topics（如 `mount-and-blade`、`warband`、`napoleonic`、`1815`）与 Release 说明链接。
