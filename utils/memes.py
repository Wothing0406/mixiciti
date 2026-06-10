import random

# Kho tàng ngôn từ "Mỏ Hỗn" chuẩn MixiCity
MEMES = {
    "random": [
        "Nghe cũng hợp lý nhưng mà... 36 nha 💀",
        "Check var gấp anh em ơi, nhìn tày lắm rồi.",
        "Trust me bro, t là An Thuyên thật mà 😭",
        "Kịch bản này quen lắm, hình như t xem trên stream rồi...",
        "Lại là mấy ông 36 đúng không? Đừng để t quạu 🥊",
        "Idol Top Top này diễn sâu quá, cho 1 vote cancel đi!",
        "Tộc trưởng bảo kê t rồi, đứa nào dám táp? 😎",
        "Báo đời thật sự, kế hoạch đổ bể hết rồi 🤡",
        "Gì mà căng thế anh em, chill đi 🌿",
        "36-37-38, anh em miền Trung đâu hết rồi? 🧙‍♂️",
        "Tầm này thì chỉ có thể là người Tày chính gốc thôi.",
        "Alo anh Độ ơi, ở đây có biến cực căng!",
        "Nhìn cái mặt là thấy mùi phản diện rồi, không cần check var.",
        "Đừng có mà lươn lẹo, t xem hết từ nãy đến giờ rồi.",
        "Streamer này hôm nay diễn hơi dở, vote bay màu đi."
    ],
    "death": [
        "Trời ơi, {name} bay màu rồi! Đúng là kiếp idol ngắn ngủi.",
        "Thương thay cho {name}, vừa lên sóng đã bị đăng xuất.",
        "Drama hôm nay quá căng, {name} không chịu nổi nhiệt rồi.",
        "Vĩnh biệt cụ {name}, hẹn gặp lại ở kiếp sau (hoặc ván sau).",
        "Một phút mặc niệm cho {name}, idol đã hy sinh vì sự nghiệp."
    ],
    "vote": [
        "Căng quá! {name} đang bị dí dữ dội.",
        "Liệu {name} có phải là kẻ đứng sau tất cả?",
        "Anh em đồng lòng cancel {name} à? Gắt thế!",
        "{name} ơi, chuẩn bị bài văn tế đi là vừa.",
        "Số phận của {name} đang nằm trong tay các idol."
    ]
}

def get_random_meme() -> str:
    return random.choice(MEMES["random"])

def get_context_comment(room) -> str:
    # Logic thông minh dựa trên trạng thái phòng
    from .room import GameState
    
    alive_players = [p for p in room.players.values() if p.is_alive]
    
    if len(alive_players) <= 3:
        return "Cái kết sắp đến rồi, ai sẽ là người chiến thắng cuối cùng đây? 🏆"
        
    if room.state == GameState.DEBATE:
        # Nếu có người vừa chết vòng trước (check history - giả sử)
        return random.choice(MEMES["random"])
        
    return random.choice(MEMES["random"])

def get_death_comment(player_name: str) -> str:
    return random.choice(MEMES["death"]).format(name=player_name)

def get_vote_comment(player_name: str) -> str:
    return random.choice(MEMES["vote"]).format(name=player_name)
