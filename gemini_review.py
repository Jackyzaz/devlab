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
        description="🤖 Gemini PR Reviewer - สั่งให้ Gemini รีวิว Pull Request บน GitHub ของคลังข้อมูลใดก็ได้"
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
        "--post",
        action="store_true",
        help="โพสต์หรืออัปเดตผลลัพธ์การรีวิวลงใน PR บน GitHub"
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
        help="รีวิวจากไฟล์ diff ที่บันทึกไว้แทนการดึงจาก GitHub โดยตรง"
    )
    
    args = parser.parse_args()

    # ตรวจสอบ GitHub CLI
    check_gh_installed()

    # ตรวจสอบว่าอยู่ใน Git Repository หรือไม่ (กรณีไม่ได้ระบุ --repo และไม่ได้ใช้ไฟล์ diff ตรงๆ)
    if not args.file and not args.repo:
        try:
            subprocess.run("git rev-parse --is-inside-work-tree", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            print("❌ Error: โฟลเดอร์ปัจจุบันไม่ใช่ Git Repository และไม่ได้ระบุ --repo\n"
                  "กรุณาระบุ --repo <owner/repo> หรือรันสคริปต์นี้ในโฟลเดอร์ที่เป็น Git Repository", file=sys.stderr)
            sys.exit(1)

    # กำหนด flag สำหรับ gh CLI ตาม repo ที่กำหนด
    repo_flag = f" --repo {args.repo}" if args.repo else ""
    # กำหนดเส้นทาง API ของคลังข้อมูล
    repo_api_path = f"repos/{args.repo}" if args.repo else "repos/:owner/:repo"

    # ตรวจจับ PR Number
    pr_number = args.pr
    if not pr_number:
        print("🔍 ไม่ได้ระบุหมายเลข PR กำลังตรวจจับจากสาขาปัจจุบัน...")
        pr_number = get_auto_pr_number(repo_flag)
        if not pr_number:
            print("❌ Error: ไม่สามารถระบุหมายเลข PR ได้ กรุณาระบุผ่าน `--pr <หมายเลข>` หรือสร้าง PR บน GitHub ก่อน", file=sys.stderr)
            sys.exit(1)
            
    print(f"📦 เริ่มต้นการดึงข้อมูลจาก GitHub PR #{pr_number}...")

    # ดึง diff ของ PR มาจาก GitHub API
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

    # แสดงพาร์ทเป้าหมายสำหรับการแจ้งเตือน
    target_repo_name = args.repo if args.repo else "คลังข้อมูลปัจจุบัน"
    print(f"🧠 กำลังส่งโค้ดใน PR #{pr_number} ({target_repo_name}) ให้ Gemini ({args.model}) วิเคราะห์...")

    # ตั้งค่า System Instruction
    system_instruction = (
        "You are an expert senior software engineer and security auditor. Your task is to review the code changes "
        "provided in the git diff format. Provide a highly professional, constructive, and actionable review "
        "formatted in Markdown. Keep your recommendations specific and prioritize critical issues (bugs, security "
        "flaws, performance bottlenecks) over minor style preferences.\n\n"
        "Your response must be in Thai, but technical terms, variable names, and code snippets can be in English. "
        "Structure your response as follows:\n"
        "1. **📊 สรุปภาพรวม (Summary)**: A brief summary of what the PR changes.\n"
        "2. **🔒 ประเด็นสำคัญ/ความปลอดภัย (Critical Issues & Security)**: Bugs, security vulnerabilities, or major logical flaws. Write 'ไม่มี' if none.\n"
        "3. **💡 ข้อเสนอแนะเพื่อปรับปรุงโค้ด (Suggestions for Improvement)**: Code quality, readability, performance, or best practices.\n"
        "4. **👏 ชื่นชม (Kudos)**: Highlight particularly good practices or clean code found in the diff.\n\n"
        "Keep the output clean and markdown-friendly."
    )

    # ตัดขนาดข้อมูลเพื่อความรวดเร็วและป้องกันโทเคนล้น
    if len(diff_content) > 150000:
        diff_content = diff_content[:150000] + "\n\n... [ข้อมูล Diff ถูกตัดเนื่องจากมีขนาดใหญ่เกินไป] ..."

    prompt = f"Please review the changes in PR #{pr_number}:\n\n```diff\n{diff_content}\n```"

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
