# 陶瓷基板 × 半導體應用陶瓷｜每日 12:00 技術新知 Android App

本專案包含「**雲端每日自動抓取與免費翻譯排程**」與「**Android App**」，每天台灣時間 **12:00** 自動更新陶瓷基板技術（AlN、Si3N4、Al2O3、AMB、DBC、DPC、LTCC／HTCC 等）與半導體應用陶瓷（SiC／功率半導體封裝、散熱、靜電吸盤 ESC 等）的最新**產業新聞**與**學術論文**。

## 核心特色
- **免費免 API Key**：
  - 產業新聞：透過 Google News RSS 追蹤中、英、日文最新報導
  - 學術論文：透過 OpenAlex 與 Crossref 免費 API 抓取近期研究論文，**自動附帶標準 DOI**
  - 英／日文自動翻譯：使用免費 Google 翻譯端點將英／日文翻成**繁體中文**，並搭配 `backend/glossary.json` 保護半導體專有縮寫（`AMB`、`DBC`、`AlN`、`Si3N4`、`SiC`、`ESC` 等）與台灣業界術語校正
- **原文連結與 DOI 必附於卡片下方**：
  - 學術論文顯示標準 `DOI` 編號，提供「**開啟 DOI 論文**」與「**複製 DOI**」按鈕
  - 產業新聞顯示原文網址，提供「**開啟原文新聞**」與「**複製連結**」按鈕
  - 翻譯文章皆可一鍵「**展開原文對照**」
- **雙重 12:00 自動更新**：
  - 雲端 GitHub Actions 每天台灣時間 11:50 開始抓取與翻譯，確保 12:00 準時發布最新 `feed.json`
  - Android App 內建 `WorkManager` 每日中午 12:00 自動背景同步並發送推播通知（手機重開機後自動續排）
- **免安裝 Android Studio 也能取得 APK**：內建 GitHub Actions 自動編譯 Debug APK，推上 GitHub 即可直接下載安裝到手機！

---

## 專案結構

```text
ceramic-semi-news/
├── .github/workflows/
│   ├── daily-update.yml     # 每日台灣時間 11:50~12:00 自動抓取翻譯並更新 docs/feed.json
│   └── build-apk.yml        # 自動編譯 Android APK（可於 Actions 下載安裝檔）
├── backend/
│   ├── fetch_and_translate.py  # 抓取新聞 & DOI 論文 + 免費繁中翻譯主腳本
│   ├── glossary.json           # 陶瓷／半導體專有名詞保護與術語校正表
│   └── requirements.txt
├── docs/
│   ├── feed.json            # 每日自動更新的資料檔（供 GitHub Pages 與 App 讀取）
│   └── index.html           # 附贈網頁預覽版，電腦瀏覽器也可直接閱讀
└── android-app/             # Kotlin + Jetpack Compose + Material 3 Android 專案
```

---

## 快速啟用步驟（約 5 分鐘完成）

### 第 1 步：建立 GitHub Repository 並上傳程式碼
1. 登入 GitHub，建立一個新的 **Public** Repository（例如命名為 `ceramic-semi-news`）。
2. 將本資料夾內的所有檔案上傳（Push 或直接上傳）到該 Repository。

### 第 2 步：啟用 GitHub Pages（提供 App 讀取 `feed.json`）
1. 進入 Repository 的 **Settings → Pages**。
2. 在 **Build and deployment → Source** 選擇 **Deploy from a branch**。
3. Branch 選擇 `main`，資料夾選擇 **`/docs`**，點選 **Save**。
4. 等待約 1～2 分鐘後，你的資料網址就會生效：
   - 網頁版預覽：`https://<你的GitHub帳號>.github.io/<你的Repo名稱>/`
   - App 讀取的 JSON 網址：`https://<你的GitHub帳號>.github.io/<你的Repo名稱>/feed.json`

### 第 3 步：手動觸發一次更新與編譯 APK
1. 進入 Repository 的 **Actions** 分頁。
2. 點選左側 **「每日 12:00 更新陶瓷基板與半導體陶瓷新知」** → 點擊 **Run workflow**，立刻測試抓取中／英／日新聞與 DOI 論文並翻譯寫入 `docs/feed.json`（之後每天 12:00 都會自動執行）。
   > 若遇到權限提示，請至 **Settings → Actions → General → Workflow permissions** 勾選 **Read and write permissions** 並儲存。
3. 點選左側 **「編譯 Android APK」** → 點擊 **Run workflow**，約 3～5 分鐘完成後，點進該次執行頁面最下方的 **Artifacts**，下載 `CeramicSemiNews-debug-apk` 解壓縮取得 `app-debug.apk`。

### 第 4 步：安裝到 Android 手機並設定來源網址
1. 將 `app-debug.apk` 傳到 Android 手機安裝（首次安裝外部 APK 需允許「安裝未知應用程式」）。
2. 開啟「**陶瓷半導體新知**」App，允許通知權限（供每日 12:00 更新提醒使用）。
3. 點擊右上角 **齒輪（設定）**，貼上第 2 步的 JSON 網址：
   ```text
   https://<你的GitHub帳號>.github.io/<你的Repo名稱>/feed.json
   ```
4. 點選 **「儲存並同步」**，完成！之後每天中午 12:00 手機就會自動抓取最新翻譯內容並提醒你。

---

## 自訂與進階擴充

- **新增追蹤關鍵字**：編輯 `backend/fetch_and_translate.py` 中的 `NEWS_QUERIES` 與 `PAPER_QUERIES`。
- **擴充專業名詞翻譯表**：編輯 `backend/glossary.json` 的 `protected_acronyms`（不翻譯的縮寫）與 `post_replacements`（繁中術語校正）。
- **寫死預設網址免手動輸入**：編輯 `android-app/app/src/main/java/com/ceramicsemi/news/data/FeedRepository.kt` 裡的 `DEFAULT_FEED_URL`，填入你的 GitHub Pages `feed.json` 網址後重新編譯即可。
- **本機使用 Android Studio 開發**：直接用 Android Studio 開啟 `android-app/` 資料夾即可編譯、預覽 Compose UI 或部署至實機／模擬器。
