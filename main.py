import os
import discord
from discord.ext import commands
from discord import app_commands
import asyncio
from dotenv import load_dotenv
from game.room import Room
from game.controller import run_game_loop
import time
import random

# --- KHỞI TẠO BOT ---
load_dotenv()
intents = discord.Intents.default()
intents.members = True
intents.message_content = True 

class MixiBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)
        self.rooms = {} # {channel_id: Room}

    async def setup_hook(self):
        print("⚙️ [DATABASE]: Kết nối MySQL...")
        from utils.db import init_db
        await init_db()
        print("⚙️ [COMMANDS]: Đồng bộ Slash Commands...")
        await self.tree.sync()
        print("✅ [SYSTEM]: Bot đã sẵn sàng!")

    async def on_message(self, message):
        if message.author.bot: return
        room = self.rooms.get(message.channel.id)
        if room and room.is_started:
            p = room.players.get(message.author.id)
            if p:
                if not p.is_alive:
                    try:
                        await message.delete()
                        await message.channel.send(f"👻 **{message.author.display_name}**, bạn đã bay màu, đừng phím nhé!", delete_after=3)
                    except: pass
                    return
                if message.author.id in room.current_mutes:
                    try:
                        await message.delete()
                        await message.channel.send(f"🤐 **{message.author.display_name}**, bạn đang bị cấm khẩu lượt này!", delete_after=3)
                    except: pass
                    return
        await self.process_commands(message)

bot = MixiBot()

# --- NHÓM LỆNH CỘNG ĐỒNG ---

@bot.tree.command(name="daily", description="Nhận Tày Coins hằng ngày (24h Cooldown)")
async def daily(interaction: discord.Interaction):
    await interaction.response.defer()
    from utils.db import claim_daily
    success, reward, streak, wait_time = claim_daily(interaction.user.id)
    
    if success:
        await interaction.followup.send(f"🎁 **QUÀ TẶNG:** Idol **{interaction.user.display_name}** đã nhận được **{reward} Coins**!\n🔥 **Chuỗi điểm danh:** {streak} ngày.")
    else:
        hours = int(wait_time // 3600)
        minutes = int((wait_time % 3600) // 60)
        await interaction.followup.send(f"❌ Bạn đã nhận quà rồi! Hãy quay lại sau **{hours}h {minutes}m** nữa.\n🔥 **Chuỗi hiện tại:** {streak} ngày.", ephemeral=True)

@bot.tree.command(name="stats", description="Xem hồ sơ cá nhân của idol")
async def stats(interaction: discord.Interaction, member: discord.Member = None):
    await interaction.response.defer()
    from utils.db import get_user_stats
    target = member or interaction.user
    stats_res, fav = get_user_stats(target.id)
    
    embed = discord.Embed(title=f"💳 HỒ SƠ IDOL: {target.display_name}", color=0x3498db)
    embed.set_thumbnail(url=target.display_avatar.url)
    
    if not stats_res:
        embed.description = "Idol này mới gia nhập stream, chưa có dữ liệu thi đấu!"
        embed.add_field(name="💰 Tày Coins", value="0", inline=True)
        embed.add_field(name="⭐ Cấp độ", value="1", inline=True)
    else:
        name, wins, games, kills, saves, exp, level, coins, evil, survival = stats_res
        win_rate = (wins / games * 100) if games > 0 else 0
        embed.add_field(name="⭐ Cấp độ", value=f"Lv.{level} ({exp} EXP)", inline=True)
        embed.add_field(name="💰 Tày Coins", value=f"{coins} 🌾", inline=True)
        embed.add_field(name="🕹️ Trận đấu", value=f"{games} ({win_rate:.1f}% thắng)", inline=True)
        embed.add_field(name="💀 Kills/Saves", value=f"{kills}/{saves}", inline=True)
        embed.add_field(name="🛡️ Sống sót", value=f"{survival} lần", inline=True)
        if fav: embed.add_field(name="🃏 Vai sở trường", value=f"🎭 **{fav[0]}** ({fav[1]} trận)", inline=False)
        
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="top", description="Bảng xếp hạng các idol MixiCity")
@app_commands.choices(category=[
    app_commands.Choice(name="⭐ Cấp độ (EXP)", value="exp"),
    app_commands.Choice(name="🏆 Số trận thắng", value="wins"),
    app_commands.Choice(name="🎭 Chuyên gia Phe Ác", value="evil"),
    app_commands.Choice(name="🛡️ Vua Sống Sót", value="survive")
])
async def top(interaction: discord.Interaction, category: str = "exp"):
    await interaction.response.defer()
    from utils.db import get_leaderboard
    data = get_leaderboard(category)
    titles = {"exp": "⭐ TOP LEVEL", "wins": "🏆 TOP CHIẾN THẦN", "evil": "🎭 TOP PHE ÁC", "survive": "🛡️ TOP SỐNG SÓT"}
    
    embed = discord.Embed(title=titles.get(category, "BẢNG XẾP HẠNG"), color=0xf1c40f)
    desc = ""
    for i, row in enumerate(data, 1):
        medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"#{i}"
        desc += f"{medal} **{row[0]}** — `{row[1]}`\n"
    embed.description = desc or "Chưa có dữ liệu!"
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="shop", description="Mở cửa hàng vật phẩm")
async def shop(interaction: discord.Interaction):
    await interaction.response.defer()
    from game.ui import ShopView
    shop_data = {
        "doi_van": {"name": "🃏 Thẻ Đổi Vận", "price": 500, "desc": "Tăng tỷ lệ nhận Role xịn trong trận tới."},
        "bao_hiem": {"name": "🛡️ Thẻ Bảo Hiểm", "price": 300, "desc": "Giảm 50% EXP bị mất khi thua."}
    }
    view = ShopView(interaction.user.id, shop_data)
    embed = discord.Embed(title="🛒 CỬA HÀNG MIXICITY 2026", color=0xe91e63)
    for k, v in shop_data.items():
        embed.add_field(name=v['name'], value=f"Giá: {v['price']} Coins\n*{v['desc']}*", inline=False)
    await interaction.followup.send(embed=embed, view=view)

@bot.tree.command(name="bag", description="Xem túi đồ cá nhân")
async def bag(interaction: discord.Interaction):
    await interaction.response.defer()
    from utils.db import get_inventory
    from game.ui import BagView
    inventory = get_inventory(interaction.user.id)
    view = BagView(bot, interaction.user.id, inventory)
    await interaction.followup.send(embed=view.embed, view=view)

@bot.tree.command(name="tasks", description="Xem nhiệm vụ hằng ngày")
async def tasks_cmd(interaction: discord.Interaction):
    await interaction.response.defer()
    from utils.db import get_or_create_tasks
    from game.ui import TaskView
    tasks = get_or_create_tasks(interaction.user.id)
    view = TaskView(interaction.user.id, tasks)
    embed = discord.Embed(title="📋 NHIỆM VỤ HẰNG NGÀY", description="Hoàn thành thử thách để nhận Coins và EXP!", color=0x9b59b6)
    for t_type, target, curr, r_coins, r_exp, claimed in tasks:
        status = "✅ Đã nhận" if claimed else (f"⭐ Sẵn sàng ({curr}/{target})" if curr >= target else f"⏳ Tiến độ: {curr}/{target}")
        t_name = {"win_good": "Thắng Phe Tốt", "win_evil": "Thắng Phe Ác", "kill_count": "Kẻ Phản Diện", "save_count": "Người Hùng", "play_games": "Cày Thuê"}.get(t_type, t_type)
        embed.add_field(name=t_name, value=f"{status}\nThưởng: {r_coins} Coins", inline=False)
    await interaction.followup.send(embed=embed, view=view)

@bot.tree.command(name="help", description="Xem hướng dẫn chơi")
async def help_cmd(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    from game.ui import HelpView
    embed = discord.Embed(title="📚 CẨM NANG MIXI-CITY 2026", color=0x2ecc71)
    embed.add_field(name="🛠️ LỆNH CƠ BẢN", value="• **/create**: Tạo phòng.\n• **/daily**: Nhận quà.\n• **/stats**: Xem hồ sơ.\n• **/top**: BXH.\n• **/shop**: Cửa hàng.\n• **/bag**: Túi đồ.\n• **/tasks**: Nhiệm vụ.", inline=False)
    embed.set_footer(text="Bấm nút bên dưới để xem chi tiết!")
    await interaction.followup.send(embed=embed, view=HelpView(), ephemeral=True)

# --- QUẢN LÝ GAME ---

@bot.tree.command(name="create", description="Tạo phòng stream")
async def create(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild
    category = discord.utils.get(guild.categories, name="GAME MA SOI")
    if not category: category = await guild.create_category("GAME MA SOI")
    channel_name = f"mixicity-{interaction.user.display_name.lower().replace(' ', '-')}"
    channel = await guild.create_text_channel(channel_name, category=category)
    room = Room(channel.id, interaction.user.id)
    bot.rooms[channel.id] = room
    room.add_player(interaction.user.id, interaction.user.display_name)
    await interaction.followup.send(f"✅ Đã tạo tại {channel.mention}!", ephemeral=True)
    from game.ui import LobbyView
    view = LobbyView(room, bot)
    embed = discord.Embed(title="🎬 PHÒNG STREAM MIXI-CITY 2026", color=0x3498db)
    embed.description = f"**Host:** {interaction.user.mention}\n\nĐang đợi các idol khác tham gia vào stream..."
    embed.add_field(name="Idol on-stream (1/10)", value=f"⏳ **{interaction.user.display_name}**", inline=False)
    
    if os.path.exists("assets/img/poster.png"):
        file = discord.File("assets/img/poster.png", filename="poster.png")
        embed.set_image(url="attachment://poster.png")
        await channel.send(file=file, embed=embed, view=view)
    else:
        await channel.send(embed=embed, view=view)

@bot.tree.command(name="delete", description="Xóa phòng (Host)")
async def delete_room(interaction: discord.Interaction):
    room = bot.rooms.get(interaction.channel_id)
    if not room or interaction.user.id != room.host_id: return await interaction.response.send_message("❌!", ephemeral=True)
    if interaction.channel_id in bot.rooms: del bot.rooms[interaction.channel_id]
    await interaction.channel.delete()

if __name__ == "__main__":
    bot.run(os.getenv("BOT_TOKEN"))
