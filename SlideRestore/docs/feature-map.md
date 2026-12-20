# 介面與測試

| 操作 | 程式與資料 | 驗收 |
|---|---|---|
| 開啟 PPTX | ui.js openDoc → app.py /open → engine.py inspect | tests/test_pptx.py 檢查原始投影片及原生物件 |
| 自動辨識 | guide.js autoConvert → ui.js recognize、rectangles → app.py /ocr | tests/test_windows.py 檢查語言、路徑、文字座標。未安裝時手動框選 |
| 文字校對 | ui.js select、sync，typography.js styleRow | 點標題後輸入框應顯示目前文字，修改後可復原 |
| 框選圖表 | charts.js editGraph、parseGrid → charts.py write_chart | tests/test_chart.py 檢查折線、直條、內嵌試算表與數值錯誤 |
| 匯出與重建 | ui.js saveFile → app.py /stage、/save、/package → engine.py export、agent_package.py package、inventory.py inventory、rebuild.py read_package | tests/test_agent.py 檢查重建、重複檔名與不符素材 |
| 換入新資料 | bind.js receive、mapCurrent → app.py /data → sources.py read_data | tests/test_sources.py 檢查工作表、表格、段落與不符欄位。失敗時不套用 |
| 影像估讀 | digitize.js locateCurve、startTrace → /axis → charts.js previewGraph | 用內建圖框核對 5 點，確認上限 60、下限 0。格線不足時應拒絕估讀 |
| 模板輸出 | ui.js saveFile → /template → bindings.py template_files → rebuild.py --data | tests/test_sources.py 比對新週數據、保留外框與字型，超軸時中止 |
| 首頁切換模式 | index.html 的 workflow → automatic.js describeRoute、startOver → ui.js openDoc | 半自動預設，切換後選檔或拖曳，模板 ZIP 不自動重跑 |
| 全自動 | guide.js autoConvert → automatic.js plotCandidates、autoCharts → digitize.js locateCurve、axisNumber | tests/test_modes.cjs 驗證格線、刻度不符及字級，辨識不足保留圖片 |
| 完整下載與核對 | automatic.js finishAutomatic → ui.js stageObjects → app.py /automatic → agent_package.py package | tests/test_automatic.py 檢查 PPTX、模板、清單與重新匯入。缺少可編輯內容時停在手動校對 |
