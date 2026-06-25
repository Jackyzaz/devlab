---
name: pr-review
description:
  Review a GitHub Pull Request from a given URL or PR number, analyze the diff based on professional 
  software engineering practices, format the review in Thai with 5 specific sections (including Suggested Changes 
  as Markdown diff blocks), and post it back to the GitHub PR.
---

# PR Review Skill

This skill guides the agent in conducting a comprehensive and professional code review for a GitHub Pull Request and posting the results directly back to GitHub.

## Workflow

### 1. Extract Target Repository and PR Number
- Parse the input provided by the user (usually a GitHub PR URL or PR number).
  - *Example URL*: `https://github.com/r202-coe-psu/dhara-mageai-pipeline/pull/10`
  - *Extracted Repo*: `r202-coe-psu/dhara-mageai-pipeline`
  - *Extracted PR Number*: `10`
- If only a PR number is provided, assume the repository is the current workspace's Git repository.

### 2. Fetch the Diff
- Run the GitHub CLI command to get the diff content of the target PR:
  ```bash
  gh pr diff <PR_NUMBER> --repo <OWNER/REPO>
  ```
- If the command fails, check if the GitHub CLI is logged in or if the repository is private and requires permission.

### 3. Conduct In-Depth Analysis
Evaluate the code changes against these pillars:
- **Correctness**: Ensure the code achieves its stated goals and does not introduce bugs or logical errors.
- **Maintainability & Cleanliness**: Evaluate code structure, DRY principles, naming conventions, and readability.
- **Efficiency**: Look for resource leaks, performance bottlenecks (e.g., N+1 queries, heavy loops, redundant object creation).
- **Security & Validation**: Ensure no hardcoded secrets exist and verify inputs are sanitized.
- **Edge Cases & Error Handling**: Look for proper error handling, resource cleanup, and protection against crash cases (e.g., null pointers, invalid IDs).
- **Testability**: Ensure modified sections can be easily covered by unit tests.

### 4. Format the Feedback (in Thai)
The response must be structured into the following 5 sections in Thai, using technical English terms where appropriate, and must explicitly mention the AI model used for the review at the end of the feedback.

```markdown
### 1. 🔍 Overview & Architecture
- สรุปสั้นๆ ว่าโค้ดนี้ทำอะไร และภาพรวมของดีไซน์/สถาปัตยกรรมดีหรือยัง มีจุดไหนที่ขัดกับ Best Practices ไหม

### 2. ⚡ Performance & Efficiency
- ตรวจสอบความเร็ว, การใช้หน่วยความจำ, Big-O, Race Conditions หรือจุดที่มีแนวโน้มจะเกิดคอขวด (เช่น N+1 query, เผลอสร้าง Object ซ้ำๆ ใน Loop)

### 3. 🛡️ Security & Edge Cases
- ตรวจสอบช่องโหว่ความปลอดภัย (เช่น Injection, Hardcoded Secrets, Missing Validation) 
- ตรวจสอบ Edge Cases เช่น Error Handling, Null/Undefined Pointer, และการจัดการหน่วยความจำ/ทรัพยากร

### 4. 🧹 Code Cleanliness & Maintainability
- ประเมินความอ่านง่าย (Readability), การตั้งชื่อตัวแปร/ฟังก์ชัน, และการทำซ้ำของโค้ด (DRY Principle)

### 5. 💡 Suggested Changes
- สำหรับแต่ละจุดที่ต้องการให้แก้ไข ให้ระบุ **ระดับความรุนแรง (Severity Level)** (เช่น 🔴 Critical, 🟠 High, 🟡 Medium, 🔵 Low, ⚪ Nitpick)
- ให้ระบุ **ประเภทของผลกระทบ (Impact Tag)** กำกับไว้ด้วย (เช่น `[Performance]`, `[Bug]`, `[Security]`, `[Cleanliness]`, `[Best Practice]`)
- ระบุไฟล์และบรรทัด (ถ้ามี) พร้อมให้โค้ดที่แก้ไขแล้วในรูปแบบ Markdown GitHub Diff Block (```diff ... ```) เพื่อให้ก๊อปปี้ไปกดอัปเดตได้ง่าย

---
_🤖 รีวิวนี้สร้างขึ้นโดยอัตโนมัติด้วย AI Model: [ระบุชื่อรุ่นของ AI เช่น Gemini 3.5 Flash หรือ Gemini 1.5 Pro]_
```

### 5. Post the Comment to GitHub
To avoid shell escaping errors and terminal hanging, post the review using a file-based approach:
1. Write the compiled markdown review comments to a temporary file (e.g., inside the agent's scratch directory).
2. Execute the following command to submit the review comments:
   ```bash
   gh pr comment <PR_NUMBER> --body-file <PATH_TO_TEMP_FILE> --repo <OWNER/REPO>
   ```
3. Return the generated comment URL to the user to confirm success.
