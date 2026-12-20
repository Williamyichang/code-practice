# SlideRestore 0.7

用一份圖片式 PPTX 建立可重複使用的簡報。第一回校對，之後只換資料，沿用已確認的文字框、圖形、字型和圖表位置。

**下載程式**　在 GitHub 選擇本目錄的 SlideRestore_v07.zip。若已解壓縮並看見 Start_Windows.bat，可直接啟動。

**快速體驗**　下載完整程式 ZIP，全部解壓縮。Windows 先安裝 Python 3.9 以上，雙擊 Start_Windows.bat。選「先試範例」→「試換下一週的資料」→「套用 4 個變更」→「匯出」。範例是已人工校對的虛構閱讀紀錄，可直接操作，無需 OCR。

![操作圖解](SlideRestore_Guide.png)

## 首頁先選模式

- **半自動（預設）**　選檔後先校對。可修改字型、確認文字、框選圖表、換上 Excel 原始資料，再按「匯出」。
- **全自動**　選檔或拖入圖片式 PPTX 後，逐頁辨識支援的圖片並發出一次下載。若瀏覽器攔截，按「下載完整 ZIP」。解壓後直接開啟 `editable.pptx`，給 Agent 用 `template.json` 或 `template.md`。保存整份 ZIP，之後可從「開啟模板 ZIP」換入新資料。所有 ZIP 會直接進入編輯，避免重複轉換。
- 結果頁可點選核對項目跳到對應物件。更正後重新匯出，先前的下載不會改變。「切換模式」會回到首頁，未儲存的校對請先匯出。全自動 ZIP 含原始簡報、備註及隱藏內容，對外分享前務必檢查。
- 全自動仍需本機 OCR。沒辨識到可編輯的文字或圖表且沒有可沿用的原生內容時，會保留原稿、提示手動校對，不會下載空白結果。核對清單 `review.json` 提醒低信心、超寬文字、估讀或待補的圖表，無法保證列出所有漏字。內建範例會使用預先校對的內容。
- 自動圖表偵測限淺底、清晰等距水平格線、線性刻度、等距標記點的單條彩色折線。通過上、中、下刻度校驗才產生原生圖表。未能校準時保留裁圖，辨識不到的圖形可能仍在底圖。未能確認橫軸時使用序號。請核對單位及數值，有原始資料時優先使用原表。

## 第一次用自己的簡報

1. 選半自動後拖入 PPTX。每張覆蓋頁面 70% 以上的圖片會嘗試文字辨識及純色矩形偵測。圖中沒有原始字型資訊，程式會依大小分級。小圖可在「進階校對」的「文字辨識與色塊」個別處理。
2. 點文字改字。切換「進階校對」左右對照原圖和可編輯預覽。可統一字級、移動物件或框選漏字。照片請先用「拆出圖片」拖曳選取範圍。
3. 按「框選圖表」，拖曳一個完整圖表，包含刻度和分類。原始表格優先，第一欄放分類，第一列為欄名。可貼 Excel、選折線或直條、設定單位與縱軸。也可先保留圖片，之後從「換入新資料」挑該圖表。若先填表格，請檢查舊的估讀刻度、推估勾選和單位。
4. 若只有圖，程式嘗試找出水平等距格線、左側上下刻度及單條彩色折線的點。淺色底、線性座標、等距資料點才適用。橫軸使用序號，請先修改成正確分類。刻度不明請手動設定，無法校準就保留圖片。估讀有誤差，輸出前請核對，在簡報中註明推估。多線圖、對數軸或不等距時間資料請使用原始數據並核對圖型。
5. 按「匯出」下載 PPTX，**另存 Agent 資料包 ZIP 當作下次的模板**。檔案留在本機。ZIP 內含原始檔、備註、圖片、隱藏內容及可能的歷史文字，對外分享前請檢查。

## 第二次換資料

重新開啟 Agent ZIP，不需再跑 OCR。按「換入新資料」，選檔、貼上或拖入資料。檢查右側替換清單，再按「套用」。要更新多個資料來源，可分批操作，最後匯出新版 PPTX 和 ZIP。

| 來源 | 如何套用 |
|---|---|
| Excel .xlsx、CSV、TSV | 選工作表，第一列為欄名。數值表可選圖表。文字表使用「原文字、替換文字」兩欄，內容相符時自動配對，重複或不符時手動選擇。只讀可見工作表的儲存值，公式須先在 Excel 計算。日期建議轉為文字。 |
| Word .docx、PDF | 選段落、表格或頁面，逐行指定文字框。PDF 需 pypdf，Windows 可另執行 Enable_PDF.bat 連網安裝，其他系統使用 python3 -m pip install pypdf。掃描頁請另存圖片。 |
| JSON、Markdown | 可貼上物件陣列、平面欄位、Markdown 表格或本程式模板。原 ZIP 與模板 ID 必須成對。 |
| PNG、JPEG、WebP、BMP | 先建立圖片物件，再選新照片。置中裁切填滿舊框。也可先辨識圖片內文字。 |
| 直接貼上 | 按「預覽貼上的資料」。單行選文字框，多行可指定不同文字框。 |

更換數據保留版面。超出原軸範圍時會提示先調整，數列數量請在圖表編輯器修改。合計和平均等獨立文字需同步更新。資料檔上限 25 MB，純文字上限 8 MB。批次更新可逐圖復原。

## 交給 Agent

按「匯出」→「複製 Markdown」，連同新資料貼給 Agent。也可下載 JSON。這些檔案保留版面、欄位 ID 和舊數值，沒有圖片本體。只需更新文字和數據時，讓 Agent 回傳精簡 JSON，在相同 ZIP 用「換入新資料」載入。完整重建需要原 ZIP。詳見 [AGENT.md](AGENT.md)。

範例包含 examples/Reading.pptx、已校對的 Reading_editable.pptx、Reading_agent.zip、template.md，以及第二週 Week2.xlsx、Week2.json。Excel 有「圖表」和「文字」兩張工作表，請依序套用。若想一次完成，直接載入 Week2.json。

~~~bash
python3 rebuild.py examples/Reading_agent.zip --check --verify
python3 rebuild.py examples/Reading_agent.zip week2.pptx --data examples/Week2.json
~~~

第一行檢查原包，第二行更新資料，輸出請使用新檔名。Windows 可將 python3 改為 py -3 -X utf8。

## 在 Windows 10 或 11 上執行

1. 在 ZIP 按右鍵，選「全部解壓縮」。打開 SlideRestore 資料夾，保留所有子目錄。程式需要 Python 3.9 以上，一般轉換無須安裝 Python 套件，PDF 讀取另需 pypdf。若缺少 Python，請從 [Python 官方下載頁](https://www.python.org/downloads/windows/) 安裝 Python 3，並確認命令提示字元中可執行 py 或 python。
2. 雙擊 Start_Windows.bat。瀏覽器會開啟本機介面，請在使用期間保留命令提示字元視窗。若未自動開啟，將視窗中的 127.0.0.1 網址貼到 Edge 或 Chrome。按 Ctrl+C 可結束服務。
3. 第一次可直接點「先試範例」，確認字型為 Microsoft JhengHei（微軟正黑體），試改一行再匯出。這個步驟不需要安裝 OCR。
4. 若要辨識自己的中英文簡報，請依 [Tesseract 安裝說明](https://tesseract-ocr.github.io/tessdoc/Installation.html#windows) 安裝 Windows 版 Tesseract 5，包含 Traditional Chinese（chi_tra）及 English（eng）語言包。結束舊程式後，雙擊 Check_Windows.bat 確認顯示「Tesseract 繁中與英文」，再啟動程式。繁中語言包不隨本工具附送。

### Windows 操作與排查

- Windows 瀏覽器預設使用 Microsoft JhengHei。若要和 Mac 共享簡報，請在兩端安裝同一字型，例如 Noto Sans CJK TC，並在右側輸入該名稱、按「只換字型」。簡報不內嵌字型。
- Check_Windows.bat 會顯示 Python、OCR 及可用語言，並檢查範例與程式。基本檢查通過仍可能是手動模式，是否能辨識繁中請看 OCR 那一行。
- 程式會檢查 Program Files 和 LocalAppData 下的 Tesseract-OCR 及 PATH。若找不到，在 app.py 同層建立 UTF-8 純文字檔 tesseract-path.txt，只寫一行完整路徑，例如 `C:\Program Files\Tesseract-OCR\tesseract.exe`。也可設定 SLIDERESTORE_TESSERACT 環境變數。
- 若已經有 Tesseract 但缺少語言包，也可在 app.py 同層建立 tessdata 子資料夾，放入官方提供的 [chi_tra.traineddata](https://github.com/tesseract-ocr/tessdata_fast/blob/main/chi_tra.traineddata) 和 [eng.traineddata](https://github.com/tesseract-ocr/tessdata_fast/blob/main/eng.traineddata) 原始檔。只要此資料夾含有任何 traineddata，程式就會優先使用這個資料夾，請放齊需要的語言。
- 若公司環境限制批次檔，請依公司規範執行。允許 Python 時可在此目錄用命令提示字元執行 `py -3 -X utf8 app.py`。
- 自動辨識結果需要人工校對。範例輸出檔沿用 Noto Sans CJK TC。在 Windows 可從內建原圖重新載入校對資料，依本機字型匯出。
- 驗證範圍為 Linux 上的單元測試、英文 OCR 及本機瀏覽器的匯出。Windows 批次檔、繁中 OCR 及 Windows PowerPoint 實機呈現尚待驗證。

## 在 Mac 上執行

解壓縮整個資料夾。確認有 Python 3.9 或更新版，雙擊 Start.command。若系統不允許雙擊，請開啟「終端機」，輸入 `cd ` 後把解壓縮的資料夾拖入並按 Return，再執行下列指令。

```bash
python3 app.py
```

新版用 Python 標準函式庫與本機瀏覽器，請直接執行 app.py。無須安裝舊版的 Streamlit 或 OpenCV。啟動後請保留終端機視窗，結束按 Ctrl+C。若未自動開啟瀏覽器，可複製終端機內的 127.0.0.1 網址。不要直接雙擊 index.html。

## 處理自己的簡報

1. 開啟原始圖片式 PPTX。若用舊版輸出當來源，圖片中的部分文字已被抹去，故請優先用轉換前的原檔。程式保留既有原生物件，字型設定只影響新重建的文字。多圖頁一次顯示一張圖。
2. 選擇 OCR 引擎。Mac 可使用 Apple Vision（設計供 macOS 13 以上，需 Swift 及命令列開發工具），如無法啟動可選 Tesseract。安裝 Tesseract 和繁中語言包後重新啟動。沒有 OCR 仍可手動框選。
   - macOS 若有 Homebrew，執行 `brew install tesseract tesseract-lang`。如需 Apple 開發工具可用 `xcode-select --install`。
   - Ubuntu 可執行 `sudo apt install python3 tesseract-ocr tesseract-ocr-chi-tra`。
3. 點「辨識本圖」或「批次辨識」。批次只處理面積至少佔整頁 70% 且未新增物件的圖片。辨識後會自動分級。請逐行校對，尤其是數據、單位、英文縮寫和標示待核的低信心文字。誤判可移除，漏字可用「文字」在原圖框住一行再輸入正確內容。
4. 在「統一字型與字級」選擇字型和作用範圍。「只換字型」保留原字級和粗體。「套用分級」依文字角色套用固定大小與粗體，自訂文字保留字級。標題 28、小標 17、內文 17、流程 14、重點數值 35、註解 10 pt 是本案例預設，可調整。自動分類可能有誤，點文字可改類別。個別修改字級或字距即轉為自訂。
5. 超寬會提示，請先校對錯字與空格，可擴大文字框或統一調整該類字級。「依框寬調整字級」只調整選中行，會改為自訂。拖移改變文字位置，原字清除區域維持在原位置。「更新清除範圍」才會重新定位。底色不準時可改底圖填色與外擴像素。
6. 文字校好後再偵測純色矩形。也可手動畫矩形、橢圓，或用「拆出圖片」剪出可移動的圖片。匯出前查看底圖，確認沒有殘字、色塊或誤刪。復原只作用於當前圖片，整批套用後各圖可分別復原。
7. 匯出後使用 PowerPoint 檢查實際字型與位置。關閉或重整網頁會失去當次修改，請先匯出。

## 範圍與資料

- 輸入為一般未加密 PPTX，最多 150 MB，解壓後至多 600 MB。讀取投影片直接嵌入的 PNG、JPEG、BMP、WebP 圖片及一般圖片背景。群組、旋轉、特殊效果、非矩形遮罩、母片背景、向量圖和外部連結圖可能只保留原樣。大圖視需要縮至最長邊 5200 px 且不超過 1200 萬像素。
- 依字跡高度、位置和內容估算文字層級，非字型檔辨識。無法保證還原原字型或每個換行。預覽不等同 PowerPoint，需實際校對。可框選並提供數據，或在全自動模式用符合條件的折線圖，重建含試算表的原生圖表。線條、箭頭及複雜背景仍可留在底圖。清除採周邊主色填補，適合純色底，照片與漸層會有色差。
- 程式只在 127.0.0.1 上執行，使用單一瀏覽器分頁，不需雲端 API。僅開啟可信任的簡報。原簡報未刪除的媒體、備註和外部連結可能保留在匯出檔，請勿用來遮蔽機密。
- 執行 `python3 -m unittest discover -s tests` 檢查範例的字型、字級、物件和檔案結構。
- 另可用 Node.js 18 以上執行 `node --test tests/test_modes.cjs` 檢查模式切換、中文字級與圖表格線。一般使用者無須安裝 Node.js。
