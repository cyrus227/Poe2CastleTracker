# PoE 2 Conquerors of Wraeclast Castle Tracker

每 30 分鐘自動抓取官方 endpoint 快照，累積易主事件與勢力趨勢，靜態頁顯示。
零第三方依賴（Python 3 stdlib）。快照與資料檔不含帳號名。

## 自動抓取（GitHub Actions）
`.github/workflows/snapshot.yml` 每 30 分鐘（UTC `7,37 * * * *`）執行
`python3 tracker.py fetch-and-build`，把新快照與 `data.json`／`data.js` commit 回 repo。
亦可在 Actions 分頁手動 `workflow_dispatch` 觸發。

## GitHub Pages
Settings → Pages → Source: Deploy from a branch → `main` / `(root)`。
之後每次 snapshot commit 會自動重新部署。
注意：GitHub Free 的 Pages 只支援公開 repo；private repo 需 Pro 以上方案，
且 Pages 網站本身仍是公開的。private repo + Free 則不開 Pages，
改以本機 clone/pull 後開啟 `index.html` 查看。
private repo 的 Actions 用量計入每月免費額度（Free 約 2,000 Linux 分鐘，
每 job 不足 1 分鐘以 1 分鐘計）；每 30 分鐘一次約 1,440 次/月，
留意其他 private repo 的 Actions 用量合計。

## 瀏覽
直接開 GitHub Pages 網址即可，頁面每 5 分鐘自動抓最新 `data.json`，不需本機程式。
本機查看：直接開啟 `index.html`（讀同資料夾 `data.js`）。
手動更新資料：`python3 tracker.py fetch-and-build`
測試：`python3 -m unittest discover -s tests`

詳細交接見 `AI_HANDOFF.md`。
