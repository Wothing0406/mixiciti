import asyncio
import random
import time
from typing import Dict, List, Optional
from enum import Enum
from .roles import Role, ROLES, Faction

class GameState(Enum):
    LOBBY = "Sảnh Chờ"
    REVEAL = "Xem Vai Trò"
    CHAOS = "Lên Sóng (Đêm)"
    RESOLUTION = "Bản Tin Sáng"
    DEBATE = "Hít Drama (Ngày)"
    VOTE = "Check Phẩm Hạnh"
    RESULT = "Kết Quả"

class Player:
    def __init__(self, user_id: int, name: str):
        self.user_id = user_id
        self.name = name
        self.role: Optional[Role] = None
        self.is_alive = True
        self.votes_received = 0
        self.kills = 0
        self.saves = 0
        self.last_target_id: Optional[int] = None # Dùng để chặn bảo vệ 1 người 2 đêm liên tiếp

class Room:
    def __init__(self, room_id: int, host_id: int):
        self.room_id = room_id
        self.host_id = host_id
        self.players: Dict[int, Player] = {}
        self.state = GameState.LOBBY
        self.is_started = False
        
        self.votes = {}
        self.actions = {}
        self.ready_players = set()
        self.lucky_users = set()
        self.insured_users = set()
        self.night_results = {}
        
        self.current_mutes = []
        self.current_swaps = {}
        self.last_activity = time.time()
        self.webhook_url = None

        # Quản trò Persona: Những streamer nổi tiếng của MixiCity
        self.persona = random.choice([
            {"name": "Độ Mixi (Tộc Trưởng)", "avatar": "assets/img/personas/do_mixi.png", "msg": "Hế lô hế lô, lại là tôi Tộc Trưởng đây!"},
            {"name": "Rambo (Dỗi)", "avatar": "assets/img/personas/rambo.png", "msg": "Mấy idol chơi cho đàng hoàng nhé, dỗi bây giờ!"},
            {"name": "Nhism (Đẹp Trai)", "avatar": "assets/img/personas/nhism.png", "msg": "Chơi game là phụ, đẹp trai là chính anh em ơi!"},
            {"name": "QNT (Hacker)", "avatar": "assets/img/personas/qnt.png", "msg": "Để tôi check var xem đứa nào báo đời nào..."},
            {"name": "Phúc Du", "avatar": "assets/img/personas/phuc_du.png", "msg": "Anh em chuẩn bị hít drama chưa?"},
            {"name": "Xemesis (Hiếu Lợn)", "avatar": "assets/img/personas/xemesis.png", "msg": "Phòng này đại gia nhiều không nhỉ?"}
        ])

        # Mapping ảnh vai trò chuẩn (Assets Matching)
        self.role_assets = {
            "Tộc Trưởng": "assets/img/roles/toctruong.png",
            "Trưởng Ban Check Var": "assets/img/roles/check_var.png",
            "An Thuyên": "assets/img/roles/an_thuyen.png",
            "Streamer Hết Thời": "assets/img/roles/streamer_het_thoi.png",
            "Chiến Thần Mỏ Hỗn": "assets/img/roles/ma_soi.png",
            "Hacker Lương Sơn": "assets/img/roles/hacker.png",
            "Vũ 'Báo'": "assets/img/roles/vu_bao.png",
            "Giang Hồ Mạng": "assets/img/roles/giang_ho_mang.png",
            "Reviewer 'Có Tâm'": "assets/img/roles/rivewcotam.png",
            "Người Tày": "assets/img/roles/dan_lang.png",
            "Dân Thường": "assets/img/roles/dan_lang.png",
            "Pháp Sư 36": "assets/img/roles/phap_su_36.png",
            "Idol Top Top": "assets/img/roles/idol_toptop.png",
            "Thánh Simp": "assets/img/roles/thanhsimp.png"
        }

    def add_player(self, user_id: int, name: str) -> bool:
        if user_id not in self.players and len(self.players) < 10:
            self.players[user_id] = Player(user_id, name)
            self.last_activity = time.time()
            return True
        return False

    def remove_player(self, user_id: int):
        if user_id in self.players:
            del self.players[user_id]
            self.last_activity = time.time()

    def start_game(self):
        count = len(self.players)
        if count < 5: return False
        
        # --- CẤU HÌNH ROLE THEO SỐ NGƯỜI ---
        # Phe Ác: 1 (5-6 người), 2 (7-9 người), 3 (10 người)
        evil_count = 1 if count <= 6 else 2 if count <= 9 else 3
        # Phe Trung Lập: Luôn có 1-2 vai trò để tạo drama
        neutral_count = 1 if count <= 7 else 2
        
        # Lấy danh sách Role theo Faction
        evils = [r for r in ROLES.values() if r.faction == Faction.EVIL]
        goods = [r for r in ROLES.values() if r.faction == Faction.GOOD]
        neutrals = [r for r in ROLES.values() if r.faction == Faction.NEUTRAL]
        
        random.shuffle(evils)
        random.shuffle(goods)
        random.shuffle(neutrals)
        
        # Chọn các Role cụ thể
        selected_roles = evils[:evil_count] + neutrals[:neutral_count]
        needed_goods = count - len(selected_roles)
        selected_roles += goods[:needed_goods]
        
        # Nếu vẫn thiếu (do số lượng Role trong ROLES ít hơn số người), bù bằng Dân Thường
        while len(selected_roles) < count:
            selected_roles.append(ROLES["dan_thuong"])
            
        random.shuffle(selected_roles)

        # --- PHÂN PHỐI CHO PLAYER ---
        # Ưu tiên lucky_users nhận Role đặc biệt (không phải Dân Làng/Người Tày bình thường)
        player_ids = list(self.players.keys())
        random.shuffle(player_ids)
        
        # Sắp xếp player: ai dùng Thẻ Đổi Vận (lucky) lên đầu để nhận Role xịn
        sorted_players = sorted(player_ids, key=lambda x: x in self.lucky_users, reverse=True)
        # Sắp xếp role: cái nào không phải "Dân Thường" lên đầu
        sorted_roles = sorted(selected_roles, key=lambda x: x.name != "Người Tày", reverse=True)

        for i, uid in enumerate(sorted_players):
            self.players[uid].role = sorted_roles[i]
            self.players[uid].is_alive = True
        
        self.is_started = True
        self.state = GameState.REVEAL
        self.last_activity = time.time()
        return True

    def reset_round(self):
        self.actions = {}
        self.votes = {}
        self.current_mutes = []
        self.current_swaps = {}
        self.ready_players = set()
        for p in self.players.values():
            p.votes_received = 0
