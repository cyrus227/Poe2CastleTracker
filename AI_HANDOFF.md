# AI_HANDOFF.md — PoE 2 Conquerors of Wraeclast Castle Tracker

## 狀態
- 原型完成（2026-12-17）。官方 endpoint 實測成功，快照＋統計＋靜態頁可運作，測試 10/10 通過；同日 19:30 HKT 已取第三份快照並驗證真實易主事件；同日修正 `file://` 開啟時 `fetch(data.json)` 被瀏覽器擋（`Failed to fetch`）的問題。
- 已推送公開 GitHub repo（2026-12-17，initial commit `9fefd85`，14 檔含 4 份快照）；workflow 檔因 GitHub App 無 workflows 權限未推送，待使用者在 GitHub 網頁新增 `.github/workflows/snapshot.yml` 後自動抓取才生效；Pages 待使用者啟用（main/root）。
- 定時快照已啟用（2026-12-17 使用者批准）：每 30 分鐘在 Muse 端執行 `fetch-and-build` 累積快照；無易主／新 Under Attack／Blood Moon 時靜默，有變化才回報。使用者要求停止時停用排程。
- GitHub repo 版已備妥（未建立 repo）：`.github/workflows/snapshot.yml` 每 30 分鐘自動抓取＋commit 快照與資料檔，Pages 由 main/root 部署即可取代 Muse 排程。限制：GitHub App 無建立 repo 與 workflows 寫入權限，repo 須使用者手動建立、workflow 檔須使用者自行加入（或上傳整個 repo 套件）；Actions 排程可能延遲，公開 repo 60 天無活動會停用排程。private repo 亦可自動抓取（且無 60 天停用規則），但 GitHub Free 的 Pages 只支援公開 repo（private 需 Pro 以上、網站仍公開），且 Actions 用量計入每月免費額度（Free 約 2,000 Linux 分鐘、每 job 最少計 1 分鐘；每 30 分鐘約 1,440 次/月）。repo 上線並驗證首次自動 commit 後，應停用 Muse 端排程避免重複抓取。

## 架構
- 零第三方依賴，Python 3 stdlib（`tracker.py`）＋單一靜態 `index.html`（無外部 CDN）。
- 資料流：`fetch` 抓 endpoint → `snapshots/snapshot-<UTC>.json`（不含帳號名）→ `build` 產生 `data.json`＋`data.js`（不含帳號名）→ `index.html` 優先讀 `data.js` 的 `window.CASTLE_DATA`（`file://` 可直接開啟），無 `data.js` 時才 `fetch(data.json)`。
- 禮貌使用：快取間隔預設 5 分鐘、硬下限 5 分鐘（`--interval-minutes` 可調大，調小會被夾到 5）；`--force` 才強制抓取。`watch` 模式同間隔循環。

## 執行／測試
瀏覽：開 GitHub Pages 網址，頁面每 5 分鐘自動抓最新 `data.json`；本機直接開 `index.html` 讀 `data.js`。不需 .bat／本機伺服器（`refresh-and-open.bat` 已移除）。註：官方 endpoint 無 CORS header，瀏覽器不能直接 fetch 即時資料，須經 Actions／排程產生 data 檔。
```bash
cd poe2-castle-tracker
python3 tracker.py fetch-and-build        # 抓取（受快取間隔限制）＋產生 data.json／data.js
python3 tracker.py watch                  # 每 5 分鐘抓取＋重建
python3 -m unittest discover -s tests     # 測試
```
註：之後直接雙擊 `index.html` 亦可（讀 `data.js`）；資料新舊看頁面頂部「來源更新」時間。

## API Schema（2026-12-17 實測）
- Endpoint：`https://web.poecdn.com/api/endgame-castles/Conquerors%20of%20Wraeclast`
- 回應：`{"data": [...99 座...], "meta": {"last_update": "<ISO8601 UTC>"}}`
- 每座欄位：`index` int、`block_x`/`block_y` int（實測 x −22..21、y 0..21）、`captured` ISO8601 UTC、`faction` str（實測 Ezomyte／Maraketh／Karui）、`account` str、`relative_strength` float 0..1、`commanders` int、`adjacent_castle_indices` int[]、`flags` dict。
- `flags` 實測只見 `{"UnderAttack": true}`（1 座）或 `{}`。Blood moon 的實際 key 名未實測到，程式以 key 含 `blood`（不分大小寫）比對，fixture 以 `BloodMoon` 假設測試；出現真實樣本後須核對。

## 已驗證
- Endpoint 單次抓取 200、99 座、欄位齊全無 null。
- 快取略過邏輯、`build` 統計輸出、`data.json` 不含帳號名。
- 單元測試 8/8：解析（含缺欄位拒絕）、佔比合計、flags 篩選、最近佔領排序、易主比對（有／無變化）。
- 實測當下佔比：Ezomyte 46（46.5%）、Maraketh 36（36.4%）、Karui 17（17.2%）；UnderAttack 1 座（#10）。
- 第二份真實快照（2026-12-17 18:37 HKT）：佔比不變、易主事件 0、UnderAttack 仍為 #10、`flags` 仍只見 `UnderAttack`，`data.json` 確認不含 `account`。
- 第三份真實快照（2026-12-17 19:30 HKT）：真實易主正例 #57 Maraketh → Karui（`captured` 19:30:54 HKT）；佔比 Ezomyte 46（46.5%）、Maraketh 35（35.4%）、Karui 18（18.2%）；UnderAttack 已清零、Blood Moon 仍無樣本。
- `file://` 修正：`build` 同步產生 `data.js`，`index.html` 優先讀 `window.CASTLE_DATA`；JS 語法（`node --check`）與 `data.js` 解析已驗證，Windows 雙擊開啟待使用者實機確認。

## 未驗證
- 修正版 `index.html` 未以瀏覽器實開驗證（散點圖座標方向、版面）；舊版已實開但因 `file://` fetch 被擋而顯示載入失敗。
- Blood moon flag 實際 key 名與顯示。
- endpoint 長期可用性、更新頻率與 rate limit（官方未公布；維持 ≥5 分鐘間隔）。

## 待辦
- 累積快照後分析易主頻率與趨勢（`data.json` 已含累積 `ownership_changes`、`latest_changes`、`faction_history`；頁面有「勢力趨勢」卡顯示最近 12 份快照）。
- 確認 blood moon flag key；必要時補城堡名稱對照（API 只給 index）。
- 建立 GitHub repo 並加入 workflow（見上）；驗證首次自動 commit 與 Pages 後停用 Muse 排程。

## 隱私
- 檔案零個人資料；fixture 帳號名為假名；`fetch` 存檔前即剝除 `account`，快照／`data.json`／`data.js` 均不含帳號名，可提交公開 repo。
