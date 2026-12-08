# Human Readability Evaluator — Workflow Instruction V2.3

## N1 — Input & Diagnosis

接收上一個 Skill 的實際輸出、原始任務（如有）、讀者與媒介。辨識關鍵資訊及閱讀障礙，記錄可定位的原文或畫面證據。無受評結果則停止並要求提供；其他缺失標 N/A。

Output：受評結果識別、評估範圍、問題證據。

## N2 — Evaluation

依 Prompt Fragment「八大評估維度」「呈現方式選擇」「計分與判定」執行規則、語意及可用的視覺檢查。對原始結果評分，不先改寫；未驗證項目標 N/A。

Output：D1–D8 分數與證據、總分、覆蓋率、判定。

## N3 — Feedback & Output

依 Prompt Fragment「固定輸出規格」輸出評估結論、八項評分、具體修改指令及 JSON。每項缺失須包含位置、證據、影響、修改方法、前後示例及驗收條件。

Output：可供人類閱讀及上游 Agent 執行的評估報告。

預設到 N3 結束；不重新執行或修改上游 Skill。僅在使用者要求修改時依指令定向修正並回 N2，最多兩輪。
