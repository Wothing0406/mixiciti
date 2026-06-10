import discord
import asyncio
import random
import aiohttp
import os
from .engine import resolve_night
from .roles import Faction
from .room import GameState
from utils.db import record_game_result

# --- CẤU HÌNH BOT AVATARS ---
BOT_AVATARS = {
    "Độ Mixi": "assets/img/personas/do_mixi.png",
    "Nhism": "assets/img/personas/nhism.png",
    "QNT": "assets/img/personas/qnt.png",
    "Rambo": "assets/img/personas/rambo.png"
}

# --- GỬI TIN NHẮN HỆ THỐNG ---
async def send_as_gm(room, channel, bot=None, content=None, embed=None, view=None, username=None, avatar_override=None):
    """Gửi tin nhắn dưới tư cách Quản Trò """
    avatar_path = avatar_override or room.persona.get("avatar") or "assets/img/personas/do_mixi.png"
    persona_name = username or room.persona.get("name", "Quản Trò")
    
    file = None
    if os.path.exists(avatar_path):
        file = discord.File(avatar_path, filename="persona.png")
        
    if embed is None:
        embed = discord.Embed(color=0x2b2d31)
        if content:
            embed.description = content
            content = None
    else:
        # Nếu đã có embed, nhưng cũng có content bên ngoài, ta gom vào description để persona gửi luôn
        if content:
            embed.description = f"{content}\n\n{embed.description or ''}"
            content = None
            
    if file:
        embed.set_author(name=persona_name, icon_url="attachment://persona.png")
    else:
        embed.set_author(name=persona_name)

    if file:
        await channel.send(content=content, file=file, embed=embed, view=view)
    else:
        await channel.send(content=content, embed=embed, view=view)

# --- BOT CHAT ---
async def bot_chat(room, channel):
    messages = [
        "Check var đi anh em ơi!", "Tôi nghi idol {target} lắm nhé.", "Game này dễ, phe ác hiện hình rồi.",
        "Đừng kick tôi, tôi là dân lành!", "Ảo thật đấy!", "Sơ hở là báo à?", "Check phẩm hạnh idol {target} đi.",
        "Thôi xong, stream này tàn rồi.", "Cứu tôi với Tộc Trưởng ơi!", "Ai là sói tự thú đi cho nhẹ tội.",
        "Tôi là Check Var, đêm qua tôi soi {target} là người tốt!", "Đừng nghe nó bốc phét, nó là sói đấy!",
        "Idol {target} nhìn mặt uy tín thế kia mà bảo là sói?", "Mỏ hỗn vừa thôi anh em, tập trung vote đi!"
    ]
    alive_players = [p for p in room.players.values() if p.is_alive and p.role]
    bots = [p for p in alive_players if p.user_id < 10000]
    if bots and random.random() < 0.4:
        chosen_bot = random.choice(bots)
        # Lấy avatar cho bot
        raw_name = chosen_bot.name.replace("[BOT] ", "")
        avatar = BOT_AVATARS.get(raw_name)
        
        target = random.choice(alive_players).name
        msg = random.choice(messages).format(target=target)
        await send_as_gm(room, channel, content=msg, username=chosen_bot.name, avatar_override=avatar)

# --- GIAO DIỆN BÀN CHƠI (GAME BOARD) ---
async def send_game_board(room, channel):
    embed = discord.Embed(title="🏟️ TÌNH TRẠNG PHÒNG STREAM", color=0x3498db)
    alive_list = []
    dead_list = []
    
    for p in room.players.values():
        status = f"🟢 **{p.name}**" if p.is_alive else f"💀 ~~{p.name}~~ ({p.role.name if p.role else '?'})"
        if p.is_alive: alive_list.append(status)
        else: dead_list.append(status)
    
    embed.add_field(name=f"✅ ĐANG ON-STREAM ({len(alive_list)})", value="\n".join(alive_list) or "Trống", inline=True)
    if dead_list:
        embed.add_field(name=f"👻 ĐÃ BAY MÀU ({len(dead_list)})", value="\n".join(dead_list) or "Trống", inline=True)
    
    await send_as_gm(room, channel, embed=embed)

# --- VÒNG LẶP GAME CHÍNH ---
async def run_game_loop(bot, channel, room):
    NIGHT_ACTORS = ["Tộc Trưởng", "Trưởng Ban Check Var", "Chiến Thần Mỏ Hỗn", "Hacker Lương Sơn", "Vũ 'Báo'", "Giang Hồ Mạng", "Pháp Sư 36", "Streamer Hết Thời", "Reviewer 'Có Tâm'", "An Thuyên"]

    try:
        # Gửi lời chào của Persona
        await send_as_gm(room, channel, content=room.persona.get("msg", "Trận đấu bắt đầu!"))
        await asyncio.sleep(2)
        
        # GIỚI THIỆU LUẬT CHƠI (GAME INTRO)
        intro_embed = discord.Embed(title="📜 LUẬT CHƠI MIXI-CITY 2026", color=0xf1c40f)
        intro_embed.description = (
            "1. **Ban Đêm:** Các idol âm thầm dùng kỹ năng (Check Var, Bảo kê, Sát thủ...).\n"
            "2. **Buổi Sáng:** Quản trò công bố tin buồn và những diễn biến gay cấn.\n"
            "3. **Thảo Luận:** Hít drama, tìm ra kẻ báo đời trong bộ tộc.\n"
            "4. **Bỏ Phiếu:** Idol nào nhiều phiếu nhất sẽ bị kick khỏi stream!"
        )
        await send_as_gm(room, channel, embed=intro_embed)
        await asyncio.sleep(5)

        # 1. GIAI ĐOẠN LỘ DIỆN
        await channel.send("🎭 **GIAI ĐOẠN LỘ DIỆN:** Các idol có 20 giây để xem thẻ bài của mình!")
        await asyncio.sleep(20)

        while True:
            # --- BAN ĐÊM ---
            room.state = GameState.CHAOS
            from game.ui import ActionOpenerView
            view = ActionOpenerView(room)
            await channel.send("🌙 **MIXICITY LÊN ĐÈN:** Các idol đang âm thầm hành động...\n👉 **Ai có kỹ năng đặc biệt hãy bấm nút bên dưới để bí mật sử dụng (Chỉ bạn mới thấy):**", view=view)
            print(f"DEBUG: [ROOM {channel.id}] Entering Night Phase (40s)...", flush=True)
            await asyncio.sleep(40) # 40s đêm
            print(f"DEBUG: [ROOM {channel.id}] Night Phase ended, resolving actions...", flush=True)

            # 3. GIAI ĐOẠN BẢN TIN SÁNG (RESOLUTION)
            room.state = GameState.RESOLUTION
            await send_game_board(room, channel)
            
            news_embed = discord.Embed(title="🌅 BẢN TIN SÁNG MIXI-CITY", color=0xe67e22)
            morning_quotes = [
                "Một đêm đầy sóng gió tại MixiCity...",
                "Anh em bộ tộc dậy chưa? Drama tới rồi đây!",
                "Sáng sớm đã thấy mùi 'báo' quanh đây rồi.",
                "Đêm qua có ai mất ngủ không nhỉ?",
                "Tín hiệu đường truyền đêm qua có vẻ không ổn định lắm...",
                "Chào buổi sáng! Chuẩn bị tinh thần hít drama nhé."
            ]
            news_embed.description = f"🎭 **{room.persona['name']}:** *\"{random.choice(morning_quotes)}\"*\n\n"
            
            messages, results, mutes, swaps = await resolve_night(room, channel)
            room.current_mutes = mutes
            room.current_swaps = swaps
            room.night_results = results
            if not messages:
                news_embed.description += "🌿 **BÌNH YÊN:** Một đêm không có biến cố nào xảy ra. Các idol vẫn an toàn trên stream!"
            else:
                news_embed.description += "\n".join([f"• {m}" for m in messages])
                
            await send_as_gm(room, channel, embed=news_embed)
            await asyncio.sleep(2)

            # Báo tin nhắn riêng cho idol TẠI ROOM
            from game.ui import CheckResultView
            await channel.send("📨 **HÒM THƯ BÍ MẬT:** Nhấn vào đây để xem mật thư cá nhân của bạn (Check Var, Cấm Khẩu, Báo Đời...):", view=CheckResultView(room))

            # --- BAN NGÀY ---
            room.state = GameState.DEBATE
            print(f"DEBUG: [ROOM {channel.id}] Entering Day Phase (90s)...", flush=True)
            await channel.send("☀️ **HÍT DRAMA:** Các idol có 90 giây để thảo luận và tìm ra kẻ báo đời!")
            for _ in range(3):
                await asyncio.sleep(30)
                await bot_chat(room, channel)

            # --- VOTE ---
            room.state = GameState.VOTE
            from game.ui import VoteOpenerView
            view = VoteOpenerView(room)
            await channel.send("🗳️ **CHECK PHẨM HẠNH:** Đã đến lúc vote kick kẻ tình nghi!", view=view)
            await asyncio.sleep(30)

            # --- KẾT QUẢ VOTE ---
            # Tally votes
            for p in room.players.values(): p.votes_received = 0
            for voter_id, target_id in room.votes.items():
                if f"review_{voter_id}" in room.current_mutes:
                    continue # Bị Reviewer Có Tâm làm mất vote
                if target_id != "skip" and target_id in room.players:
                    room.players[target_id].votes_received += 1
            
            # Kỹ năng An Thuyên
            for p_id, p in room.players.items():
                if p.is_alive and p.role and p.role.name == "An Thuyên":
                    action = room.actions.get(p_id, {})
                    if action.get("target") == p_id:
                        p.votes_received = 0
                        await send_as_gm(room, channel, content=f"🛡️ **LÁ CHẮN:** Idol **{p.name}** đã dùng kỹ năng An Thuyên, miễn nhiễm vote hôm nay!")
                    else:
                        p.votes_received = max(0, p.votes_received - 1)
                        
            # Kỹ năng Pháp Sư 36
            for p_id, p in room.players.items():
                if p.is_alive and p.role and p.role.name == "Pháp Sư 36":
                    action = room.actions.get(p_id, {})
                    targets = action.get("targets")
                    if targets and len(targets) == 2:
                        t1, t2 = targets[0], targets[1]
                        if t1 in room.players and t2 in room.players:
                            room.players[t1].votes_received, room.players[t2].votes_received = room.players[t2].votes_received, room.players[t1].votes_received
                            await send_as_gm(room, channel, content=f"🌀 **PHÉP THUẬT:** Pháp Sư 36 đã tráo đổi số phiếu vote giữa **{room.players[t1].name}** và **{room.players[t2].name}**!")
            
            max_v = 0
            candidates = []
            for p_id, p in room.players.items():
                if p.votes_received > max_v:
                    max_v = p.votes_received
                    candidates = [p_id]
                elif p.votes_received == max_v and max_v > 0:
                    candidates.append(p_id)
            
            if len(candidates) > 1:
                await send_as_gm(room, channel, content="🤝 Kết quả hòa, không ai bị kick.")
            elif candidates:
                killed_id = candidates[0]
                p = room.players[killed_id]
                p.is_alive = False
                await send_as_gm(room, channel, content=f"💀 **KẾT QUẢ:** Idol **{p.name}** đã bị kick với {max_v} phiếu!")
                await send_as_gm(room, channel, content=f"🎭 Vai trò: **{p.role.name if p.role else 'Dân Thường'}**")
                
                if p.role and p.role.name == "Idol Top Top":
                    await handle_end(bot, channel, room, "😱 **IDOL TOP TOP THẮNG CUỘC!**")
                    return

                # Xử lý Thánh Simp chết theo
                for sid, sp in room.players.items():
                    if sp.is_alive and sp.role and sp.role.name == "Thánh Simp":
                        crush_id = room.actions.get(sid, {}).get("target")
                        if crush_id == killed_id:
                            sp.is_alive = False
                            await send_as_gm(room, channel, content=f"💔 **Thánh Simp {sp.name}** đã chết theo Crush!")

            if check_win(room): break
            room.reset_round()

        await handle_end(bot, channel, room)
        
    except Exception as e:
        print(f"Game Error: {e}")
        import traceback
        traceback.print_exc()

# --- KIỂM TRA THẮNG ---
def check_win(room):
    alive = [p for p in room.players.values() if p.is_alive]
    evils = [p for p in alive if p.role and p.role.faction == Faction.EVIL]
    goods = [p for p in alive if p.role and p.role.faction == Faction.GOOD]
    if not evils: return "PHE CHÍNH NGHĨA"
    if len(evils) >= len(goods): return "PHE ĐỘC HẠI"
    return None

# --- KẾT THÚC ---
async def handle_end(bot, channel, room, override_msg=None):
    win_faction = check_win(room)
    msg = override_msg or f"🎉 **{win_faction} THẮNG CUỘC!**"
    
    color = 0x2ecc71 if "CHÍNH NGHĨA" in msg else 0xe74c3c if "ĐỘC HẠI" in msg else 0xf1c40f
    embed = discord.Embed(
        title="🏆 BẢNG VÀNG & BẢNG BÁO MIXI-CITY", 
        description=f"## {msg}\nCuộc stream đã kết thúc, kẻ cười người khóc!",
        color=color
    )
    
    winners_list, losers_list, winners_objs = [], [], []
    mock_msgs = [
        "Chơi thế này thì giải nghệ thôi idol ơi!", "Báo đời là giỏi, chơi bời gì tầm này.",
        "Ảo thật đấy, thua thế này thì chịu rồi.", "Cố gắng mùa sau nhé idol 'báo'.",
        "Kỹ năng hơi 'non', cần nạp thêm Tày Coins nhé.", "Bay màu sớm quá, không kịp hít drama.",
        "Idol này chơi game bằng niềm tin à?"
    ]
    
    for p in room.players.values():
        is_win = False
        if not p.role: continue
        if "CHÍNH NGHĨA" in msg and p.role.faction == Faction.GOOD: is_win = True
        elif "ĐỘC HẠI" in msg and p.role.faction == Faction.EVIL: is_win = True
        elif "IDOL TOP TOP" in msg and p.role.name == "Idol Top Top": is_win = True
        if p.role.name == "Người Tày" and p.is_alive: is_win = True
        
        if p.role.name == "Thánh Simp":
            cid = room.actions.get(p.user_id, {}).get("target")
            if cid and room.players.get(cid) and (
                ("CHÍNH NGHĨA" in msg and room.players[cid].role.faction == Faction.GOOD) or
                ("ĐỘC HẠI" in msg and room.players[cid].role.faction == Faction.EVIL)
            ): is_win = True

        record_game_result(p.user_id, p.name, p.role.name, p.role.faction.value, is_win, p.kills, p.saves, p.is_alive, p.user_id in room.insured_users)
        
        if is_win:
            winners_objs.append(p)
            member = channel.guild.get_member(p.user_id)
            avt_url = member.display_avatar.url if member else "https://i.ibb.co/vH9Z1iT/do_mixi.png"
            winners_list.append(f"⭐ [【AVT】]({avt_url}) **{p.name}** — `{p.role.name}`")
        else:
            mock = random.choice(mock_msgs)
            losers_list.append(f"❌ **{p.name}** (`{p.role.name}`) — *{mock}*")

    if winners_list: embed.add_field(name="🎊 CHIẾN THẦN THẮNG CUỘC", value="\n".join(winners_list), inline=False)
    if losers_list: embed.add_field(name="🤡 GÓC BÁO ĐỜI (THUA CUỘC)", value="\n".join(losers_list), inline=False)

    mvp, max_score = None, -1
    for p in room.players.values():
        score = p.kills + p.saves
        if score > max_score: max_score = score; mvp = p
    
    if mvp and max_score > 0:
        embed.add_field(name="🌟 SIÊU CẤP MVP", value=f"🏆 **{mvp.name}** (Gánh team với {mvp.kills} Kill, {mvp.saves} Save)", inline=False)
        mvp_user = bot.get_user(mvp.user_id)
        if not mvp_user and mvp.user_id > 10000:
            try: mvp_user = await bot.fetch_user(mvp.user_id)
            except: pass
        if mvp_user: embed.set_thumbnail(url=mvp_user.display_avatar.url)

    if os.path.exists("assets/img/chienthang.png"):
        file = discord.File("assets/img/chienthang.png", filename="chienthang.png")
        embed.set_image(url="attachment://chienthang.png")
        await channel.send(file=file, embed=embed)
    else:
        await channel.send(embed=embed)

    await asyncio.sleep(20)
    try:
        if channel.id in bot.rooms: del bot.rooms[channel.id]
        await channel.delete()
    except: pass
