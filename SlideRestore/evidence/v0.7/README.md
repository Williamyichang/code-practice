# SlideRestore 0.7 測試證據

2026-12-20 · [程式版本 bfef46f](https://github.com/Williamyichang/code-practice/commit/bfef46f0c585b9f46ca8051a691bab223788d035) · [程式 ZIP](../../SlideRestore_v07.zip)

[下載離線教學 HTML](../../tutorial/SlideRestore_Evidence.html) · [下載繁中字幕影片 MP4](../../tutorial/SlideRestore_Demo.mp4)（1 分 50 秒）

請在 GitHub 選擇 Download raw file，下載後以瀏覽器開啟 HTML。影片、圖解、練習檔與實測紀錄均已嵌入。教學使用單頁閱讀週報，示範全自動下載、修正錯字、重開模板及套用 Excel。下方則記錄兩頁測試。

兩頁的虛構閱讀週報原本每頁只有一張圖片。全自動模式產生 17 個文字框、4 個圖形與 1 張原生折線圖。兩張底圖仍保留。重開模板及離線重建後的 PPTX 與介面直接匯出的檔案完全一致。**文字仍須核對**，下面列出實際誤字和漏字。

[原始圖片式簡報](Two.pptx) · [全自動輸出](Two_editable.pptx) · [完整模板 ZIP](Two.zip) · [半自動換入 Excel 後的成品](NewWeek.pptx)

## 測試與結果

| 驗證範圍 | 實際結果 | 證據 |
|---|---|---|
| 程式 | Python 35 項與 JavaScript 5 項通過，7 個 JS 檔通過語法檢查 | [逐項結果](tests.log) |
| 全自動 | 兩頁一般匯入、共 22 個新物件。選檔後觸發一次 ZIP 下載，另按「只下載 PPTX」取得相同成品 | [瀏覽器紀錄](ui.log) |
| 模板重用 | JSON 內容與 MD 的 JSON 區塊一致。ZIP 保留原稿，兩頁重建與輸出逐位元組相同 | [驗證結果](verify.log) · [SHA-256](SHA256SUMS.txt) |
| 半自動 | 已校對的內建範例載入 Week2.xlsx，先替換圖表，再替換 3 個文字欄位。175 改成 200 分鐘 | [操作紀錄](ui.log) |
| 辨識品質 | 中文頁 11 個參考文字框中，6 個逐字相符、3 個有差異、2 個漏辨。依整個文字框比對，含標點與空格，排除圖表內刻度與標籤 | [單頁紀錄](single-page.log) |
| 缺少 OCR | 測試圖片無可用文字或圖表，未下載未轉換的成品，仍可使用手動框選 | [未安裝 OCR 的操作紀錄](no-ocr.log) |

### 首頁與全自動結果

| 選擇模式 | 兩頁處理結果 |
|---|---|
| ![選擇全自動](06-auto.png) | ![全自動核對清單](11-multi.png) |

圖片中的「週一至週五合計」被辨識為「週一至週五合$」。核對清單有標出這一行，但不能偵測全部漏字。例如頁首 READING JOURNAL 及右下角「記錄心得」仍在底圖上，沒有可編輯文字框。數值「175 分鐘」已恢復為 35 pt。

| 低信心項目跳轉 | 缺少 OCR 時的提示 |
|---|---|
| ![選取誤字並比對原圖](08-jump.png) | ![需要手動校對](14-noocr.png) |

範例折線的已知數值為 20、35、30、50、40。程式估讀為 19.79、34.68、29.79、49.79、39.79，最大絕對誤差為 0.32 分鐘。橫軸仍使用序號。此結果限該圖，使用其他圖表前需核對刻度、分類及單位。

### 半自動校對

| 預設模式 | 匯入後先停在編輯頁 |
|---|---|
| ![預設半自動](13-start.png) | ![單頁手動校對](10-manual.png) |

## 重跑方式

在儲存庫的 SlideRestore 目錄執行下列命令。第三個命令會讀取本目錄的範例與程式 ZIP，需保留儲存庫內的檔案結構。它會呼叫儲存庫中的重建程式，無須 OCR、Office 或網路。

```sh
python3 -m unittest discover -s tests -v
node --test tests/test_modes.cjs
python3 evidence/v0.7/verify.py
```

手動重現時，請用 [Two.pptx](Two.pptx) 測試一般匯入。選擇「全自動」並開檔，檢查 ZIP 中的 editable.pptx、review.json、template.json 和 template.md。再用「開啟模板 ZIP」載入下載包，匯出 PPTX 比對。半自動則用「先試範例」和程式隨附的 [Week2.xlsx](../../examples/Week2.xlsx)，依序套用「圖表」及「文字」。

測試環境為 Linux、Qt WebEngine 5.15.2、Tesseract 5.5.0，使用繁中與英文語言包。腳本在本機瀏覽器操作實際介面，直接指定檔案和工作表，並保存下載內容。系統選檔與另存視窗、Windows 實機、PowerPoint 桌面編輯、新手三秒上手及其他 AI 的重建能力尚未實測。不同 OCR 引擎和字型可能產生不同結果。
