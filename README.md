# 🎂 Discord Birthday Bot

Bot Discord tự động chúc mừng sinh nhật các thành viên theo danh sách JSON.

## ✨ Tính năng

- 🎉 Tự động gửi lời chúc sinh nhật vào channel được chỉ định
- 📅 Kiểm tra sinh nhật 6:55 sáng, gửi thông báo 7:00 sáng (GMT+7)
- 🎲 Random template lời chúc nhiều mẫu khác nhau
- 👤 Hỗ trợ tag cụ thể (có discord_id) hoặc @everyone (không có discord_id)
- 📋 Xem danh sách sinh nhật và sinh nhật sắp tới

## 🚀 Cài đặt

### 1. Tạo Discord Bot

1. Truy cập [Discord Developer Portal](https://discord.com/developers/applications)
2. Click **New Application** → Đặt tên → Create
3. Vào **Bot** → Click **Add Bot**
4. Copy **Token** (giữ bí mật!)
5. Bật **Privileged Gateway Intents**:
   - ✅ SERVER MEMBERS INTENT
   - ✅ MESSAGE CONTENT INTENT

### 2. Mời Bot vào Server

1. Vào **OAuth2** → **URL Generator**
2. Chọn Scopes: `bot`
3. Chọn Permissions: `Send Messages`, `Read Message History`
4. Copy URL và mở trong trình duyệt để mời bot

### 3. Cấu hình Bot

1. **Sao chép file .env.example thành .env:**
   ```bash
   cp .env.example .env
   ```

2. **Chỉnh sửa file .env và thay đổi:**
   ```env
   BOT_TOKEN=your_bot_token_here        # Token từ bước 1
   BIRTHDAY_CHANNEL_ID=your_channel_id  # ID channel gửi lời chúc
   ```

**Cách lấy Channel ID:**
- Discord Settings → Advanced → Bật **Developer Mode**
- Chuột phải vào channel → **Copy ID**

**⚠️ LƯU Ý QUAN TRỌNG:**
- File `.env` chứa thông tin nhạy cảm, **KHÔNG BAO GIỜ** commit vào Git
- File `.env` đã được thêm vào `.gitignore` để tránh lộ thông tin

### 4. Cập nhật danh sách sinh nhật

Chỉnh sửa file `birthdays.json`:

```json
{
  "members": [
    {
      "name": "Tên hiển thị",
      "birthday": "25/12",
      "discord_id": "123456789012345678"
    },
    {
      "name": "Người khác",
      "birthday": "01/05"
    }
  ]
}
```

**Lưu ý:**
- `discord_id` là **TÙY CHỌN**
  - **Có discord_id**: Bot sẽ tag trực tiếp người đó
  - **Không có discord_id**: Bot sẽ dùng @everyone và liệt kê tên

**Cách lấy Discord ID (nếu muốn tag cụ thể):**
- Bật Developer Mode trong Discord Settings → Advanced
- Chuột phải vào user → **Copy ID**

### 5. Chạy Bot

```bash
# Cài dependencies
pip install -r requirements.txt

# Chạy bot
python bot.py
```

## 📝 Các lệnh

| Lệnh | Mô tả |
|------|-------|
| `!birthday` | Xem ai sinh nhật hôm nay |
| `!listbirthdays` | Xem danh sách tất cả sinh nhật |
| `!nextbirthday` | Xem 5 sinh nhật sắp tới |
| `!testbirthday` | Test gửi lời chúc (admin only) |

## 📁 Cấu trúc thư mục

```
discord-birthday-bot/
├── bot.py           # File chính chạy bot
├── config.py        # Cấu hình (đọc từ .env)
├── .env             # Biến môi trường (không commit)
├── .env.example     # Template file .env
├── .gitignore       # Loại trừ files nhạy cảm
├── birthdays.json   # Danh sách sinh nhật
├── requirements.txt # Dependencies
└── README.md        # Hướng dẫn này
```

## ⚙️ Tùy chỉnh

### Thay đổi giờ kiểm tra và gửi lời chúc

Trong `config.py`:

```python
# Giờ kiểm tra sinh nhật (mặc định 6:55 sáng)
CHECK_HOUR = 6
CHECK_MINUTE = 55

# Giờ gửi thông báo (mặc định 7:00 sáng)
SEND_HOUR = 7
SEND_MINUTE = 0
```

### Thêm template lời chúc

Trong `config.py`, thêm vào `BIRTHDAY_MESSAGES`:

```python
BIRTHDAY_MESSAGES = [
    "🎂 Template mới {name}! {mention}",
    # ... các template khác
]
```

Sử dụng `{name}` và `{mention}` để chèn tên và tag user.

---

Made with ❤️ for Discord communities
