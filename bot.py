"""
Discord Birthday Bot
Bot tự động chúc mừng sinh nhật các thành viên theo danh sách JSON
+ Kiểm tra báo nghỉ / muộn / ra ngoài trong 1 channel cố định.
"""

import json
import random
import os
import re
from pathlib import Path
from datetime import datetime, timedelta

import discord
from discord.ext import commands, tasks
import pytz

import config

# ============================================
# SETUP BOT
# ============================================

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

TZ = pytz.timezone(config.TIMEZONE)

# Thư mục lưu log nghỉ/muộn/remote/ra ngoài của từng người
LEAVE_LOGS_DIR = Path("leave_logs")
LEAVE_LOGS_DIR.mkdir(exist_ok=True)

# ============================================
# CHANGELOG (gửi 1 lần khi khởi động production)
# ============================================
UPDATE_FLAG_FILE = "update_sent.flag"
CHANGELOG_FILE = "changelog.json"


def _load_changelog():
    """Đọc changelog từ file changelog.json"""
    try:
        with open(CHANGELOG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        version = data.get("version", "")
        date = data.get("date", "")
        changes = data.get("changes", [])
        if not version or not changes:
            return None, None
        # Build message
        lines = [f"🌟 **Cập nhật hệ thống ngày {date}**"]
        for change in changes:
            lines.append(f"✅ {change}")
        return version, "\n".join(lines)
    except (FileNotFoundError, json.JSONDecodeError):
        return None, None


async def send_update_announcement():
    """Gửi thông báo cập nhật 1 lần duy nhất"""
    if not config.LEAVE_CHANNEL_ID:
        return

    version, message = _load_changelog()
    if not version or not message:
        print("📢 Không có changelog hoặc file changelog.json không hợp lệ.")
        return

    # Kiểm tra xem version này đã gửi chưa
    if os.path.exists(UPDATE_FLAG_FILE):
        with open(UPDATE_FLAG_FILE, "r") as f:
            sent_version = f.read().strip()
        if sent_version == version:
            print(f"📢 Changelog v{version} đã gửi trước đó, bỏ qua.")
            return

    channel = bot.get_channel(config.LEAVE_CHANNEL_ID)
    if not channel:
        print(f"❌ Không tìm thấy channel ID: {config.LEAVE_CHANNEL_ID}")
        return

    try:
        await channel.send(message)
        # Ghi version đã gửi
        with open(UPDATE_FLAG_FILE, "w") as f:
            f.write(version)
        print(f"📢 Đã gửi changelog v{version}")
    except Exception as e:
        print(f"❌ Lỗi gửi changelog: {e}")

# ============================================
# BIRTHDAY MESSAGES
# ============================================

BIRTHDAY_WISHES = [
    "**Hôm nay là sinh nhật {name}!** 🎉\n\n🎈 Chúc mừng sinh nhật tuổi {age}!\n🎂 Chúc bạn một ngày sinh nhật thật vui vẻ và hạnh phúc!\n🌟 Tuổi mới, ước mơ mới, thành công mới!",
    "**Hôm nay là sinh nhật {name}!** 🥳🎊\n\n🎁 Chúc mừng sinh nhật tuổi {age}!\n💖 Chúc bạn luôn khỏe mạnh, thành công và hạnh phúc!\n✨ Một năm mới tràn đầy niềm vui nhé!",
    "**Hôm nay là sinh nhật {name}!** 🎉✨\n\n🎂 Chúc mừng sinh nhật tuổi {age}!\n🌈 Chúc bạn luôn gặp nhiều may mắn và hạnh phúc trong cuộc sống!\n🎊 Mãi mãi tuổi trẻ và tràn đầy năng lượng!",
    "**Hôm nay là sinh nhật {name}!** 🎈🎁\n\n🥳 Chúc mừng sinh nhật tuổi {age}!\n💫 Hy vọng bạn có một ngày thật tuyệt vời!\n🌟 Tuổi mới, thêm nhiều thành công và niềm vui!",
    "**Hôm nay là sinh nhật {name}!** 🎊🌟\n\n🎉 Chúc mừng sinh nhật tuổi {age}!\n🎂 Chúc sinh nhật bạn thật đặc biệt!\n💖 Mọi điều tốt đẹp nhất sẽ đến với bạn!"
]

# ============================================
# HELPER FUNCTIONS (Birthday)
# ============================================




def calculate_age(birthday_str: str):
    """Tính tuổi từ chuỗi ngày sinh dd/mm/yyyy."""
    try:
        parts = birthday_str.split("/")
        if len(parts) == 3:
            day, month, year = map(int, parts)
            birth_date = datetime(year, month, day)
            today = datetime.now(TZ).replace(tzinfo=None)
            age = today.year - birth_date.year
            if (today.month, today.day) < (birth_date.month, birth_date.day):
                age -= 1
            return age
    except (ValueError, AttributeError):
        pass
    return None


def create_birthday_embed(name: str, age: int = None, avatar_url: str = None):
    """Tạo embed chúc mừng sinh nhật (dùng chung)."""
    if age is not None:
        wish = random.choice(BIRTHDAY_WISHES).format(name=name, age=age)
    else:
        wish = random.choice(BIRTHDAY_WISHES).format(name=name, age="?")

    embed = discord.Embed(
        title="🎂 HAPPY BIRTHDAY! 🎂",
        description=wish,
        color=discord.Color.from_rgb(255, 182, 193)
    )

    if avatar_url:
        embed.set_thumbnail(url=avatar_url)

    return embed


def find_birthday_image(name: str):
    """Tìm ảnh sinh nhật trong folder pic/ theo tên người."""
    pic_folder = Path("pic")
    if not pic_folder.exists():
        return None

    extensions = ['.jpg', '.jpeg', '.png', '.gif', '.JPG', '.JPEG', '.PNG', '.GIF']
    for ext in extensions:
        image_path = pic_folder / f"{name}{ext}"
        if image_path.exists():
            return str(image_path)
    return None


def _sort_birthday_key(member):
    """Sort key cho birthday theo tháng rồi đến ngày."""
    birthday_str = member.get("birthday", "01/01")
    parts = birthday_str.split("/")
    if len(parts) >= 2:
        try:
            day = int(parts[0])
            month = int(parts[1])
            return (month, day)
        except ValueError:
            pass
    return (0, 0)


def load_birthdays():
    """Load danh sách sinh nhật từ file JSON."""
    try:
        with open("birthdays.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("members", [])
    except FileNotFoundError:
        print("❌ Không tìm thấy file birthdays.json!")
        return []
    except json.JSONDecodeError:
        print("❌ File birthdays.json không đúng định dạng JSON!")
        return []


def get_today_birthdays():
    """Lấy danh sách thành viên có sinh nhật hôm nay."""
    members = load_birthdays()
    today = datetime.now(TZ).strftime("%d/%m")

    birthday_members = []
    for member in members:
        birthday_full = member.get("birthday", "")
        if "/" in birthday_full:
            parts = birthday_full.split("/")
            if len(parts) >= 2:
                birthday_day_month = f"{parts[0]}/{parts[1]}"
                if birthday_day_month == today:
                    birthday_members.append(member)

    return birthday_members


# ============================================
# HELPER FUNCTIONS (Leave / Late / Go-out)
# ============================================

# Thông điệp hướng dẫn khi có lỗi
ERROR_FOOTER_MESSAGE = (
    "\n\n**Vui Lòng:**\n"
    "• Kiểm tra lại lệnh, nội quy xin nghỉ tại tin nhắn đã được Ghim\n"
    "• Nhắn vào kênh Lương nếu gặp lỗi."
)

# Footer cho thông báo vi phạm
VIOLATION_FOOTER = (
    "\n-----------------\n"
    "• Vui lòng Kiểm tra lại lệnh, nội quy xin nghỉ tại tin nhắn đã được Ghim\n"
    "• Vui lòng Nhắn vào kênh Lương nếu gặp lỗi hoặc yêu cầu giải quyết khiếu nại"
)

def _get_shift_start_time(shift: str):
    """
    Tính giờ bắt đầu ca làm từ deadline muộn + 10 phút
    """
    if shift in ["morning", "both"]:
        deadline_total = _hm_to_min(config.MORNING_LATE_DEADLINE_HOUR, config.MORNING_LATE_DEADLINE_MINUTE)
        start_total = deadline_total + 10
        return start_total // 60, start_total % 60
    else:  # afternoon
        deadline_total = _hm_to_min(config.AFTERNOON_LATE_DEADLINE_HOUR, config.AFTERNOON_LATE_DEADLINE_MINUTE)
        start_total = deadline_total + 10
        return start_total // 60, start_total % 60

def detect_leave_shift_explicit(content: str) -> str | None:
    c = content.lower()

    if any(k in c for k in ["cả ngày", "ca ngay", "full day"]):
        return "both"
    if any(k in c for k in ["sáng", "sang"]):
        return "morning"
    if any(k in c for k in ["chiều", "chieu"]):
        return "afternoon"

    return "both"  # Mặc định là cả ngày nếu không nói rõ


# Regex để bắt dd/mm/yyyy hoặc dd/mm
DATE_RE_WITH_YEAR = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")  # dd/mm/yyyy
DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})\b")  # dd/mm or dd-mm

def _hm_to_min(h: int, m: int) -> int:
    return h * 60 + m

def _format_hm(h: int, m: int) -> str:
    return f"{h:02d}:{m:02d}"

def _get_target_date(content: str, now: datetime) -> datetime:
    """
    Xác nhận ngày mà người dùng đang báo.
    Hỗ trợ:
    - dd/mm/yyyy (ví dụ: 21/01/2027) -> năm cụ thể
    - dd/mm (ví dụ: 21/01) -> mặc định năm hiện tại
    - thứ 2, thứ 3, ... thứ 7, chủ nhật (tuần này hoặc tuần sau)
    """
    c = content.lower()

    # 1. Từ khóa tương lai gần (dùng word boundary để tránh match "email", "main", etc.)
    if ("ngày mai" in c) or re.search(r"\bmai\b", c):
        return now + timedelta(days=1)
    if re.search(r"\bmốt\b", c):
        return now + timedelta(days=2)

    # 2. Nhận dạng thứ trong tuần
    weekday_map = {
        "thứ 2": 0, "thứ hai": 0, "thu 2": 0, "thu hai": 0, "t2": 0,
        "thứ 3": 1, "thứ ba": 1, "thu 3": 1, "thu ba": 1, "t3": 1,
        "thứ 4": 2, "thứ tư": 2, "thu 4": 2, "thu tu": 2, "t4": 2,
        "thứ 5": 3, "thứ năm": 3, "thu 5": 3, "thu nam": 3, "t5": 3,
        "thứ 6": 4, "thứ sáu": 4, "thu 6": 4, "thu sau": 4, "t6": 4,
        "thứ 7": 5, "thứ bảy": 5, "thu 7": 5, "thu bay": 5, "t7": 5,
        "chủ nhật": 6, "chu nhat": 6, "cn": 6,
    }

    is_next_week = "tuần sau" in c or "tuan sau" in c

    for keyword, target_weekday in weekday_map.items():
        if keyword in c:
            current_weekday = now.weekday()
            days_ahead = target_weekday - current_weekday

            if is_next_week:
                # "Tuần sau" = tuần kế tiếp (bắt đầu từ thứ 2 tuần tới)
                # Tính: nhảy tới đầu tuần sau, rồi cộng offset theo thứ
                # days_to_next_monday = số ngày tới thứ 2 tuần sau
                days_to_next_monday = 7 - current_weekday
                # Từ thứ 2 tuần sau, cộng thêm offset tới thứ mong muốn
                days_ahead = days_to_next_monday + target_weekday
            else:
                # Tuần này: nếu đã qua thì lấy tuần sau
                if days_ahead <= 0:
                    days_ahead += 7

            return now + timedelta(days=days_ahead)

    # 3. Định dạng dd/mm/yyyy (có năm)
    m_year = DATE_RE_WITH_YEAR.search(c)
    if m_year:
        try:
            d = int(m_year.group(1))
            mo = int(m_year.group(2))
            y = int(m_year.group(3))
            return now.replace(year=y, month=mo, day=d)
        except ValueError:
            pass

    # 4. Định dạng dd/mm (không có năm, mặc định năm hiện tại)
    m = DATE_RE.search(c)
    if m:
        try:
            d = int(m.group(1))
            mo = int(m.group(2))
            # Mặc định là năm hiện tại
            return now.replace(day=d, month=mo)
        except ValueError:
            pass

    return now

def _get_date_label(target_date: datetime, now: datetime) -> str:
    """
    Trả về 'nay', 'ngày mai', 'ngày mốt', hoặc 'ngày dd/mm/yyyy'
    """
    t_date = target_date.date()
    n_date = now.date()

    if t_date == n_date:
        return "nay"
    if t_date == (n_date + timedelta(days=1)):
        return "ngày mai"
    if t_date == (n_date + timedelta(days=2)):
        return "ngày mốt"
    
    return f"ngày {target_date.strftime('%d/%m/%Y')}"

def _detect_shift(content: str, now: datetime, is_future: bool = False) -> str:
    """
    Trả về: 'morning' | 'afternoon' | 'both'
    """
    c = content.lower()

    # Nghỉ cả ngày / full day
    if any(k in c for k in ["cả ngày", "ca ngay", "full day"]):
        return "both"

    has_morning = any(k in c for k in ["sáng", "sang"])
    has_afternoon = any(k in c for k in ["chiều", "chieu"])

    if has_morning and has_afternoon:
        return "both"
    if has_morning:
        return "morning"
    if has_afternoon:
        return "afternoon"

    # Nếu không nói rõ:
    # Nếu là tương lai -> mặc định là Sáng
    if is_future:
        return "morning"
    # Nếu là hôm nay -> dựa theo thời điểm gửi (mốc 12:00)
    return "afternoon" if now.hour >= 12 else "morning"


def _parse_duration_minutes(text: str) -> int:
    """
    Parse thời lượng:
    - 30p / 30 phút
    - 1 tiếng / 1 giờ / 1h / 1 g
    - 1h30 / 1h 30 / 1h30p
    """
    t = text.lower()

    # 1h30
    m = re.search(r"\b(\d+)\s*h\s*(\d+)\b", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))

    minutes = 0

    m_min = re.search(r"(\d+)\s*(?:phút|phut|p|')", t)
    if m_min:
        minutes += int(m_min.group(1))

    m_h = re.search(r"\b(\d+)\s*(?:tiếng|gio|giờ|h|g)\b", t)
    if m_h:
        minutes += int(m_h.group(1)) * 60

    return minutes


def _parse_start_time_for_goout(content: str, now: datetime):
    """
    Parse giờ bắt đầu cho 'ra ngoài':
    - "lúc 10h15", "vào 10:30", "vào lúc 16h"
    Trả về (start_h, start_m, content_removed_time)
    """
    c = content.lower()

    # bắt cụm "lúc|vào|vào lúc|từ"
    m = re.search(r"(?:\blúc\b|\bvào\b|\bvào lúc\b|\btừ\b)\s*(\d{1,2})\s*(?:h|:)\s*(\d{0,2})", c)
    if not m:
        # hỗ trợ "lúc 10h" (không phút)
        m2 = re.search(r"(?:\blúc\b|\bvào\b|\bvào lúc\b|\btừ\b)\s*(\d{1,2})\s*h\b", c)
        if not m2:
            return now.hour, now.minute, c
        start_h = int(m2.group(1))
        start_m = 0
        removed = c.replace(m2.group(0), "")
    else:
        start_h = int(m.group(1))
        start_m = int(m.group(2)) if m.group(2) else 0
        removed = c.replace(m.group(0), "")

    # 12h -> 24h nếu có "chiều/tối/pm" và giờ < 12
    has_period_keyword = any(k in c for k in ["chiều", "tối", "pm", "sáng", "am"])
    if any(k in c for k in ["chiều", "tối", "pm"]) and start_h < 12:
        start_h += 12
    
    # Logic tự động: nếu không có keyword thời gian và giờ < 12
    # thì tự động convert sang chiều nếu hiện tại đang là buổi chiều
    if not has_period_keyword and start_h < 12:
        # Nếu hiện tại >= 12h (buổi chiều) và giờ parse < 12, convert sang chiều
        if now.hour >= 12:
            start_h += 12

    # Clamp hợp lý
    if start_h < 0: start_h = 0
    if start_h > 23: start_h = 23
    if start_m < 0: start_m = 0
    if start_m > 59: start_m = 59

    return start_h, start_m, removed


def _is_goout_intent(content: str) -> bool:
    """
    Siết intent 'ra ngoài' để tránh bắt nhầm 'ngoài ra...'
    """
    c = content.lower()
    return ("ra ngoài" in c) or ("xin ra ngoài" in c) or bool(re.search(r"\bra\s+ngoài\b", c))


def _is_early_leave_intent(content: str) -> bool:
    """
    Detect intent 'về sớm'
    """
    c = content.lower()
    return ("về sớm" in c) or ("ve som" in c) or bool(re.search(r"\bvề\s+sớm\b", c))


def _parse_early_leave_time(content: str, now: datetime):
    """
    Parse thời gian về sớm:
    - "về sớm lúc 16h30" -> về lúc 16:30
    - "về sớm 1 tiếng" -> về trước 1 tiếng so với giờ kết thúc
    - "về sớm 30p" -> về trước 30 phút so với giờ kết thúc
    Trả về (leave_h, leave_m, duration_min)
    """
    c = content.lower()

    # Trường hợp 1: có giờ cụ thể "lúc|vào|từ HH:MM"
    m = re.search(r"(?:\blúc\b|\bvào\b|\btừ\b)\s*(\d{1,2})\s*(?:h|:)\s*(\d{0,2})", c)
    if m:
        leave_h = int(m.group(1))
        leave_m = int(m.group(2)) if m.group(2) else 0

        # Convert 12h -> 24h nếu cần
        if any(k in c for k in ["chiều", "tối", "pm"]) and leave_h < 12:
            leave_h += 12
        elif leave_h < 12 and now.hour >= 12:
            leave_h += 12

        # Tính duration từ giờ về đến giờ kết thúc
        leave_total = _hm_to_min(leave_h, leave_m)
        work_end_total = _hm_to_min(config.WORK_END_HOUR, config.WORK_END_MINUTE)
        duration_min = work_end_total - leave_total

        return leave_h, leave_m, duration_min

    # Trường hợp 2: chỉ có duration "về sớm 1 tiếng / 30p"
    duration_min = _parse_duration_minutes(content)
    if duration_min > 0:
        work_end_total = _hm_to_min(config.WORK_END_HOUR, config.WORK_END_MINUTE)
        leave_total = work_end_total - duration_min
        leave_h = leave_total // 60
        leave_m = leave_total % 60
        return leave_h, leave_m, duration_min

    return None, None, 0


def _split_multiple_requests(content: str) -> list:
    """
    Split message thành các yêu cầu riêng biệt nếu có "và" hoặc "với"
    Ví dụ: "remote sáng và nghỉ chiều" -> ["remote sáng", "nghỉ chiều"]
    Ví dụ: "nghỉ thứ 2 và sáng thứ 3" -> ["nghỉ thứ 2", "nghỉ sáng thứ 3"]
    Ví dụ: "nghỉ thứ 2 và thứ 3 tuần sau" -> ["nghỉ thứ 2 tuần sau", "nghỉ thứ 3 tuần sau"]
    """
    c = content.lower()

    # Kiểm tra xem có "và" hoặc "với" không
    if " và " not in c and " với " not in c:
        return [content]  # Chỉ có 1 yêu cầu

    # Trích xuất context chung (tuần sau, do..., lý do...)
    # Tìm "tuần sau" hoặc lý do ở CUỐI câu (sau tất cả thứ/ngày)
    context_keywords = ["tuần sau", "tuan sau", "do ", "vì ", "vi ", "bởi vì", "boi vi"]
    shared_context = ""

    for keyword in context_keywords:
        if keyword in c:
            keyword_pos = c.rfind(keyword)  # Tìm vị trí cuối cùng
            after_keyword = c[keyword_pos + len(keyword):].strip()

            # Kiểm tra xem sau keyword có thứ/ngày/tháng không
            # Nếu KHÔNG có thì đây là context chung áp dụng cho tất cả
            has_date_after = any(k in after_keyword for k in ["thứ", "thu", "t2", "t3", "t4", "t5", "t6", "t7", "cn", "chu nhat", "/", "ngày"])

            if not has_date_after:
                # Đây là context chung (ở cuối câu, không theo sau bởi ngày/thứ)
                shared_context = " " + c[keyword_pos:]
                # Xóa context khỏi câu gốc
                c = c[:keyword_pos].strip()
                break

    # Split bằng "và" hoặc "với"
    requests = re.split(r"\s+(?:và|với)\s+", c)

    # Xử lý: nếu phần sau không có từ khóa intent, kế thừa từ phần trước
    result = []
    last_intent = ""

    for req in requests:
        req = req.strip()
        if not req:
            continue

        # Kiểm tra xem có intent không
        has_intent = any(k in req for k in ["nghỉ", "muộn", "remote", "ra ngoài", "về sớm"])

        if has_intent:
            # Tìm intent hiện tại để lưu lại
            if "nghỉ" in req:
                last_intent = "nghỉ"
            elif "muộn" in req:
                last_intent = "muộn"
            elif "remote" in req:
                last_intent = "remote"
            elif "ra ngoài" in req:
                last_intent = "ra ngoài"
            elif "về sớm" in req:
                last_intent = "về sớm"
            result.append(req + shared_context)
        else:
            # Kế thừa intent từ phần trước
            if last_intent:
                result.append(f"{last_intent} {req}" + shared_context)
            else:
                result.append(req + shared_context)

    return result if result else [content]


# ============================================
# LEAVE LOG HELPERS
# ============================================

def _sanitize_filename(name: str) -> str:
    """Loại bỏ ký tự không hợp lệ trong tên file Windows."""
    for ch in r'\/:*?"<>|':
        name = name.replace(ch, "_")
    return name.strip()


def _load_leave_log(name: str) -> dict:
    """Load file JSON log nghỉ của user theo tên. Tạo mới nếu chưa có."""
    file_path = LEAVE_LOGS_DIR / f"{_sanitize_filename(name)}.json"
    if file_path.exists():
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {
        "name": name,
        "records": [],
        "summary": {
            "total_leave_morning": 0,
            "total_leave_afternoon": 0,
            "total_leave_both": 0,
            "total_late_sessions": 0,
            "total_late_minutes": 0,
            "total_remote_morning": 0,
            "total_remote_afternoon": 0,
            "total_remote_both": 0,
            "total_goout_sessions": 0,
            "total_goout_minutes": 0,
            "total_early_leave_sessions": 0,
            "total_early_leave_minutes": 0,
            "total_penalty_points": 0.0
        }
    }


def _save_leave_log(name: str, data: dict):
    """Lưu file JSON log nghỉ của user."""
    file_path = LEAVE_LOGS_DIR / f"{_sanitize_filename(name)}.json"
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _log_leave_record(
    message: discord.Message,
    record_type: str,
    shift: str,
    duration_min: int,
    reason: str,
    penalty_points: float,
    target_date: datetime
):
    """
    Ghi nhận log 1 lần nghỉ/muộn/remote/ra ngoài/về sớm vào file JSON.
    record_type: 'leave' | 'late' | 'remote' | 'goout' | 'early_leave'
    shift:       'morning' | 'afternoon' | 'both' | None
    """
    try:
        display_name = message.author.display_name
        data = _load_leave_log(display_name)
        data["name"] = display_name

        record = {
            "id": len(data["records"]) + 1,
            "date": target_date.strftime("%d/%m/%Y"),
            "time_sent": datetime.now(TZ).strftime("%H:%M"),
            "type": record_type,
            "shift": shift,
            "duration_minutes": duration_min if duration_min else None,
            "reason": reason,
            "penalty_points": penalty_points
        }
        data["records"].append(record)

        s = data["summary"]
        if record_type == "leave":
            if shift == "morning":
                s["total_leave_morning"] += 1
            elif shift == "afternoon":
                s["total_leave_afternoon"] += 1
            else:
                s["total_leave_both"] += 1
        elif record_type == "late":
            s["total_late_sessions"] += 1
            s["total_late_minutes"] += (duration_min or 0)
        elif record_type == "remote":
            if shift == "morning":
                s["total_remote_morning"] += 1
            elif shift == "afternoon":
                s["total_remote_afternoon"] += 1
            else:
                s["total_remote_both"] += 1
        elif record_type == "goout":
            s["total_goout_sessions"] += 1
            s["total_goout_minutes"] += (duration_min or 0)
        elif record_type == "early_leave":
            s["total_early_leave_sessions"] += 1
            s["total_early_leave_minutes"] += (duration_min or 0)

        s["total_penalty_points"] = round(s["total_penalty_points"] + penalty_points, 2)
        _save_leave_log(display_name, data)
        # Cập nhật file báo cáo tháng ngay sau khi lưu log
        _update_monthly_report_file(target_date.year, target_date.month)
        print(f"📝 Đã lưu log [{record_type}] cho {display_name} ngày {record['date']}")
    except Exception as e:
        print(f"❌ Lỗi ghi leave log cho {message.author}: {e}")


def _update_monthly_report_file(year: int, month: int):
    """Cập nhật file .md tổng kết tháng sau mỗi lần ghi log."""
    try:
        content = generate_monthly_report(year, month)
        filename = f"tonket_thang_{month:02d}_{year}.md"
        report_path = LEAVE_LOGS_DIR / filename
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        print(f"❌ Lỗi cập nhật file báo cáo tháng: {e}")


# ============================================
# BOT EVENTS
# ============================================

@bot.event
async def on_ready():
    """Khi bot kết nối thành công."""
    print(f"✅ Bot đã kết nối: {bot.user.name} (ID: {bot.user.id})")
    if config.DEV_MODE:
        print(f"⚠️  ĐANG CHẠY Ở CHẾ ĐỘ DEV")
    print(f"🎂 Kênh chúc mừng sinh nhật: {config.BIRTHDAY_CHANNEL_ID}")
    print(f"📅 Kiểm tra sinh nhật lúc {config.CHECK_HOUR:02d}:{config.CHECK_MINUTE:02d}")
    print(f"📨 Gửi thông báo lúc {config.SEND_HOUR:02d}:{config.SEND_MINUTE:02d}")

    if config.LEAVE_CHANNEL_ID:
        print(f"📝 Kênh kiểm tra báo nghỉ/muộn/remote: {config.LEAVE_CHANNEL_ID}")
        print(f"⏰ Deadline Sáng:")
        print(f"   - Muộn:  {config.MORNING_LATE_DEADLINE_HOUR:02d}:{config.MORNING_LATE_DEADLINE_MINUTE:02d}")
        print(f"   - Nghỉ:  {config.MORNING_LEAVE_DEADLINE_HOUR:02d}:{config.MORNING_LEAVE_DEADLINE_MINUTE:02d}")
        print(f"   - Remote: {config.MORNING_REMOTE_DEADLINE_HOUR:02d}:{config.MORNING_REMOTE_DEADLINE_MINUTE:02d}")
        print(f"⏰ Deadline Chiều:")
        print(f"   - Muộn:  {config.AFTERNOON_LATE_DEADLINE_HOUR:02d}:{config.AFTERNOON_LATE_DEADLINE_MINUTE:02d}")
        print(f"   - Nghỉ:  {config.AFTERNOON_LEAVE_DEADLINE_HOUR:02d}:{config.AFTERNOON_LEAVE_DEADLINE_MINUTE:02d}")
        print(f"   - Remote: {config.AFTERNOON_REMOTE_DEADLINE_HOUR:02d}:{config.AFTERNOON_REMOTE_DEADLINE_MINUTE:02d}")

    print(f"🌏 Timezone: {config.TIMEZONE}")
    print("─" * 50)

    # Gửi changelog 1 lần (chỉ production)
    await send_update_announcement()

    if not birthday_check.is_running():
        birthday_check.start()


# ============================================
# SCHEDULED TASK (Birthday)
# ============================================

checked_birthdays = []

@tasks.loop(minutes=1)
async def birthday_check():
    """Task kiểm tra sinh nhật mỗi phút."""
    global checked_birthdays
    now = datetime.now(TZ)

    # ============================================
    # Ngày đầu tháng 00:00 - Gửi dòng phân cách vào kênh báo nghỉ
    # ============================================
    if now.day == 1 and now.hour == 0 and now.minute == 0:
        await send_month_separator()

    # Ngày đầu tháng 09:00 - Gửi báo cáo tổng kết tháng trước
    if now.day == 1 and now.hour == 9 and now.minute == 0:
        await send_monthly_report()

    # Lúc CHECK_HOUR:CHECK_MINUTE - chuẩn bị danh sách
    if now.hour == config.CHECK_HOUR and now.minute == config.CHECK_MINUTE:
        birthday_members = get_today_birthdays()
        checked_birthdays = birthday_members

        if birthday_members:
            names = [m.get("name", "?") for m in birthday_members]
            print(f"📋 {config.CHECK_HOUR:02d}:{config.CHECK_MINUTE:02d} - Đã kiểm tra: {len(birthday_members)} người sinh nhật hôm nay:")
            for name in names:
                print(f"   • {name}")
        else:
            print(f"📅 {config.CHECK_HOUR:02d}:{config.CHECK_MINUTE:02d} - Không có ai sinh nhật hôm nay.")

    # Lúc SEND_HOUR:SEND_MINUTE - gửi thông báo
    elif now.hour == config.SEND_HOUR and now.minute == config.SEND_MINUTE:
        if checked_birthdays:
            await send_birthday_wishes(checked_birthdays)
            checked_birthdays = []


async def send_month_separator():
    """Gửi dòng phân cách đầu tháng vào kênh báo nghỉ."""
    if not config.LEAVE_CHANNEL_ID:
        return

    channel = bot.get_channel(config.LEAVE_CHANNEL_ID)
    if not channel:
        print(f"❌ Không tìm thấy channel báo nghỉ ID: {config.LEAVE_CHANNEL_ID}")
        return

    now = datetime.now(TZ)
    date_str = now.strftime("%d/%m/%Y")
    separator_message = f"---{date_str}---"

    try:
        await channel.send(separator_message)
        print(f"📅 Đã gửi dòng phân cách đầu tháng: {separator_message}")
    except Exception as e:
        print(f"❌ Lỗi gửi dòng phân cách đầu tháng: {e}")


def generate_monthly_report(year: int, month: int) -> str:
    """Đọc tất cả file JSON trong leave_logs/ và tạo nội dung báo cáo tháng dạng Markdown."""
    lines = [
        f"# 📊 Tổng kết thông tin đi làm Tháng {month}/{year}",
        f"_Báo cáo tự động tổng hợp bởi bot_",
        "",
        "---",
        ""
    ]

    has_data = False
    for json_file in sorted(LEAVE_LOGS_DIR.glob("*.json")):
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            continue

        records = data.get("records", [])

        # Lọc records thuộc tháng cần báo cáo (format date: dd/mm/yyyy)
        month_records = []
        for r in records:
            try:
                parts = r.get("date", "").split("/")
                if len(parts) == 3 and int(parts[1]) == month and int(parts[2]) == year:
                    month_records.append(r)
            except (ValueError, IndexError):
                continue

        if not month_records:
            continue

        has_data = True
        name = data.get("name", json_file.stem)

        # Đếm theo loại
        leave_morning   = sum(1 for r in month_records if r.get("type") == "leave" and r.get("shift") == "morning")
        leave_afternoon = sum(1 for r in month_records if r.get("type") == "leave" and r.get("shift") == "afternoon")
        leave_both      = sum(1 for r in month_records if r.get("type") == "leave" and r.get("shift") == "both")
        total_leave_buoi = leave_morning + leave_afternoon + leave_both * 2

        late_sessions = [r for r in month_records if r.get("type") == "late"]
        late_count    = len(late_sessions)
        late_minutes  = sum(r.get("duration_minutes") or 0 for r in late_sessions)

        remote_morning   = sum(1 for r in month_records if r.get("type") == "remote" and r.get("shift") == "morning")
        remote_afternoon = sum(1 for r in month_records if r.get("type") == "remote" and r.get("shift") == "afternoon")
        remote_both      = sum(1 for r in month_records if r.get("type") == "remote" and r.get("shift") == "both")
        total_remote_buoi = remote_morning + remote_afternoon + remote_both * 2

        goout_count       = sum(1 for r in month_records if r.get("type") == "goout")
        early_leave_count = sum(1 for r in month_records if r.get("type") == "early_leave")
        penalty_total     = round(sum(r.get("penalty_points") or 0 for r in month_records), 2)

        lines.append(f"### {name}")

        if total_leave_buoi > 0:
            detail = f"(sáng: {leave_morning}, chiều: {leave_afternoon}, cả ngày: {leave_both})"
            lines.append(f"- 🏖️ Xin nghỉ: **{total_leave_buoi} buổi** {detail}")

        if late_count > 0:
            h, m = late_minutes // 60, late_minutes % 60
            late_str = f"{h}h{m:02d}p" if h > 0 else f"{m}p"
            lines.append(f"- ⏰ Xin đi muộn: **{late_count} lần** (tổng: {late_str})")

        if total_remote_buoi > 0:
            detail = f"(sáng: {remote_morning}, chiều: {remote_afternoon}, cả ngày: {remote_both})"
            lines.append(f"- 💻 Xin làm remote: **{total_remote_buoi} buổi** {detail}")

        if goout_count > 0:
            lines.append(f"- 🚶 Xin ra ngoài: **{goout_count} lần**")

        if early_leave_count > 0:
            lines.append(f"- 🏃 Xin về sớm: **{early_leave_count} lần**")

        if penalty_total > 0:
            lines.append(f"- ⚠️ Tổng điểm trừ: **{penalty_total} điểm**")

        lines.append("")

    if not has_data:
        lines.append("_Không có dữ liệu nghỉ/muộn nào trong tháng này._")

    return "\n".join(lines)


async def send_monthly_report():
    """Gửi file báo cáo tổng kết tháng trước (file đã được cập nhật real-time) lên Discord."""
    if not config.LEAVE_CHANNEL_ID:
        return

    channel = bot.get_channel(config.LEAVE_CHANNEL_ID)
    if not channel:
        print(f"❌ Không tìm thấy channel báo nghỉ ID: {config.LEAVE_CHANNEL_ID}")
        return

    now = datetime.now(TZ)
    # Ngày 1 tháng này -> tổng kết tháng trước
    if now.month == 1:
        report_month, report_year = 12, now.year - 1
    else:
        report_month, report_year = now.month - 1, now.year

    filename = f"tonket_thang_{report_month:02d}_{report_year}.md"
    report_path = LEAVE_LOGS_DIR / filename

    # Nếu file chưa có (tháng không ai nghỉ) -> generate ở đây
    if not report_path.exists():
        content = generate_monthly_report(report_year, report_month)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(content)

    try:
        with open(report_path, "rb") as f:
            discord_file = discord.File(f, filename=filename)
            await channel.send(
                f"📊 **Báo cáo tổng kết tháng {report_month}/{report_year}**",
                file=discord_file
            )
        print(f"📊 Đã gửi báo cáo tháng {report_month}/{report_year}")
    except Exception as e:
        print(f"❌ Lỗi gửi báo cáo tháng: {e}")


async def send_birthday_wishes(birthday_members):
    """Gửi lời chúc sinh nhật đến các thành viên có sinh nhật hôm nay."""
    channel = bot.get_channel(config.BIRTHDAY_CHANNEL_ID)
    if not channel:
        print(f"❌ Không tìm thấy channel ID: {config.BIRTHDAY_CHANNEL_ID}")
        return
    if not birthday_members:
        return

    print(f"📨 Đang gửi lời chúc cho {len(birthday_members)} người...")

    for member in birthday_members:
        name = member.get("name", "Bạn")
        birthday_str = member.get("birthday", "")

        age = calculate_age(birthday_str)
        embed = create_birthday_embed(name, age=age)

        image_path = find_birthday_image(name)

        try:
            if image_path:
                with open(image_path, 'rb') as f:
                    file = discord.File(f, filename=os.path.basename(image_path))
                    embed.set_image(url=f"attachment://{os.path.basename(image_path)}")
                    await channel.send("@everyone", embed=embed, file=file)
                print(f"✅ Đã gửi lời chúc kèm ảnh cho: {name} (tuổi {age})")
            else:
                await channel.send("@everyone", embed=embed)
                print(f"✅ Đã gửi lời chúc cho: {name} (tuổi {age})")
        except Exception as e:
            print(f"❌ Lỗi gửi tin nhắn cho {name}: {e}")


# ============================================
# BOT COMMANDS (Birthday)
# ============================================

@bot.command(name="birthday")
async def check_birthday(ctx):
    birthday_members = get_today_birthdays()
    if not birthday_members:
        await ctx.send("📅 Hôm nay không có ai sinh nhật!")
    else:
        names = [m.get("name", "?") for m in birthday_members]
        await ctx.send(f"🎂 Sinh nhật hôm nay: **{', '.join(names)}**")


@bot.command(name="testbirthday")
@commands.has_permissions(administrator=True)
async def test_birthday(ctx):
    await ctx.send("🔄 Đang kiểm tra và gửi lời chúc sinh nhật...")
    birthday_members = get_today_birthdays()
    await send_birthday_wishes(birthday_members)
    await ctx.send("✅ Hoàn tất kiểm tra!")


@bot.command(name="listbirthdays")
async def list_birthdays(ctx):
    members = load_birthdays()
    if not members:
        await ctx.send("📋 Danh sách sinh nhật trống!")
        return

    sorted_members = sorted(members, key=_sort_birthday_key)

    embed = discord.Embed(
        title="📅 Danh sách sinh nhật",
        color=discord.Color.gold()
    )

    birthday_list = ""
    for m in sorted_members:
        birthday_list += f"• **{m.get('name', '?')}** - {m.get('birthday', '?')}\n"

    embed.description = birthday_list
    await ctx.send(embed=embed)


@bot.command(name="nextbirthday")
async def next_birthday(ctx):
    members = load_birthdays()
    if not members:
        await ctx.send("📋 Danh sách sinh nhật trống!")
        return

    today = datetime.now(TZ)

    upcoming = []
    for m in members:
        try:
            birthday_str = m.get("birthday", "01/01")
            parts = birthday_str.split("/")
            if len(parts) < 2:
                continue
            day, month = map(int, parts[:2])

            birthday_this_year = today.replace(month=month, day=day, hour=0, minute=0, second=0, microsecond=0)
            if birthday_this_year < today:
                birthday_this_year = birthday_this_year.replace(year=today.year + 1)

            days_until = (birthday_this_year - today).days
            upcoming.append((m, days_until))
        except (ValueError, AttributeError):
            continue

    if not upcoming:
        await ctx.send("📋 Không tìm thấy sinh nhật sắp tới!")
        return

    upcoming.sort(key=lambda x: x[1])

    embed = discord.Embed(
        title="🎂 Sinh nhật sắp tới",
        color=discord.Color.blue()
    )

    upcoming_list = ""
    for m, days in upcoming[:5]:
        if days == 0:
            upcoming_list += f"• **{m.get('name', '?')}** - 🎉 HÔM NAY!\n"
        elif days == 1:
            upcoming_list += f"• **{m.get('name', '?')}** - Ngày mai\n"
        else:
            upcoming_list += f"• **{m.get('name', '?')}** - Còn {days} ngày ({m.get('birthday', '?')})\n"

    embed.description = upcoming_list
    await ctx.send(embed=embed)


@bot.command(name="hpbd")
async def happy_birthday(ctx, member: discord.Member = None):
    if member is None:
        await ctx.send("❌ Vui lòng tag một người để chúc mừng sinh nhật!\nVí dụ: `!hpbd @username`")
        return

    embed = create_birthday_embed(member.display_name, age=None, avatar_url=member.display_avatar.url)

    # thay tên bằng mention 1 lần
    embed.description = embed.description.replace(member.display_name, member.mention, 1)

    image_path = find_birthday_image(member.display_name)

    try:
        if image_path:
            with open(image_path, 'rb') as f:
                file = discord.File(f, filename=os.path.basename(image_path))
                embed.set_image(url=f"attachment://{os.path.basename(image_path)}")
                await ctx.send("@everyone", embed=embed, file=file)
            print(f"🎂 {ctx.author} đã gửi lời chúc kèm ảnh cho {member}!")
        else:
            await ctx.send("@everyone", embed=embed)
            print(f"🎂 {ctx.author} đã gửi lời chúc cho {member}!")
    except Exception as e:
        print(f"❌ Lỗi gửi lời chúc cho {member}: {e}")
        await ctx.send(f"❌ Có lỗi xảy ra khi gửi lời chúc: {e}")


# ============================================
# LEAVE / LATE / GO-OUT LOGIC
# ============================================

@bot.event
async def on_message(message: discord.Message):
    # Bỏ qua tin nhắn của bot/other bots
    if message.author.bot:
        return

    # Chỉ xử lý trong channel báo nghỉ/muộn (nếu có)
    if config.LEAVE_CHANNEL_ID and message.channel.id == config.LEAVE_CHANNEL_ID:
        content = (message.content or "").strip().lower()
        if not content:
            await bot.process_commands(message)
            return

        # Split message nếu có nhiều yêu cầu
        requests = _split_multiple_requests(content)

        if len(requests) > 1:
            # Xử lý từng yêu cầu và thu thập kết quả
            results = []
            summaries = []
            for req in requests:
                result, summary = await _process_single_request_return(message, req, return_summary=True)
                if result:
                    results.append(result)
                if summary:
                    summaries.append(summary)

            # Gộp kết quả thành 1 reply duy nhất
            if results:
                # Kiểm tra xem tất cả đều thành công hay có lỗi
                has_error = any(r.startswith("❌") for r in results)
                if has_error:
                    # Có lỗi -> hiển thị chi tiết từng request
                    combined = "\n\n".join(results)
                    await message.reply(combined)
                else:
                    # Tất cả thành công -> gộp thông báo với chi tiết
                    summary_list = "\n".join(f"• {s}" for s in summaries)
                    await message.reply(
                        f"✅ **Thông báo đã được ghi nhận ({len(results)} yêu cầu):**\n{summary_list}\n\n"
                        "Vui lòng chủ động sắp xếp công việc trong thời gian nghỉ để tránh ảnh hưởng tới tiến độ công việc chung."
                    )

            await bot.process_commands(message)
            return

        # Xử lý yêu cầu đơn
        await _process_single_request(message, content)

    # Cho commands chạy bình thường
    await bot.process_commands(message)


async def _process_single_request(message: discord.Message, content: str):
    """
    Xử lý một yêu cầu riêng lẻ (nghỉ/muộn/remote/ra ngoài) - reply trực tiếp
    """
    result, _ = await _process_single_request_return(message, content, return_summary=True)
    if result:
        await message.reply(result)


async def _process_single_request_return(message: discord.Message, content: str, return_summary: bool = False) -> tuple[str | None, str | None]:
    """
    Xử lý một yêu cầu riêng lẻ (nghỉ/muộn/remote/ra ngoài) - trả về (response, summary)
    summary dùng để gộp nhiều yêu cầu, ví dụ: "Nghỉ sáng ngày 10/02/2026"
    """
    now = datetime.now(TZ)
    target_date = _get_target_date(content, now)
    date_label = _get_date_label(target_date, now)
    date_format = target_date.strftime("%d/%m/%Y")  # Format ngày cho summary
    is_future = target_date.date() > now.date()
    is_past = target_date.date() < now.date()

    # Validate: không cho phép báo trước quá xa (MAX_FUTURE_DAYS)
    days_ahead = (target_date.date() - now.date()).days
    if days_ahead > config.MAX_FUTURE_DAYS:
        return (
            f"❌ Yêu cầu không hợp lệ. Bạn chỉ được phép báo trước tối đa **{config.MAX_FUTURE_DAYS} ngày**."
            f"{ERROR_FOOTER_MESSAGE}",
            None
        )

    # Xác định intent
    is_goout = _is_goout_intent(content)
    is_early_leave = _is_early_leave_intent(content)
    is_late = "muộn" in content
    is_remote = "remote" in content
    # Nếu đã là remote thì không coi là nghỉ (người dùng hay gõ 'xin nghỉ remote')
    is_leave = "nghỉ" in content and not is_remote

    # Nếu không có intent rõ ràng -> bỏ qua
    if not (is_goout or is_early_leave or is_late or is_leave or is_remote):
        return (None, None)

    target_shift = _detect_shift(content, now, is_future)
    leave_shift = detect_leave_shift_explicit(content)

    # =============== 1) REMOTE ===============
    if is_remote:
        # Kiểm tra ngày quá khứ
        if is_past:
            return (
                f"❌ Yêu cầu đăng ký làm remote không hợp lệ. {date_label.capitalize()} đã qua."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        # Ưu tiên lấy ca rõ ràng từ text (sáng/chiều/...)
        target_shift = leave_shift if leave_shift else _detect_shift(content, now, is_future)
        # Nếu người dùng không ghi gì, mặc định là cả ngày
        if not target_shift:
            target_shift = "both"

        shift_vn = "sáng" if target_shift == "morning" else "chiều" if target_shift == "afternoon" else "cả ngày"
        summary = f"Remote {shift_vn} ngày {date_format}"

        # Tính điểm trừ (chỉ áp dụng nếu là hôm nay)
        penalty_points = 0
        penalty_msg = ""

        if not is_future:
            # Giờ bắt đầu ca làm (tính từ deadline muộn + 10p)
            shift_start_h, shift_start_m = _get_shift_start_time(target_shift)
            shift_start_total = _hm_to_min(shift_start_h, shift_start_m)
            now_total = _hm_to_min(now.hour, now.minute)

            # 30 phút trước ca làm
            threshold_30min = shift_start_total - 30

            if now_total >= shift_start_total:
                # Báo sau khi ca làm bắt đầu: -1 điểm
                penalty_points = 1.0
                penalty_msg = f"‼️**Thông báo đăng ký làm remote của bạn được ghi nhận, tuy nhiên yêu cầu này được tạo sau khi ca làm bắt đầu nên bạn bị trừ [- {penalty_points}] điểm ý thức đi làm.**\n\n"
            elif now_total >= threshold_30min:
                # Báo trong phạm vi 30p trước ca làm: -0.5 điểm
                penalty_points = 0.5
                penalty_msg = f"‼️**Thông báo đăng ký làm remote của bạn được ghi nhận, tuy nhiên yêu cầu này được tạo sau 30p trước khi ca làm bắt đầu nên bạn bị trừ [- {penalty_points}] điểm ý thức đi làm.**\n\n"
            # else: báo trước 5h -> không trừ điểm

        _log_leave_record(message, "remote", target_shift, None, message.content, penalty_points, target_date)
        if penalty_points > 0:
            return (
                f"{penalty_msg}"
                f"Vui lòng giữ liên lạc, triển khai công việc đúng theo đúng nội quy làm Remote của công ty."
                f"{VIOLATION_FOOTER}",
                summary
            )
        else:
            return (
                "✅ **Thông báo đăng ký làm remote của bạn đã được ghi nhận.** \n\n"
                "Vui lòng giữ liên lạc, triển khai công việc đúng theo đúng nội quy làm Remote của công ty.",
                summary
            )

    # =============== 2) RA NGOÀI ===============
    if is_goout:
        start_h, start_m, duration_text = _parse_start_time_for_goout(content, now)
        duration_min = _parse_duration_minutes(duration_text)

        if duration_min <= 0:
            return (
                "❌ Yêu cầu không rõ thời lượng. Ví dụ:\n"
                "**Xin phép ra ngoài 1 tiếng vào lúc 10h15**\n"
                "**Ra ngoài 30p lúc 14:00**"
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        start_total = _hm_to_min(start_h, start_m)
        now_total = _hm_to_min(now.hour, now.minute)

        if not is_future and start_total < (now_total - 0):
            return (
                f"❌ Yêu cầu không hợp lệ: thời gian bắt đầu đã ở quá khứ. "
                f"Vui lòng ghi giờ bắt đầu hợp lệ (hoặc bỏ giờ để tính từ hiện tại)."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        return_total = start_total + duration_min
        return_h = return_total // 60
        return_m = return_total % 60

        work_end_total = _hm_to_min(config.WORK_END_HOUR, config.WORK_END_MINUTE)
        if return_total > work_end_total:
            return (
                f"❌ Yêu cầu không hợp lệ. Thời gian quay lại dự kiến là {_format_hm(return_h, return_m)}, "
                f"vượt quá giờ làm việc {date_label} ({config.WORK_END_HOUR:02d}:{config.WORK_END_MINUTE:02d})."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if duration_min >= 60:
            hours = duration_min // 60
            mins = duration_min % 60
            duration_display = f"{hours}h{mins:02d}p" if mins > 0 else f"{hours}h"
        else:
            duration_display = f"{duration_min}p"

        summary = f"Ra ngoài {duration_display} từ {_format_hm(start_h, start_m)} ngày {date_format}"

        _log_leave_record(message, "goout", None, duration_min, message.content, 0.0, target_date)
        return (
            f"✅ Yêu cầu xin ra ngoài được ghi nhận.\n\n"
            f"Vui lòng quay trở lại văn phòng lúc **{_format_hm(return_h, return_m)}** {date_label} "
            f"và làm bù **{duration_display}** vào cuối {date_label} để được tính đầy đủ công.",
            summary
        )

    # =============== 2.5) VỀ SỚM ===============
    if is_early_leave:
        leave_h, leave_m, duration_min = _parse_early_leave_time(content, now)

        if duration_min <= 0:
            return (
                "❌ Yêu cầu không rõ thời gian. Ví dụ:\n"
                "**Xin phép về sớm 1 tiếng**\n"
                "**Về sớm 30p**\n"
                "**Về sớm lúc 16h30**"
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        leave_total = _hm_to_min(leave_h, leave_m)
        now_total = _hm_to_min(now.hour, now.minute)
        work_end_total = _hm_to_min(config.WORK_END_HOUR, config.WORK_END_MINUTE)

        if not is_future and leave_total <= now_total:
            return (
                f"❌ Yêu cầu không hợp lệ. Giờ về dự kiến **{_format_hm(leave_h, leave_m)}** "
                f"đã qua hoặc bằng giờ hiện tại **{_format_hm(now.hour, now.minute)}**."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if leave_total >= work_end_total:
            return (
                f"❌ Yêu cầu không hợp lệ. Giờ về dự kiến **{_format_hm(leave_h, leave_m)}** "
                f"không sớm hơn giờ kết thúc làm việc **{config.WORK_END_HOUR:02d}:{config.WORK_END_MINUTE:02d}**."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if duration_min > 180:
            return (
                f"❌ Yêu cầu không hợp lệ. Bạn chỉ được phép xin về sớm tối đa **3 tiếng**."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if duration_min >= 60:
            hours = duration_min // 60
            mins = duration_min % 60
            duration_display = f"{hours}h{mins:02d}p" if mins > 0 else f"{hours}h"
        else:
            duration_display = f"{duration_min}p"

        summary = f"Về sớm {duration_display} lúc {_format_hm(leave_h, leave_m)} ngày {date_format}"

        _log_leave_record(message, "early_leave", None, duration_min, message.content, 0.0, target_date)
        return (
            f"✅ **Yêu cầu xin về sớm được ghi nhận.**\n\n"
            f"Bạn sẽ về lúc **{_format_hm(leave_h, leave_m)}** {date_label}.\n"
            f"Vui lòng làm bù **{duration_display}** vào ngày hôm nay để được tính đầy đủ công.",
            summary
        )

    # =============== 3) MUỘN ===============
    if is_late:
        if target_shift == "both" or any(k in content for k in ["cả ngày", "ca ngay", "full day"]):
            return (
                "❌ Yêu cầu không hợp lệ. Không thể xin **muộn cả ngày**.\n"
                "Vui lòng ghi rõ ca sáng hoặc chiều:\n"
                "• **Muộn 30p sáng**\n"
                "• **Muộn 1h chiều**"
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if is_past:
            return (
                f"❌ Yêu cầu xin vào muộn không hợp lệ. {date_label.capitalize()} đã qua."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        duration_min = 0
        c = content.lower()
        m_time = re.search(r"(?:\blúc\b|\bvào\b)\s*(\d{1,2})\s*(?:h|:)\s*(\d{0,2})", c)

        if m_time:
            target_h = int(m_time.group(1))
            target_m = int(m_time.group(2)) if m_time.group(2) else 0

            has_period_keyword = any(k in c for k in ["chiều", "tối", "pm", "sáng", "am"])
            if any(k in c for k in ["chiều", "tối", "pm"]) and target_h < 12:
                target_h += 12
            elif not has_period_keyword and target_shift == "afternoon" and target_h < 12:
                target_h += 12

            target_total = _hm_to_min(target_h, target_m)
            shift_start_h, shift_start_m = _get_shift_start_time(target_shift)
            shift_start_total = _hm_to_min(shift_start_h, shift_start_m)
            duration_min = target_total - shift_start_total
        else:
            duration_min = _parse_duration_minutes(content)

        if duration_min <= 0:
            return (
                "❌ Yêu cầu không rõ thời gian. Vui lòng nhắn đúng cú pháp.\n"
                "Ví dụ: **Muộn 30p sáng nay** / **Muộn 1h chiều nay** / **Muộn lúc 15h29** / **Muộn 1h30**"
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if duration_min > 230:
            return (
                f"❌ Yêu cầu không hợp lệ. Bạn chỉ được phép xin vào muộn tối đa **3 tiếng 50 phút**."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        shift_text = "Sáng" if target_shift == "morning" else "Chiều"
        shift_vn = "sáng" if target_shift == "morning" else "chiều"
        penalty_points = 0
        penalty_msg = ""

        shift_start_h, shift_start_m = _get_shift_start_time(target_shift)
        shift_start_total = _hm_to_min(shift_start_h, shift_start_m)
        now_total = _hm_to_min(now.hour, now.minute)

        arrive_total = shift_start_total + duration_min
        arrive_h = arrive_total // 60
        arrive_m = arrive_total % 60

        if not is_future and now_total > arrive_total:
            return (
                f"❌ Yêu cầu không hợp lệ. Hiện tại là **{_format_hm(now.hour, now.minute)}**, "
                f"đã quá giờ dự kiến có mặt **{_format_hm(arrive_h, arrive_m)}** {date_label}. "
                f"Bạn không thể báo muộn sau giờ dự kiến có mặt."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if target_shift == "morning":
            limit_total = _hm_to_min(11, 0)
        else:
            limit_total = _hm_to_min(15, 30)

        if arrive_total > limit_total:
            limit_h = limit_total // 60
            limit_m = limit_total % 60
            return (
                f"❌ Yêu cầu không hợp lệ. Ca {shift_text} chỉ được phép xin vào muộn tối đa đến **{_format_hm(limit_h, limit_m)}**."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        if not is_future:
            if now_total >= shift_start_total:
                penalty_points = 0.2
                penalty_msg = f"‼️**Thông báo vào muộn được ghi nhận, tuy nhiên yêu cầu này được tạo sau khi ca làm bắt đầu nên bạn sẽ bị trừ [- {penalty_points}] điểm ý thức đi làm.**\n\n"

        makeup_str = f"{duration_min // 60}h{duration_min % 60:02d}" if duration_min >= 60 else f"{duration_min}p"
        summary = f"Muộn {makeup_str} {shift_vn} ngày {date_format}"

        _log_leave_record(message, "late", target_shift, duration_min, message.content, penalty_points, target_date)
        if penalty_points > 0:
            return (
                f"{penalty_msg}"
                f"Vui lòng có mặt tại văn phòng lúc **{_format_hm(arrive_h, arrive_m)}** "
                f"và làm bù **{makeup_str}** vào cuối {date_label} để được tính đầy đủ công."
                f"{VIOLATION_FOOTER}",
                summary
            )
        else:
            return (
                f"✅ **Thông báo vào muộn được ghi nhận.** \n\n"
                f"Vui lòng có mặt tại văn phòng lúc **{_format_hm(arrive_h, arrive_m)}** "
                f"và làm bù **{makeup_str}** vào cuối {date_label} để được tính đầy đủ công.",
                summary
            )

    # =============== 4) NGHỈ ===============
    if is_leave:
        if leave_shift is None:
            return (
                "❌ Yêu cầu xin nghỉ chưa rõ ca.\n"
                "Vui lòng ghi rõ một trong các dạng sau:\n"
                "• **Xin nghỉ sáng**\n"
                "• **Xin nghỉ chiều**\n"
                "• **Xin nghỉ cả ngày**"
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        target_shift = leave_shift
        shift_vn = "sáng" if target_shift == "morning" else "chiều" if target_shift == "afternoon" else "cả ngày"

        if is_past:
            return (
                f"❌ Xin nghỉ **{shift_vn} {date_label}** không hợp lệ. {date_label.capitalize()} đã qua."
                f"{ERROR_FOOTER_MESSAGE}",
                None
            )

        summary = f"Nghỉ {shift_vn} ngày {date_format}"

        penalty_points = 0
        penalty_msg = ""

        if not is_future:
            shift_start_h, shift_start_m = _get_shift_start_time(target_shift)
            shift_start_total = _hm_to_min(shift_start_h, shift_start_m)
            now_total = _hm_to_min(now.hour, now.minute)
            threshold_30min = shift_start_total - 30

            if now_total >= shift_start_total:
                penalty_points = 2.0
                penalty_msg = f"‼️**Thông báo nghỉ của bạn được ghi nhận, tuy nhiên yêu cầu này được tạo sau khi ca làm bắt đầu nên bạn bị trừ [- {penalty_points}] điểm ý thức đi làm**\n"
            elif now_total >= threshold_30min:
                penalty_points = 1.0
                penalty_msg = f"‼️**Thông báo nghỉ của bạn được ghi nhận, tuy nhiên yêu cầu này được tạo sau 30p trước khi ca làm bắt đầu nên bạn bị trừ [- {penalty_points}] điểm ý thức đi làm.**\n"

        _log_leave_record(message, "leave", target_shift, None, message.content, penalty_points, target_date)
        if penalty_points > 0:
            return (f"{penalty_msg}{VIOLATION_FOOTER}", summary)
        else:
            return ("✅ **Thông báo nghỉ của bạn đã được ghi nhận, vui lòng chủ động sắp xếp công việc trong thời gian nghỉ để tránh ảnh hưởng tới tiến độ công việc chung**", summary)

    return (None, None)


# ============================================
# RUN BOT
# ============================================

if __name__ == "__main__":
    print("🤖 Đang khởi động Discord Birthday Bot...")
    print("─" * 50)

    # config.py đã raise nếu thiếu BOT_TOKEN / BIRTHDAY_CHANNEL_ID
    bot.run(config.BOT_TOKEN)
