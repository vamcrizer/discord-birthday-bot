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

# Giờ kiểm tra sinh nhật hàng ngày (24h format)
CHECK_HOUR = 16
CHECK_MINUTE = 50

# Giờ gửi thông báo sinh nhật (24h format)
SEND_HOUR = 16
SEND_MINUTE = 51

# Timezone (Vietnam = UTC+7)
TIMEZONE = "Asia/Ho_Chi_Minh"

