# Discord Birthday Bot - Configuration
# Cấu hình bot Discord chúc mừng sinh nhật

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ============================================
# HƯỚNG DẪN CẤU HÌNH:
# 1. Tạo bot tại: https://discord.com/developers/applications
# 2. Lấy BOT_TOKEN từ Bot > Token
# 3. Lấy BIRTHDAY_CHANNEL_ID: Bật Developer Mode trong Discord Settings > Advanced
#    Sau đó click chuột phải vào channel > Copy ID
# 4. Tạo file .env và điền thông tin theo mẫu .env.example
# ============================================

# Token của Discord Bot (lấy từ environment variable)
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN không được tìm thấy trong file .env hoặc environment variables")

# ID của channel sẽ gửi lời chúc sinh nhật (lấy từ environment variable)
BIRTHDAY_CHANNEL_ID = os.getenv("BIRTHDAY_CHANNEL_ID")
if not BIRTHDAY_CHANNEL_ID:
    raise ValueError("BIRTHDAY_CHANNEL_ID không được tìm thấy trong file .env hoặc environment variables")

try:
    BIRTHDAY_CHANNEL_ID = int(BIRTHDAY_CHANNEL_ID)
except ValueError:
    raise ValueError("BIRTHDAY_CHANNEL_ID phải là một số nguyên hợp lệ")

# Dev mode (set to "true" để chạy môi trường dev)
DEV_MODE = os.getenv("DEV_MODE", "false").lower() == "true"

# ID của channel báo nghỉ/muộn (production)
_LEAVE_CHANNEL_ID_PROD = os.getenv("CHECK_ABSENT_VALID_CHANNEL_ID")
# ID của channel báo nghỉ/muộn (dev)
_LEAVE_CHANNEL_ID_DEV = os.getenv("DEV_LEAVE_CHANNEL_ID")

# Chọn channel ID dựa trên môi trường
_leave_channel_raw = _LEAVE_CHANNEL_ID_DEV if DEV_MODE else _LEAVE_CHANNEL_ID_PROD
LEAVE_CHANNEL_ID = None
if _leave_channel_raw:
    try:
        LEAVE_CHANNEL_ID = int(_leave_channel_raw)
    except ValueError:
        LEAVE_CHANNEL_ID = None

# Giờ giới hạn báo nghỉ/muộn/remote (24h format)
# Sáng
MORNING_LATE_DEADLINE_HOUR = 8         # Muộn sáng: trước 8h50
MORNING_LATE_DEADLINE_MINUTE = 50
MORNING_LEAVE_DEADLINE_HOUR = 8        # Nghỉ sáng: trước 8h30
MORNING_LEAVE_DEADLINE_MINUTE = 30
MORNING_REMOTE_DEADLINE_HOUR = 8       # Remote sáng: trước 8h30
MORNING_REMOTE_DEADLINE_MINUTE = 30

# Chiều
AFTERNOON_LATE_DEADLINE_HOUR = 13      # Muộn chiều: trước 13h20
AFTERNOON_LATE_DEADLINE_MINUTE = 20
AFTERNOON_LEAVE_DEADLINE_HOUR = 13     # Nghỉ chiều: trước 13h00
AFTERNOON_LEAVE_DEADLINE_MINUTE = 0
AFTERNOON_REMOTE_DEADLINE_HOUR = 13    # Remote chiều: trước 13h00
AFTERNOON_REMOTE_DEADLINE_MINUTE = 0

# Giờ giới hạn cũ (để tương thích ngược, đặt bằng deadline nghỉ)
MORNING_DEADLINE_HOUR = MORNING_LEAVE_DEADLINE_HOUR
MORNING_DEADLINE_MINUTE = MORNING_LEAVE_DEADLINE_MINUTE
AFTERNOON_DEADLINE_HOUR = AFTERNOON_LEAVE_DEADLINE_HOUR
AFTERNOON_DEADLINE_MINUTE = AFTERNOON_LEAVE_DEADLINE_MINUTE

# Giờ kiểm tra sinh nhật hàng ngày (24h format)
CHECK_HOUR = 9
CHECK_MINUTE = 58

# Giờ gửi thông báo sinh nhật (24h format)
SEND_HOUR = 10
SEND_MINUTE = 00

# Timezone (Vietnam = UTC+7)
TIMEZONE = "Asia/Ho_Chi_Minh"

# Giờ kết thúc làm việc (dùng cho validate ra ngoài)
WORK_END_HOUR = 18
WORK_END_MINUTE = 0

# Giới hạn số ngày tối đa cho phép báo trước
MAX_FUTURE_DAYS = 30


