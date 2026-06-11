# 🤖 Gemini PR Code Reviewer

เครื่องมือรีวิวโค้ดโดยใช้ **Gemini** (เริ่มต้นใช้งานโมเดล `gemini-2.5-flash` ที่รวดเร็วและคุ้มค่า) ซึ่งถูกออกแบบมาให้เป็นเครื่องมือแบบ **CLI** ที่สามารถทำงานได้ทั้งบนเครื่องคอมพิวเตอร์ของคุณ (Local) และทำหน้าที่แบบอัตโนมัติบน GitHub Actions ทุกครั้งที่เปิด Pull Request (PR)

---

## 🛠️ โครงสร้างไฟล์ในระบบ

- [gemini_review.py](file:///home/jk/devlab/gemini_review.py) - สคริปต์ Python CLI หลักสำหรับการรีวิวและโพสต์คอมเมนต์บน PR (รองรับ API Key ผ่าน `.env`)
- [.github/workflows/gemini-code-review.yml](file:///home/jk/devlab/.github/workflows/gemini-code-review.yml) - ไฟล์กำหนดการทำงานแบบอัตโนมัติบน GitHub Actions

---

## 💻 วิธีการรันบนเครื่องตนเอง (Local CLI)

คุณสามารถใช้สคริปต์นี้เพื่อดึงโค้ดใน PR บน GitHub มารีวิว และเลือกที่จะแสดงผลเฉพาะบนหน้าจอ หรือโพสต์ผลลัพธ์ลงในคอมเมนต์ของ PR นั้นๆ ได้ทันที:

### 1. ติดตั้ง Dependencies และล็อกอิน GitHub CLI (ทำครั้งแรกครั้งเดียว)
* ติดตั้งโมดูล Python:
  ```bash
  pip install -r requirements.txt
  ```
* ตรวจสอบว่าคุณมี [GitHub CLI (gh)](https://cli.github.com/) และผ่านการยืนยันตัวตนเรียบร้อยแล้ว:
  ```bash
  gh auth login
  ```

### 2. ตั้งค่า API Key ด้วย `.env`
นำ API Key จาก [Google AI Studio](https://aistudio.google.com/) มาใส่ไว้ที่ไฟล์ `.env` ที่โฟลเดอร์โครงการ:
```env
GEMINI_API_KEY="คีย์_ของคุณ_ตรงนี้"
```

### 3. คำสั่งใช้งาน CLI
* **รีวิว PR จากสาขาปัจจุบัน (กรณีรันในโฟลเดอร์โครงการนั้นๆ):**
  ```bash
  python gemini_review.py
  ```
* **รีวิว PR ที่ระบุหมายเลขเจาะจง (กรณีรันในโฟลเดอร์โครงการนั้นๆ):**
  ```bash
  python gemini_review.py --pr 12
  ```
* **รีวิว PR ของคลังข้อมูลใดก็ได้บน GitHub (รันจากโฟลเดอร์ไหนก็ได้):**
  ```bash
  python gemini_review.py --repo google/guava --pr 123
  ```
* **รีวิวและโพสต์คอมเมนต์ตอบกลับไปยัง PR ของคลังข้อมูลนั้นๆ ทันที:**
  ```bash
  python gemini_review.py --repo google/guava --pr 123 --post
  ```
* **ระบุรุ่นของ Gemini ที่ต้องการความละเอียดเพิ่มขึ้น:**
  ```bash
  python gemini_review.py --repo google/guava --pr 123 --model gemini-2.5-pro
  ```

---

## 🚀 วิธีเปิดใช้งานแบบอัตโนมัติบน GitHub (Auto PR Review)

ระบบจะวิเคราะห์ความเปลี่ยนแปลงและแสดงความเห็นบน PR อัตโนมัติทุกครั้งเมื่อมีการแก้ไขรหัส

### 1. ตั้งค่า Secrets ใน GitHub
1. ไปที่ GitHub Repository ของคุณ -> **Settings** -> **Secrets and variables** -> **Actions**
2. คลิก **New repository secret**
3. ตั้งชื่อว่า `GEMINI_API_KEY` และใส่ API Key จาก Google AI Studio ลงไปแล้วบันทึก
*(หมายเหตุ: ระบบ CI บน GitHub ไม่จำเป็นต้องใช้ไฟล์ `.env` เนื่องจากสคริปต์จะอ่านรหัสจาก GitHub Secret ที่ส่งเข้ามาทางตัวแปรสภาพแวดล้อมได้โดยตรง)*

### 2. ตั้งค่า Permissions
สิทธิ์ในการอนุญาตให้เขียนคอมเมนต์บน PR ถูกระบุไว้ในไฟล์ [gemini-code-review.yml](file:///home/jk/devlab/.github/workflows/gemini-code-review.yml) แล้ว แต่หากเกิดข้อผิดพลาดในการเขียนคอมเมนต์ ให้ตั้งค่าเพิ่มเติมที่:
1. ไปที่ repository **Settings** -> **Actions** -> **General**
2. ภายใต้หัวข้อ **Workflow permissions** เลือกตัวเลือก **Read and write permissions** แล้วคลิก **Save**
