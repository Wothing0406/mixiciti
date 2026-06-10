import discord
import random
import asyncio
from discord.ui import View, Button, Select

# --- LOBBY VIEW ---
class LobbyView(View):
    def __init__(self, room, bot):
        super().__init__(timeout=None)
        self.room = room
        self.bot = bot

    def get_updated_embed(self, message):
        ready_count = len(self.room.ready_players)
        display_ready = ready_count
        if self.room.host_id not in self.room.ready_players: display_ready += 1
        total_players = len([p for p in self.room.players if p >= 10000])
        player_list = []
        for p_id, p in self.room.players.items():
            status = "✅" if (p_id in self.room.ready_players or p_id < 10000 or p_id == self.room.host_id) else "⏳"
            player_list.append(f"{status} **{p.name}**")
        player_str = "\n".join(player_list) or "Đang chờ Idol tham gia stream..."
        
        embed = message.embeds[0].copy()
        embed.set_field_at(0, name=f"Idol đang on-stream ({len(self.room.players)}/10)", value=player_str, inline=False)
        embed.description = f"🎬 **Host:** <@{self.room.host_id}>\n🎭 **Persona:** {self.room.persona['name']}\n\n*Trò chơi sẽ bắt đầu khi mọi người sẵn sàng!*"
        embed.set_footer(text=f"Trạng thái: {display_ready}/{total_players} Idol đã sẵn sàng • Mixi-City 2026")
        return embed

    async def update_lobby(self, interaction: discord.Interaction):
        embed = self.get_updated_embed(interaction.message)
        if interaction.response.is_done():
            await interaction.message.edit(embed=embed, view=self)
        else:
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="THAM GIA STREAM", style=discord.ButtonStyle.primary, custom_id="join_btn", row=0)
    async def join(self, interaction: discord.Interaction, button: Button):
        if interaction.user.id in self.room.players:
            return await interaction.response.send_message("Bạn đã có mặt trên stream rồi!", ephemeral=True)
        if len(self.room.players) >= 10:
            return await interaction.response.send_message("Phòng stream đã đầy!", ephemeral=True)
        if self.room.add_player(interaction.user.id, interaction.user.display_name):
            embed = self.get_updated_embed(interaction.message)
            await interaction.response.edit_message(embed=embed, view=self)
            await interaction.followup.send(f"🎬 Chào mừng idol **{interaction.user.display_name}**!", ephemeral=True)

    @discord.ui.button(label="SẴN SÀNG", style=discord.ButtonStyle.green, custom_id="ready_btn", row=0)
    async def ready(self, interaction: discord.Interaction, button: Button):
        p_id = interaction.user.id
        if p_id not in self.room.players: return await interaction.response.send_message("Hãy bấm Tham Gia trước!", ephemeral=True)
        if p_id == self.room.host_id: return await interaction.response.send_message("Host mặc định sẵn sàng!", ephemeral=True)
        if p_id in self.room.ready_players: self.room.ready_players.remove(p_id)
        else: self.room.ready_players.add(p_id)
        
        embed = self.get_updated_embed(interaction.message)
        await interaction.response.edit_message(embed=embed, view=self)
        await interaction.followup.send("✅ Đã cập nhật trạng thái sẵn sàng!", ephemeral=True)

    @discord.ui.button(label="BẮT ĐẦU (Host)", style=discord.ButtonStyle.blurple, custom_id="start_btn", row=1)
    async def start(self, interaction: discord.Interaction, button: Button):
        if interaction.user.id != self.room.host_id: return await interaction.response.send_message("Chỉ Host mới có quyền!", ephemeral=True)
        real_players_no_host = [p_id for p_id in self.room.players if p_id >= 10000 and p_id != self.room.host_id]
        not_ready = [p_id for p_id in real_players_no_host if p_id not in self.room.ready_players]
        if not_ready:
            names = ", ".join([self.room.players[pid].name for pid in not_ready])
            return await interaction.response.send_message(f"❌ Idol chưa sẵn sàng: **{names}**", ephemeral=True)
        if len(self.room.players) < 5: return await interaction.response.send_message("Cần tối thiểu 5 người!", ephemeral=True)
        self.room.ready_players.add(self.room.host_id)
        if self.room.start_game():
            from .ui import RevealView
            from .controller import send_as_gm, run_game_loop
            start_embed = discord.Embed(title=f"🎬 STREAM CỦA {self.room.persona['name'].upper()} BẮT ĐẦU!", description="🔥 Thẻ bài đã được phát! Click để xem vai trò.", color=0xff0000)
            await interaction.response.send_message("🚀 Khởi động stream...", ephemeral=True)
            await send_as_gm(self.room, interaction.channel, bot=self.bot, embed=start_embed, view=RevealView(self.room))
            asyncio.create_task(run_game_loop(self.bot, interaction.channel, self.room))

    @discord.ui.button(label="THÊM BOT (Host)", style=discord.ButtonStyle.gray, custom_id="add_bot_btn", row=1)
    async def add_bot(self, interaction: discord.Interaction, button: Button):
        if interaction.user.id != self.room.host_id: return
        bot_names = ["Độ Mixi", "Phúc Du", "Nhism", "QNT", "Rambo"]
        bot_id = random.randint(1000, 9999)
        if self.room.add_player(bot_id, f"[BOT] {random.choice(bot_names)}"):
            embed = self.get_updated_embed(interaction.message)
            await interaction.response.edit_message(embed=embed, view=self)
            await interaction.followup.send(f"🤖 Đã thêm Bot vào stream!", ephemeral=True)

    @discord.ui.button(label="VẬT PHẨM", style=discord.ButtonStyle.secondary, custom_id="use_item_btn", row=2)
    async def use_item(self, interaction: discord.Interaction, button: Button):
        from utils.db import get_inventory, use_item
        items = get_inventory(interaction.user.id)
        if not items: return await interaction.response.send_message("🎒 Trống rỗng!", ephemeral=True)
        view = View(timeout=30)
        options = [discord.SelectOption(label=i, value=i) for i, q in items if i in ["doi_van", "bao_hiem"]]
        if not options: return await interaction.response.send_message("🎒 Không có vật phẩm khả dụng!", ephemeral=True)
        select = Select(placeholder="Chọn vật phẩm...", options=options)
        async def select_callback(sel_inter: discord.Interaction):
            if use_item(sel_inter.user.id, select.values[0]): await sel_inter.response.send_message("✅ Đã dùng!", ephemeral=True)
        select.callback = select_callback
        view.add_item(select)
        await interaction.response.send_message("🎁 Vật phẩm:", view=view, ephemeral=True)

    @discord.ui.button(label="RỜI PHÒNG", style=discord.ButtonStyle.danger, custom_id="leave_btn", row=2)
    async def leave(self, interaction: discord.Interaction, button: Button):
        p_id = interaction.user.id
        if p_id in self.room.players:
            if self.room.is_started: self.room.players[p_id].is_alive = False
            self.room.remove_player(p_id)
            
            # KIỂM TRA: Nếu không còn người thật -> Xóa phòng luôn
            human_players = [pid for pid in self.room.players if pid >= 10000]
            if not human_players:
                if interaction.channel_id in self.bot.rooms:
                    del self.bot.rooms[interaction.channel_id]
                try: await interaction.channel.delete()
                except: pass
                return

            await self.update_lobby(interaction)
            await interaction.followup.send("👋 Bye idol!", ephemeral=True)

class RevealView(View):
    def __init__(self, room):
        super().__init__(timeout=None)
        self.room = room

    @discord.ui.button(label="XEM VAI TRÒ CỦA BẠN", style=discord.ButtonStyle.danger, custom_id="reveal_role_btn")
    async def view_role(self, interaction: discord.Interaction, button: Button):
        from .roles import Faction
        p = self.room.players.get(interaction.user.id)
        if not p: return await interaction.response.send_message("Bạn không có trong trận này!", ephemeral=True)
        
        role_img_path = self.room.role_assets.get(p.role.name, "assets/img/roles/dan_lang.png")
        desc = f"**Kỹ năng:** {p.role.power_desc}"
        
        if p.role.faction == Faction.EVIL:
            teammates = [tp.name for tid, tp in self.room.players.items() if tp.role and tp.role.faction == Faction.EVIL and tid != p.user_id]
            if teammates: desc += f"\n\n🔥 **ĐỒNG ĐỘI (Phe Ác):** {', '.join(teammates)}"
            else: desc += "\n\n🔥 **ĐỒNG ĐỘI:** Bạn là Kẻ Báo Đời duy nhất trong stream này!"
        
        embed = discord.Embed(title=f"🎭 VAI TRÒ: {p.role.name}", description=desc, color=0x3498db)
        import os
        if os.path.exists(role_img_path):
            filename = os.path.basename(role_img_path)
            embed.set_thumbnail(url=f"attachment://{filename}")
            await interaction.response.send_message(file=discord.File(role_img_path, filename=filename), embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, ephemeral=True)

class CheckResultView(View):
    def __init__(self, room):
        super().__init__(timeout=60)
        self.room = room

    @discord.ui.button(label="XEM THÔNG TIN CỦA BẠN", style=discord.ButtonStyle.success, custom_id="check_result_btn")
    async def view_result(self, interaction: discord.Interaction, button: Button):
        msgs = self.room.night_results.get(interaction.user.id, [])
        if msgs:
            content = "\n".join(msgs)
            await interaction.response.send_message(f"📩 **THÔNG TIN BÍ MẬT:**\n{content}", ephemeral=True)
        else:
            await interaction.response.send_message("🎭 Bạn không có thông tin bí mật nào mới.", ephemeral=True)

# --- GAMEPLAY COMPONENTS ---
class ActionSelect(Select):
    def __init__(self, room, players, actor_id):
        self.room = room
        self.actor_id = actor_id
        options = [discord.SelectOption(label=p.name, value=str(p.user_id)) for p in players.values() if p.is_alive and p.user_id != actor_id]
        super().__init__(placeholder="Chọn mục tiêu...", options=options)
    async def callback(self, interaction: discord.Interaction):
        target_id = int(self.values[0])
        target = self.room.players.get(target_id)
        
        if not target or not target.is_alive:
            return await interaction.response.edit_message(content="❌ **LỖI:** Mục tiêu này đã bay màu hoặc không còn trong stream!", view=None)
            
        target_name = target.name
        self.room.actions[self.actor_id] = {"target": target_id}
        
        actor_player = self.room.players[self.actor_id]
        actor_role = actor_player.role.name
        msg = f"🎯 Đã xác nhận mục tiêu: **{target_name}**!"
        
        # CHẶN BẢO VỆ 2 ĐÊM LIÊN TIẾP
        if actor_role == "Tộc Trưởng" and actor_player.last_target_id == target_id:
            return await interaction.response.edit_message(content=f"❌ **LỖI:** Bạn không thể bảo vệ **{target_name}** hai đêm liên tiếp!", view=None)
            
        if actor_role == "Tộc Trưởng":
            actor_player.last_target_id = target_id
            msg = f"🛡️ **THÀNH CÔNG:** Bạn đã chọn bảo vệ **{target_name}** đêm nay!"
        elif actor_role == "Trưởng Ban Check Var": msg = f"🔍 **THÀNH CÔNG:** Bạn đã chọn Check Var idol **{target_name}**. Kết quả sẽ có vào sáng mai!"
        elif actor_role == "Chiến Thần Mỏ Hỗn": msg = f"💀 **THÀNH CÔNG:** Bạn đã nhắm mục tiêu 'đăng xuất' idol **{target_name}**!"
        elif actor_role == "Reviewer 'Có Tâm'": msg = f"✍️ **THÀNH CÔNG:** Bạn đã chọn 'Review' idol **{target_name}**, họ sẽ mất quyền vote sáng mai!"
        elif actor_role == "Giang Hồ Mạng": msg = f"🤐 **THÀNH CÔNG:** Bạn đã chọn va chạm với **{target_name}**, họ sẽ bị cấm khẩu sáng mai!"
        elif actor_role == "Hacker Lương Sơn": msg = f"💻 **THÀNH CÔNG:** Bạn đã chọn hack profile của **{target_name}**!"
        elif actor_role == "Streamer Hết Thời": msg = f"💥 **THÀNH CÔNG:** Bạn đã chọn spam donate vào idol **{target_name}**!"
        
        await interaction.response.edit_message(content=msg, view=None)

class MultiActionSelect(Select):
    def __init__(self, room, players, actor_id, min_vals=2, max_vals=2):
        self.room = room
        self.actor_id = actor_id
        options = [discord.SelectOption(label=p.name, value=str(p.user_id)) for p in players.values() if p.is_alive and p.user_id != actor_id]
        super().__init__(placeholder=f"Chọn {min_vals} mục tiêu...", options=options, min_values=min_vals, max_values=max_vals)
    async def callback(self, interaction: discord.Interaction):
        target_ids = [int(v) for v in self.values]
        target_names = [self.room.players[tid].name for tid in target_ids]
        self.room.actions[self.actor_id] = {"targets": target_ids}
        
        actor_role = self.room.players[self.actor_id].role.name
        msg = f"✅ Đã xác nhận các mục tiêu: **{', '.join(target_names)}**!"
        if actor_role == "Pháp Sư 36": msg = f"🌀 **THÀNH CÔNG:** Bạn đã chọn tráo đổi số phiếu giữa **{target_names[0]}** và **{target_names[1]}**!"
        elif actor_role == "Vũ 'Báo'": msg = f"🤡 **THÀNH CÔNG:** Bạn đã chọn 'báo' idol **{target_names[0]}**, chuyển mục tiêu kỹ năng của họ sang **{target_names[1]}**!"
        
        await interaction.response.edit_message(content=msg, view=None)

class ActionView(View):
    def __init__(self, room, players, actor_id):
        super().__init__(timeout=60)
        self.room = room
        self.actor_id = actor_id
        p = room.players[actor_id]
        role_name = p.role.name
        
        if role_name == "An Thuyên":
            btn = Button(label="🛡️ KÍCH HOẠT LÁ CHẮN (Xóa Vote)", style=discord.ButtonStyle.primary)
            btn.callback = self.an_thuyen_callback
            self.add_item(btn)
        elif role_name in ["Pháp Sư 36", "Vũ 'Báo'"]:
            self.add_item(MultiActionSelect(room, players, actor_id))
        else:
            self.add_item(ActionSelect(room, players, actor_id))

    async def an_thuyen_callback(self, interaction: discord.Interaction):
        self.room.actions[self.actor_id] = {"target": self.actor_id}
        await interaction.response.edit_message(content="🛡️ **LÁ CHẮN KÍCH HOẠT:** Mọi phiếu vote lên bạn ngày mai sẽ vô hiệu!", view=None)

    @discord.ui.button(label="BỎ QUA LƯỢT", style=discord.ButtonStyle.gray, row=1)
    async def skip_callback(self, interaction: discord.Interaction, button: Button):
        self.room.actions[self.actor_id] = {"target": None}
        await interaction.response.edit_message(content="🏳️ Bạn đã chọn bỏ qua lượt đêm nay.", view=None)

class ActionOpenerView(View):
    def __init__(self, room):
        super().__init__(timeout=None)
        self.room = room
    @discord.ui.button(label="Dùng Kỹ Năng", style=discord.ButtonStyle.danger)
    async def open_actions(self, interaction: discord.Interaction, button: Button):
        p_id = interaction.user.id
        p = self.room.players.get(p_id)
        if not p or not p.is_alive: return await interaction.response.send_message("Bạn đã bay màu hoặc không tham gia!", ephemeral=True)
        await interaction.response.send_message("🎯 **BẢNG KỸ NĂNG:**", view=ActionView(self.room, self.room.players, p_id), ephemeral=True)

class VoteOpenerView(View):
    def __init__(self, room):
        super().__init__(timeout=None)
        self.room = room
    @discord.ui.button(label="🗳️ MỞ BẢNG VOTE", style=discord.ButtonStyle.danger)
    async def open_vote(self, interaction: discord.Interaction, button: Button):
        p = self.room.players.get(interaction.user.id)
        if not p or not p.is_alive: return await interaction.response.send_message("Bạn không có quyền vote!", ephemeral=True)
        
        # Hiện bảng vote riêng tư (Ephemeral)
        await interaction.response.send_message(
            "👇 **CHỌN IDOL BẠN MUỐN KICK:**\n(Tên của bạn đã được ẩn khỏi danh sách)",
            view=VoteView(self.room, self.room.players, interaction.user.id),
            ephemeral=True
        )

class VoteView(View):
    def __init__(self, room, players, voter_id):
        super().__init__(timeout=60)
        self.room = room
        self.voter_id = voter_id
        
        count = 0
        for p_id, p in players.items():
            if p.is_alive and p_id != voter_id:
                btn = Button(label=p.name, style=discord.ButtonStyle.secondary, row=count // 5)
                btn.callback = self.make_callback(p_id)
                self.add_item(btn)
                count += 1
        
        # self.add_item(Button(label="🗳️ BỎ QUA VOTE", style=discord.ButtonStyle.gray, row=4, custom_id="skip_vote"))
        
    def make_callback(self, tid):
        async def callback(interaction: discord.Interaction):
            self.room.votes[interaction.user.id] = tid
            await interaction.response.edit_message(content=f"✅ Bạn đã chọn kick idol **{self.room.players[tid].name}**!", view=None)
        return callback

    @discord.ui.button(label="🗳️ BỎ QUA VOTE", style=discord.ButtonStyle.gray, row=4)
    async def skip_vote(self, interaction: discord.Interaction, button: Button):
        self.room.votes[interaction.user.id] = "skip"
        await interaction.response.edit_message(content="🏳️ Bạn đã chọn bỏ qua lượt vote này.", view=None)

class TaskView(View):
    def __init__(self, user_id, tasks):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.tasks = tasks
        self.create_items()

    def create_items(self):
        self.clear_items()
        if not self.tasks: return
        
        options = []
        for t_type, target, curr, r_coins, r_exp, claimed in self.tasks:
            status = "✅" if claimed else ("⭐" if curr >= target else "⏳")
            t_name = {
                "win_good": "Thắng Phe Chính Nghĩa",
                "win_evil": "Thắng Phe Độc Hại",
                "kill_count": "Kẻ Phản Diện (Giết idol)",
                "save_count": "Người Hùng (Cứu idol)",
                "play_games": "Idol Cần Mẫn (Chơi game)"
            }.get(t_type, t_type)
            
            label = f"{status} {t_name} ({curr}/{target})"
            options.append(discord.SelectOption(label=label, value=t_type, description=f"Thưởng: {r_coins} Coins, {r_exp} EXP"))
            
        if options:
            select = Select(placeholder="Chọn nhiệm vụ để nhận thưởng...", options=options)
            select.callback = self.claim_callback
            self.add_item(select)
        
        btn_refresh = Button(label="LÀM MỚI TIẾN ĐỘ", style=discord.ButtonStyle.secondary)
        btn_refresh.callback = self.refresh_callback
        self.add_item(btn_refresh)

    async def refresh_callback(self, interaction: discord.Interaction):
        from utils.db import get_or_create_tasks
        self.tasks = get_or_create_tasks(self.user_id)
        self.create_items()
        
        embed = interaction.message.embeds[0]
        embed.clear_fields()
        for t_type, target, curr, r_coins, r_exp, claimed in self.tasks:
            status = "✅ Đã nhận" if claimed else (f"⭐ Sẵn sàng ({curr}/{target})" if curr >= target else f"⏳ Tiến độ: {curr}/{target}")
            t_name = {
                "win_good": "Thắng Phe Chính Nghĩa",
                "win_evil": "Thắng Phe Độc Hại",
                "kill_count": "Kẻ Phản Diện (Giết idol)",
                "save_count": "Người Hùng (Cứu idol)",
                "play_games": "Idol Cần Mẫn (Chơi game)"
            }.get(t_type, t_type)
            embed.add_field(name=t_name, value=f"{status}\nThưởng: {r_coins} Coins, {r_exp} EXP", inline=False)
            
        await interaction.response.edit_message(embed=embed, view=self)

    async def claim_callback(self, interaction: discord.Interaction):
        from utils.db import claim_task_reward
        t_type = interaction.data['values'][0]
        success, msg = claim_task_reward(self.user_id, t_type)
        if success:
            await interaction.response.send_message(msg, ephemeral=True)
            # Tự động refresh sau khi nhận thưởng
            await self.refresh_callback(interaction)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

class ReadyView(View):
    def __init__(self, room):
        super().__init__(timeout=None)
        self.room = room
    @discord.ui.button(label="SẴN SÀNG (Bỏ qua chờ)", style=discord.ButtonStyle.green)
    async def ready(self, interaction: discord.Interaction, button: Button):
        p = self.room.players.get(interaction.user.id)
        if not p or not p.is_alive: return await interaction.response.send_message("Bạn không được phép!", ephemeral=True)
        self.room.ready_players.add(interaction.user.id)
        await interaction.response.send_message("✅ Xong!", ephemeral=True)

# --- HELP & SHOP COMPONENTS ---

class HelpView(View):
    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(label="🎭 CÁC VAI TRÒ", style=discord.ButtonStyle.primary)
    async def roles_info(self, interaction: discord.Interaction, button: Button):
        from .roles import ROLES
        embed = discord.Embed(title="🎭 DANH SÁCH VAI TRÒ MIXI-CITY", color=0x3498db)
        for r in ROLES.values():
            embed.add_field(name=f"{r.name} ({r.faction.value})", value=f"*{r.description}*\n**Kỹ năng:** {r.power_desc}", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🎮 CÁCH CHƠI & PHE PHÁI", style=discord.ButtonStyle.success)
    async def gameplay_info(self, interaction: discord.Interaction, button: Button):
        embed = discord.Embed(title="🎮 CẨM NANG SINH TỒN MIXI-CITY", color=0x2ecc71)
        embed.add_field(name="PHE CHÍNH NGHĨA (ANH EM)", value="Thắng khi tiêu diệt hết Phe Độc Hại. Hãy dùng kỹ năng Check Var và sự đoàn kết để tìm ra kẻ báo đời.", inline=False)
        embed.add_field(name="PHE ĐỘC HẠI (ÁC)", value="Thắng khi số lượng Phe Ác >= Phe Tốt. Hãy âm thầm 'đăng xuất' idol mỗi đêm và thao túng dư luận.", inline=False)
        embed.add_field(name="PHE HỖN LOẠN (TRUNG LẬP)", value="Thắng theo mục tiêu riêng (VD: Idol Top Top thắng khi bị vote kick, Thánh Simp thắng khi Crush thắng).", inline=False)
        embed.add_field(name="QUY TRÌNH GAME", value="ĐÊM (Hành động ẩn) -> SÁNG (Bản tin) -> NGÀY (Thảo luận) -> VOTE (Kick idol).", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

class ShopView(View):
    def __init__(self, user_id, shop_data):
        super().__init__(timeout=30)
        self.user_id = user_id
        self.shop_data = shop_data
        
        options = [discord.SelectOption(label=v['name'], value=k, description=f"{v['price']} Coins") for k, v in shop_data.items()]
        select = Select(placeholder="Chọn vật phẩm muốn mua...", options=options)
        select.callback = self.buy_callback
        self.add_item(select)

    async def buy_callback(self, interaction: discord.Interaction):
        from utils.db import buy_item
        item_id = interaction.data['values'][0]
        item = self.shop_data[item_id]
        success, msg = buy_item(self.user_id, item_id, item['price'])
        await interaction.response.send_message(msg, ephemeral=True)

class BagView(View):
    def __init__(self, bot, user_id, inventory):
        super().__init__(timeout=30)
        self.bot = bot
        self.user_id = user_id
        self.inventory = inventory
        self.create_items()
        
    def create_items(self):
        desc = "🎒 **TÚI ĐỒ CỦA BẠN:**\n\n"
        options = []
        if not self.inventory:
            desc += "Trống rỗng... Hãy ghé `/shop` để mua sắm nhé!"
        else:
            for item_id, quantity in self.inventory:
                name = "🃏 Thẻ Đổi Vận" if item_id == "doi_van" else "🛡️ Thẻ Bảo Hiểm" if item_id == "bao_hiem" else item_id
                desc += f"• **{name}**: x{quantity}\n"
                if quantity > 0:
                    options.append(discord.SelectOption(label=f"Dùng {name}", value=item_id))
        
        self.embed = discord.Embed(title="🎒 TÚI ĐỒ IDOL", description=desc, color=0xe67e22)
        if options:
            select = Select(placeholder="Chọn vật phẩm muốn sử dụng...", options=options)
            select.callback = self.use_callback
            self.add_item(select)

    async def use_callback(self, interaction: discord.Interaction):
        from utils.db import use_item
        item_id = interaction.data['values'][0]
        
        # Kiểm tra xem có đang ở trong phòng game nào không
        current_room = None
        for room in self.bot.rooms.values():
            if self.user_id in room.players:
                current_room = room
                break
        
        if not current_room:
            return await interaction.response.send_message("❌ Bạn cần tham gia một phòng game để sử dụng vật phẩm này!", ephemeral=True)
        
        if current_room.is_started:
            return await interaction.response.send_message("❌ Trận đấu đã bắt đầu, không thể dùng vật phẩm bây giờ!", ephemeral=True)

        success, msg = use_item(self.user_id, item_id)
        if success:
            if item_id == "doi_van": current_room.lucky_users.add(self.user_id)
            elif item_id == "bao_hiem": current_room.insured_users.add(self.user_id)
            await interaction.response.send_message(f"✅ {msg}", ephemeral=True)
            # Cập nhật lại giao diện túi đồ
            from utils.db import get_inventory
            self.inventory = get_inventory(self.user_id)
            self.clear_items()
            self.create_items()
            await interaction.edit_original_response(embed=self.embed, view=self)
        else:
            await interaction.response.send_message(f"❌ {msg}", ephemeral=True)
