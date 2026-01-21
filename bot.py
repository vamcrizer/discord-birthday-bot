#!/usr/bin/env python3
"""
Discord Birthday Bot
Bot tự động chúc mừng sinh nhật các thành viên theo danh sách JSON.
"""

import json
import random
import os
from pathlib import Path
from datetime import datetime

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


# ============================================
# BIRTHDAY MESSAGES
# ============================================

# Danh sách template lời chúc sinh nhật (dùng chung cho tự động và lệnh !hpbd)
BIRTHDAY_WISHES = [
    "**Hôm nay là sinh nhật {name}!** 🎉\n\n🎈 Chúc bạn một ngày sinh nhật thật vui vẻ và hạnh phúc!\n🌟 Tuổi mới, ước mơ mới, thành công mới!",
    "**Hôm nay là sinh nhật {name}!** 🥳🎊\n\n🎁 Chúc bạn luôn khỏe mạnh, thành công và hạnh phúc!\n💖 Một năm mới tràn đầy niềm vui nhé!",
    "**Hôm nay là sinh nhật {name}!** 🎉✨\n\n🎂 Chúc mừng sinh nhật bạn nhé!\n🌈 Chúc bạn luôn gặp nhiều may mắn và hạnh phúc trong cuộc sống!",
    "**Hôm nay là sinh nhật {name}!** 🎈🎁\n\n🥳 Hy vọng bạn có một ngày thật tuyệt vời!\n🌟 Tuổi mới, thêm nhiều thành công và niềm vui!",
    "**Hôm nay là sinh nhật {name}!** 🎊🌟\n\n🎂 Chúc sinh nhật bạn thật đặc biệt!\n💫 Mọi điều tốt đẹp nhất sẽ đến với bạn!"
]


# ============================================
# HELPER FUNCTIONS
# ============================================

def create_birthday_embed(name: str, avatar_url: str = None):
    """Tạo embed chúc mừng sinh nhật (dùng chung)."""
    wish = random.choice(BIRTHDAY_WISHES).format(name=name)
    
    embed = discord.Embed(
        title="🎂 HAPPY BIRTHDAY! 🎂",
        description=wish,
        color=discord.Color.from_rgb(255, 182, 193)  # Màu hồng pastel
    )
    
    if avatar_url:
        embed.set_thumbnail(url=avatar_url)
    
    return embed


def find_birthday_image(name: str):
    """Tìm ảnh sinh nhật trong folder pic/ theo tên người."""
    pic_folder = Path("pic")
    
    if not pic_folder.exists():
        return None
    
    # Hỗ trợ các định dạng ảnh phổ biến
    extensions = ['.jpg', '.jpeg', '.png', '.gif', '.JPG', '.JPEG', '.PNG', '.GIF']
    
    for ext in extensions:
        image_path = pic_folder / f"{name}{ext}"
        if image_path.exists():
            return str(image_path)
    
    return None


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
    tz = pytz.timezone(config.TIMEZONE)
    today = datetime.now(tz).strftime("%d/%m")
    
    birthday_members = []
    for member in members:
        if member.get("birthday") == today:
            birthday_members.append(member)
    
    return birthday_members


def get_random_message(name: str, discord_id: str = None) -> str:
    """Tạo tin nhắn chúc mừng sinh nhật ngẫu nhiên."""
    if discord_id:
        # Có discord_id → tag trực tiếp user
        template = random.choice(config.BIRTHDAY_MESSAGES_SINGLE)
        mention = f"<@{discord_id}>"
        return template.format(name=name, mention=mention)
    else:
        # Không có discord_id → không tag
        return None


def get_everyone_message(names: list) -> str:
    """Tạo tin nhắn chúc mừng chung cho nhiều người (dùng @everyone)."""
    template = random.choice(config.BIRTHDAY_MESSAGES_EVERYONE)
    names_formatted = "\n".join([f"• **{name}**" for name in names])
    return template.format(names=names_formatted)


# ============================================
# BOT EVENTS
# ============================================

@bot.event
async def on_ready():
    """Khi bot kết nối thành công."""
    print(f"✅ Bot đã kết nối: {bot.user.name} (ID: {bot.user.id})")
    print(f"📅 Kiểm tra sinh nhật lúc {config.CHECK_HOUR:02d}:{config.CHECK_MINUTE:02d}")
    print(f"📨 Gửi thông báo lúc {config.SEND_HOUR:02d}:{config.SEND_MINUTE:02d}")
    print(f"🌏 Timezone: {config.TIMEZONE}")
    print("─" * 50)
    
    # Bắt đầu task kiểm tra sinh nhật
    if not birthday_check.is_running():
        birthday_check.start()


# ============================================
# SCHEDULED TASK
# ============================================

# Biến global lưu danh sách sinh nhật đã check
checked_birthdays = []

@tasks.loop(minutes=1)
async def birthday_check():
    """Task kiểm tra sinh nhật mỗi phút."""
    global checked_birthdays
    tz = pytz.timezone(config.TIMEZONE)
    now = datetime.now(tz)
    
    # Lúc 6:55 - Kiểm tra và chuẩn bị danh sách
    if now.hour == config.CHECK_HOUR and now.minute == config.CHECK_MINUTE:
        birthday_members = get_today_birthdays()
        checked_birthdays = birthday_members
        
        if birthday_members:
            names = [m.get("name", "?") for m in birthday_members]
            print(f"📋 6:55 - Đã kiểm tra: {len(birthday_members)} người sinh nhật hôm nay:")
            for name in names:
                print(f"   • {name}")
        else:
            print(f"📅 6:55 - Không có ai sinh nhật hôm nay.")
    
    # Lúc 7:00 - Gửi thông báo
    elif now.hour == config.SEND_HOUR and now.minute == config.SEND_MINUTE:
        if checked_birthdays:
            await send_birthday_wishes(checked_birthdays)
            checked_birthdays = []  # Reset sau khi gửi


async def send_birthday_wishes(birthday_members):
    """Gửi lời chúc sinh nhật đến các thành viên có sinh nhật hôm nay."""
    channel = bot.get_channel(config.BIRTHDAY_CHANNEL_ID)
    
    if not channel:
        print(f"❌ Không tìm thấy channel ID: {config.BIRTHDAY_CHANNEL_ID}")
        return
    
    if not birthday_members:
        return
    
    print(f"📨 Đang gửi lời chúc cho {len(birthday_members)} người...")
    
    # Gửi lời chúc cho từng người
    for member in birthday_members:
        name = member.get("name", "Bạn")
        
        # Tạo embed đẹp sử dụng hàm chung
        embed = create_birthday_embed(name)
        
        # Tìm ảnh sinh nhật
        image_path = find_birthday_image(name)
        
        try:
            # Gửi với @everyone và ảnh nếu có
            if image_path:
                with open(image_path, 'rb') as f:
                    file = discord.File(f, filename=os.path.basename(image_path))
                    embed.set_image(url=f"attachment://{os.path.basename(image_path)}")
                    await channel.send("@everyone", embed=embed, file=file)
                    print(f"✅ Đã gửi lời chúc kèm ảnh cho: {name}")
            else:
                await channel.send("@everyone", embed=embed)
                print(f"✅ Đã gửi lời chúc cho: {name} (không có ảnh)")
        except Exception as e:
            print(f"❌ Lỗi gửi tin nhắn cho {name}: {e}")



# ============================================
# BOT COMMANDS
# ============================================

@bot.command(name="birthday")
async def check_birthday(ctx):
    """Lệnh kiểm tra ai sinh nhật hôm nay: !birthday"""
    birthday_members = get_today_birthdays()
    
    if not birthday_members:
        await ctx.send("📅 Hôm nay không có ai sinh nhật!")
    else:
        names = [m.get("name", "?") for m in birthday_members]
        await ctx.send(f"🎂 Sinh nhật hôm nay: **{', '.join(names)}**")


@bot.command(name="testbirthday")
@commands.has_permissions(administrator=True)
async def test_birthday(ctx):
    """Lệnh test gửi lời chúc (admin only): !testbirthday"""
    await ctx.send("🔄 Đang kiểm tra và gửi lời chúc sinh nhật...")
    birthday_members = get_today_birthdays()
    await send_birthday_wishes(birthday_members)
    await ctx.send("✅ Hoàn tất kiểm tra!")


@bot.command(name="listbirthdays")
async def list_birthdays(ctx):
    """Lệnh xem danh sách sinh nhật: !listbirthdays"""
    members = load_birthdays()
    
    if not members:
        await ctx.send("📋 Danh sách sinh nhật trống!")
        return
    
    # Sắp xếp theo ngày sinh
    sorted_members = sorted(members, key=lambda x: x.get("birthday", "00/00"))
    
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
    """Lệnh xem sinh nhật sắp tới: !nextbirthday"""
    members = load_birthdays()
    
    if not members:
        await ctx.send("📋 Danh sách sinh nhật trống!")
        return
    
    tz = pytz.timezone(config.TIMEZONE)
    today = datetime.now(tz)
    
    upcoming = []
    for m in members:
        try:
            birthday_str = m.get("birthday", "01/01")
            day, month = map(int, birthday_str.split("/"))
            
            # Tạo ngày sinh nhật năm nay
            birthday_this_year = today.replace(month=month, day=day, hour=0, minute=0, second=0, microsecond=0)
            
            # Nếu đã qua thì lấy năm sau
            if birthday_this_year < today:
                birthday_this_year = birthday_this_year.replace(year=today.year + 1)
            
            days_until = (birthday_this_year - today).days
            upcoming.append((m, days_until))
        except (ValueError, AttributeError):
            continue
    
    if not upcoming:
        await ctx.send("📋 Không tìm thấy sinh nhật sắp tới!")
        return
    
    # Sắp xếp theo số ngày còn lại
    upcoming.sort(key=lambda x: x[1])
    
    # Lấy 5 sinh nhật gần nhất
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
    """
    Lệnh chúc mừng sinh nhật một người: !hpbd @user
    Hoặc slash command: /hpbd @user
    """
    if member is None:
        await ctx.send("❌ Vui lòng tag một người để chúc mừng sinh nhật!\nVí dụ: `!hpbd @username`")
        return
    
    # Tạo embed đẹp sử dụng hàm chung (dùng display_name thay vì mention)
    embed = create_birthday_embed(member.display_name, member.display_avatar.url)
    
    # Thêm mention vào description
    current_desc = embed.description
    embed.description = current_desc.replace(member.display_name, member.mention, 1)
    
    # Tìm ảnh sinh nhật theo display_name
    image_path = find_birthday_image(member.display_name)
    
    try:
        # Gửi với @everyone và ảnh nếu có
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
# RUN BOT
# ============================================

if __name__ == "__main__":
    print("🤖 Đang khởi động Discord Birthday Bot...")
    print("─" * 50)
    
    if not config.BOT_TOKEN or config.BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ LỖI: Bạn chưa cấu hình BOT_TOKEN trong config.py!")
        print("   Vui lòng tạo bot tại: https://discord.com/developers/applications")
    else:
        bot.run(config.BOT_TOKEN)

