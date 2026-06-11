#!/usr/bin/env python3
import os
import sys
import subprocess
import argparse
import json

# โหลด python-dotenv สำหรับอ่านไฟล์ .env ในเครื่อง Local
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from google import genai
from google.genai import types

def run_command(command, stdin_input=None):
    try:
        result = subprocess.run(
            command,
            input=stdin_input,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=True,
            check=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running command '{command}':\n{e.stderr.strip()}", file=sys.stderr)
        sys.exit(1)

def check_gh_installed():
    try:
        subprocess.run("gh --version", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ Error: ไม่พบ GitHub CLI (gh) บนเครื่องนี้ กรุณาติดตั้งและล็อกอินก่อนใช้งาน", file=sys.stderr)
        print("วิธีติดตั้ง: https://cli.github.com/", file=sys.stderr)
        sys.exit(1)

def get_auto_pr_number(repo_flag=""):
    # ตรวจจับหมายเลข PR จากสาขาปัจจุบันโดยใช้ gh CLI
    try:
        output = run_command(f"gh pr view{repo_flag} --json number")
        data = json.loads(output)
        return data.get("number")
    except Exception:
        return None

def main():
    parser = argparse.ArgumentParser(
        description="🤖 Gemini PR & Code Reviewer - สั่งให้ Gemini รีวิว Pull Request หรือการเปลี่ยนแปลงในเครื่อง"
    )
    parser.add_argument(
        "--repo", "-r",
        type=str,
        help="ชื่อ Repository บน GitHub ที่ต้องการรีวิว ในรูปแบบ 'owner/repo' (เช่น google/guava) หากละเว้นจะสืบค้นจากโฟลเดอร์ปัจจุบันอัตโนมัติ"
    )
    parser.add_argument(
        "--pr", "-p",
        type=int,
        help="หมายเลข Pull Request (PR) ที่ต้องการรีวิว (หากละเว้นจะตรวจจับจากสาขาปัจจุบันอัตโนมัติ)"
    )
    parser.add_argument(
        "--local", "-l",
        action="store_true",
        help="รีวิวการเปลี่ยนแปลงในเครื่อง (Local Changes) ทั้งแบบ Staged และ Unstaged แทนที่จะรีวิว PR"
    )
    parser.add_argument(
        "--post",
        action="store_true",
        help="โพสต์หรืออัปเดตผลลัพธ์การรีวิวลงใน PR บน GitHub (เฉพาะกรณีรีวิว PR เท่านั้น)"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default="gemini-2.5-flash",
        help="ระบุโมเดล Gemini ที่จะใช้งาน (ค่าเริ่มต้น: gemini-2.5-flash)"
    )
    parser.add_argument(
        "--file", "-f",
        type=str,
        help="รีวิวจากไฟล์ diff ที่บันทึกไว้แทนการดึงจาก GitHub/Git"
    )
    
    args = parser.parse_args()

    # ตั้งค่าตัวแปรสำคัญ
    repo_flag = f" --repo {args.repo}" if args.repo else ""
    repo_api_path = f"repos/{args.repo}" if args.repo else "repos/:owner/:repo"
    
    diff_content = ""
    review_target_info = ""
    is_pr_mode = False
    pr_number = None

    # 1. โหมดอ่านจากไฟล์ diff ตรงๆ
    if args.file:
        if not os.path.exists(args.file):
            print(f"❌ Error: ไม่พบไฟล์ '{args.file}'", file=sys.stderr)
            sys.exit(1)
        with open(args.file, "r", encoding="utf-8") as f:
            diff_content = f.read()
        review_target_info = f"ไฟล์ Diff ({args.file})"
        print(f"📄 โหลดข้อมูล Diff จากไฟล์ '{args.file}' เรียบร้อยแล้ว")

    # 2. โหมดดึงการแก้ไขภายในเครื่อง (Local Changes)
    elif args.local:
        # ตรวจสอบว่าเป็น Git Repository หรือไม่
        try:
            subprocess.run("git rev-parse --is-inside-work-tree", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            print("❌ Error: โฟลเดอร์ปัจจุบันไม่ใช่ Git Repository ไม่สามารถดึง Local Changes ได้", file=sys.stderr)
            sys.exit(1)
            
        print("🔍 กำลังดึงข้อมูลการเปลี่ยนแปลงภายในเครื่อง (Local Changes)...")
        staged_diff = run_command("git diff --staged")
        unstaged_diff = run_command("git diff")
        
        diff_parts = []
        if staged_diff:
            diff_parts.append(staged_diff)
        if unstaged_diff:
            diff_parts.append(unstaged_diff)
            
        diff_content = "\n".join(diff_parts)
        review_target_info = "Local Changes (Staged & Unstaged)"
        
        if not diff_content.strip():
            print("🤖 **Gemini**: ไม่พบการแก้ไขโค้ดใดๆ ในเครื่อง (ไม่มีการเปลี่ยนแปลงที่ Staged หรือ Unstaged)")
            return

    # 3. โหมดรีวิว GitHub PR (ค่าเริ่มต้น หรือเมื่อระบุ --pr)
    else:
        # ตรวจจับ PR Number
        pr_number = args.pr
        if not pr_number:
            print("🔍 ไม่ได้ระบุหมายเลข PR กำลังตรวจจับจากสาขาปัจจุบัน...")
            pr_number = get_auto_pr_number(repo_flag)
            
        if not pr_number:
            # หากตรวจจับ PR ไม่พบตามขั้นตอนใน SKILL.md ให้ Fallback เป็นการรีวิว Local Changes
            print("⚠️ ไม่สามารถตรวจพบหมายเลข PR ได้ จะสลับมารีวิวการเปลี่ยนแปลงภายในเครื่อง (Local Changes) อัตโนมัติ...")
            try:
                subprocess.run("git rev-parse --is-inside-work-tree", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                staged_diff = run_command("git diff --staged")
                unstaged_diff = run_command("git diff")
                
                diff_parts = []
                if staged_diff:
                    diff_parts.append(staged_diff)
                if unstaged_diff:
                    diff_parts.append(unstaged_diff)
                
                diff_content = "\n".join(diff_parts)
                review_target_info = "Local Changes (Fallback)"
                
                if not diff_content.strip():
                    print("❌ Error: ไม่สามารถดึงข้อมูลได้ (ไม่พบหมายเลข PR และไม่มีการเปลี่ยนแปลงในเครื่อง)", file=sys.stderr)
                    sys.exit(1)
            except subprocess.CalledProcessError:
                print("❌ Error: ไม่พบหมายเลข PR และโฟลเดอร์ปัจจุบันไม่ใช่ Git Repository", file=sys.stderr)
                sys.exit(1)
        else:
            # พบหมายเลข PR: รันรีวิว Remote PR
            check_gh_installed()
            is_pr_mode = True
            target_repo_name = args.repo if args.repo else "คลังข้อมูลปัจจุบัน"
            review_target_info = f"GitHub PR #{pr_number} ({target_repo_name})"
            print(f"📦 เริ่มต้นการดึงข้อมูลจาก GitHub PR #{pr_number}...")
            
            diff_content = run_command(f"gh pr diff {pr_number}{repo_flag}")
            if not diff_content:
                print(f"🤖 **Gemini**: ไม่พบการแก้ไขโค้ดใน PR #{pr_number} หรือไม่สามารถดึงข้อมูลได้")
                return

    # ตรวจสอบ API Key
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("❌ Error: ไม่พบ GEMINI_API_KEY ใน Environment Variables หรือในไฟล์ .env", file=sys.stderr)
        print("วิธีแก้ไขสำหรับเครื่อง Local:\n  1. สร้างไฟล์ .env ในโฟลเดอร์ที่รันสคริปต์นี้\n  2. เพิ่มค่า: GEMINI_API_KEY=\"your_key_here\"", file=sys.stderr)
        sys.exit(1)

    print(f"🧠 กำลังส่งโค้ดสำหรับ {review_target_info} ให้ Gemini ({args.model}) วิเคราะห์...")

    # ตั้งค่า System Instruction ภาษาไทยตามรูปแบบที่กำหนดและ SKILL.md
    system_instruction = (
        "คุณคือ Senior Software Engineer และ Code Reviewer ผู้เชี่ยวชาญ\n"
        "หน้าที่ของคุณคือรีวิวการแก้ไขโค้ด (Git Diff หรือดึงจาก PR/ไฟล์) ต่อไปนี้ "
        "โดยแยกประเด็นการรีวิวออกเป็นหัวข้อที่ชัดเจน และให้ข้อเสนอแนะในรูปแบบ \"Suggest Change\" (Diff block) "
        "ที่สามารถนำไปใช้ได้ทันที\n\n"
        "เกณฑ์การวิเคราะห์โค้ดประกอบด้วย:\n"
        "- Correctness: โค้ดทำงานได้ถูกต้อง ปราศจากบั๊กและจุดผิดพลาดเชิงตรรกะ\n"
        "- Maintainability: โค้ดคลีน มีสถาปัตยกรรม/โครงสร้างที่ดี เข้าใจง่าย และไม่มีส่วนใดเขียนซ้ำซ้อน (DRY)\n"
        "- Readability: มีความสอดคล้องในการตั้งชื่อตัวแปร ฟังก์ชัน และจัดฟอร์แมตตามมาตรฐาน\n"
        "- Efficiency: ไม่มีคอขวดด้านประสิทธิภาพหรือใช้ทรัพยากรฟุ่มเฟือย เช่น N+1 queries, nested loop ที่สร้าง object ใหม่โดยไม่จำเป็น\n"
        "- Security: ไม่มีช่องโหว่ความปลอดภัย ไม่มีรหัสผ่าน/คีย์หลุด (hardcoded secrets) และมี input validation ครบถ้วน\n"
        "- Edge Cases & Error Handling: รับมือกรณีพิเศษต่างๆ ได้สมบูรณ์ รวมถึง error handling ที่ดี ป้องกัน null pointer หรือ resource leak\n"
        "- Testability: โค้ดที่เพิ่มเข้ามาสามารถเขียนเทสรองรับได้ง่าย\n\n"
        "โครงสร้างการรีวิวที่ต้องการ:\n\n"
        "### 1. 🔍 Overview & Architecture\n"
        "- สรุปสั้นๆ ว่าโค้ดนี้ทำอะไร และภาพรวมของดีไซน์/สถาปัตยกรรมดีหรือยัง มีจุดไหนที่ขัดกับ Best Practices ไหม\n\n"
        "### 2. ⚡ Performance & Efficiency\n"
        "- ตรวจสอบความเร็ว, การใช้หน่วยความจำ, Big-O, Race Conditions หรือจุดที่มีแนวโน้มจะเกิดคอขวด (เช่น N+1 query, เผลอสร้าง Object ซ้ำๆ ใน Loop)\n\n"
        "### 3. 🛡️ Security & Edge Cases\n"
        "- ตรวจสอบช่องโหว่ความปลอดภัย (เช่น Injection, Hardcoded Secrets, Missing Validation)\n"
        "- ตรวจสอบ Edge Cases เช่น Error Handling, Null/Undefined Pointer, และการจัดการหน่วยความจำ/ทรัพยากร\n\n"
        "### 4. 🧹 Code Cleanliness & Maintainability\n"
        "- ประเมินความอ่านง่าย (Readability), การตั้งชื่อตัวแปร/ฟังก์ชัน, และการทำซ้ำของโค้ด (DRY Principle)\n\n"
        "### 5. 💡 Suggested Changes\n"
        "- สำหรับจุดที่ต้องการให้แก้ไข ให้ระบุไฟล์และบรรทัด (ถ้ามี) พร้อมให้โค้ดที่แก้ไขแล้วในรูปแบบ Markdown GitHub Diff Block (```diff ... ```) เพื่อให้ก๊อปปี้ไปกดอัปเดตได้ง่าย"
    )

    # ตัดขนาดข้อมูลเพื่อความรวดเร็วและป้องกันโทเคนล้น
    if len(diff_content) > 150000:
        diff_content = diff_content[:150000] + "\n\n... [ข้อมูล Diff ถูกตัดเนื่องจากมีขนาดใหญ่เกินไป] ..."

    prompt = f"กรุณารีวิวการเปลี่ยนแปลงของ {review_target_info} ต่อไปนี้:\n\n```diff\n{diff_content}\n```"

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=args.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.2,
            )
        )
        
        review_text = response.text
        
        # แสดงผลบน Terminal
        print("\n" + "="*50)
        print(f"## 🤖 Gemini Code Review Result ({args.model})")
        print("="*50)
        print(review_text)
        print("="*50 + "\n")
        
    except Exception as e:
        print(f"❌ เกิดข้อผิดพลาดในการเรียกใช้ Gemini: {str(e)}", file=sys.stderr)
        sys.exit(1)

    # โพสต์กลับไปยัง GitHub PR
    if args.post:
        if not is_pr_mode or not pr_number:
            print("⚠️ คำเตือน: สคริปต์ไม่ได้อยู่ในโหมด PR (ไม่พบ PR ID หรือเป็นการรัน Local/File) จึงไม่สามารถโพสต์รีวิวไปยัง GitHub ได้", file=sys.stderr)
            return

        check_gh_installed()
        print(f"📤 กำลังอัปเดตคอมเมนต์การรีวิวบน GitHub PR #{pr_number}...")
        
        # เพิ่ม marker เพื่อให้สคริปต์ตรวจหาและอัปเดตคอมเมนต์เดิมได้ในอนาคต
        marker = "<!-- gemini-code-review-bot-comment -->"
        comment_body = f"{marker}\n## 🤖 Gemini Code Review ({args.model})\n\n{review_text}"
        
        # ดึงรายการคอมเมนต์ทั้งหมดของ PR
        comments_output = run_command(f"gh api {repo_api_path}/issues/{pr_number}/comments")
        comments = json.loads(comments_output)
        
        # ค้นหาคอมเมนต์เก่าที่สร้างโดยบอทที่มี marker
        existing_comment = None
        for comment in comments:
            if marker in (comment.get("body") or ""):
                existing_comment = comment
                break
                
        if existing_comment:
            comment_id = existing_comment["id"]
            # อัปเดตคอมเมนต์เดิม
            run_command(
                f"gh api -X PATCH {repo_api_path}/issues/comments/{comment_id} -F body=@-",
                stdin_input=comment_body
            )
            print("✅ อัปเดตคอมเมนต์การรีวิวเดิมเรียบร้อยแล้ว!")
        else:
            # สร้างคอมเมนต์ใหม่
            run_command(
                f"gh api -X POST {repo_api_path}/issues/{pr_number}/comments -F body=@-",
                stdin_input=comment_body
            )
            print("✅ สร้างคอมเมนต์การรีวิวใหม่บน PR เรียบร้อยแล้ว!")

if __name__ == "__main__":
    main()
