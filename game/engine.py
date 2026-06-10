from .roles import Faction

async def resolve_night(room, channel):
    """Xử lý kỹ năng ẩn theo thứ tự ưu tiên (Priority System)"""
    messages = []
    night_results = {p_id: [] for p_id in room.players}
    mutes = []
    
    # Danh sách hành động đã thu thập
    actions = room.actions # {actor_id: {target: id, targets: [id1, id2]}}
    
    # 1. NHÓM ƯU TIÊN 1: STUN & BLOCK
    stunned = set()
    for actor_id, action in actions.items():
        actor = room.players[actor_id]
        if not actor.is_alive: continue
        
        if actor.role.name == "Streamer Hết Thời":
            target_id = action.get("target")
            target = room.players.get(target_id)
            if target and target.role.faction == Faction.EVIL:
                stunned.add(target_id)
                night_results[target_id].append("😵 **BỊ CHOÁNG:** Bạn bị **Streamer Hết Thời** spam donate, không thể hành động!")
                messages.append(f"💥 **DRAMA:** Idol **{target.name.upper()}** đã bị **Streamer Hết Thời** spam donate đến mức 'choáng váng' đầu óc!")

    # 2. NHÓM ƯU TIÊN 2: REDIRECT (Vũ 'Báo')s
    for actor_id, action in actions.items():
        actor = room.players[actor_id]
        if not actor.is_alive or actor_id in stunned: continue
        
        if actor.role.name == "Vũ 'Báo'":
            targets = action.get("targets")
            if targets and len(targets) == 2:
                v_id, new_t_id = targets[0], targets[1]
                if v_id in actions:
                    actions[v_id]["target"] = new_t_id
                    if "targets" in actions[v_id]:
                        actions[v_id]["targets"] = [new_t_id, targets[0]]
                    night_results[v_id].append("🤡 **BỊ BÁO:** Bạn bị **Vũ 'Báo'** đổi mục tiêu kỹ năng!")
                    messages.append("📡 **CẢNH BÁO:** Sóng tín hiệu MixiCity có dấu hiệu bị nhiễu do sự xuất hiện của **Vũ 'Báo'**!")

    # 3. NHÓM ƯU TIÊN 3: PROTECTION & KILL
    protections = {}
    kills = {}
    
    for actor_id, action in actions.items():
        actor = room.players[actor_id]
        if not actor.is_alive or actor_id in stunned: continue
        
        target_id = action.get("target")
        if actor.role.name == "Tộc Trưởng":
            protections[target_id] = actor_id
        elif actor.role.name == "Chiến Thần Mỏ Hỗn":
            kills[target_id] = actor_id
    
    # Đặc biệt: Streamer Hết Thời cũng có thể bị giết nếu không được bảo vệ
    for target_id, killer_id in kills.items():
        killer = room.players[killer_id]
        target = room.players.get(target_id)
        if not target: continue

        if target_id in protections:
            # Được cứu
            prot_id = protections[target_id]
            room.players[prot_id].saves += 1
            night_results[target_id].append("🛡️ Bạn đã thoát chết trong gang tấc nhờ sự bảo vệ của **Tộc Trưởng**!")
            messages.append(f"🛡️ **KỊCH TÍNH:** Một sát thủ đã nhắm vào **{target.name.upper()}** nhưng **Tộc Trưởng** đã cover thần thánh, cứu idol một mạng trông thấy!")
        else:
            # Tử vong
            room.players[killer_id].kills += 1
            room.players[target_id].is_alive = False
            messages.append(f"💀 **TIN BUỒN:** Idol **{target.name.upper()}** đã bị **Chiến Thần Mỏ Hỗn** 'mắng' đến mức phải đăng xuất khỏi stream ngay trong đêm!")
            messages.append(f"🎭 Vai trò thật sự của người quá cố: **{target.role.name}**")
            night_results[target_id].append("💀 Bạn đã bị sát thủ 'đăng xuất' khỏi stream.")

    # 4. NHÓM ƯU TIÊN 4: INFO & DEBUFF
    for actor_id, action in actions.items():
        actor = room.players[actor_id]
        if not actor.is_alive or actor_id in stunned: continue
        
        target_id = action.get("target")
        target = room.players.get(target_id)
        if not target: continue
        
        # Check Var & Hacker
        if actor.role.name == "Trưởng Ban Check Var":
            hacker_id = next((h_id for h_id in room.players if room.players[h_id].is_alive and room.players[h_id].role.name == "Hacker Lương Sơn" and room.actions.get(h_id, {}).get("target") == target_id), None)
            
            faction = target.role.faction
            if hacker_id:
                # Hacker tráo đổi kết quả
                faction = Faction.GOOD if faction == Faction.EVIL else Faction.EVIL
                messages.append("💻 **HACKED:** Một idol đã bị **Hacker Lương Sơn** can thiệp vào profile khi đang Check Var!")
            
            if faction == Faction.GOOD: res = "✅ **ANH EM TỐT**"
            elif faction == Faction.EVIL: res = "❌ **KẺ BÁO ĐỜI**"
            else: res = "🌀 **TÌNH NGHI (Trung Lập)**"
            night_results[actor_id].append(f"🔍 **CHECK VAR {target.name}:** {res}")
            
        # Giang Hồ Mạng
        elif actor.role.name == "Giang Hồ Mạng":
            if target.role.faction == Faction.GOOD:
                mutes.append(target_id)
                night_results[target_id].append("🔇 Bạn bị **Giang Hồ Mạng** va chạm, cấm khẩu sáng nay!")
                messages.append(f"🤐 **VA CHẠM:** Idol **{target.name.upper()}** đã bị **Giang Hồ Mạng** đạo lý mỏ hỗn, cấm khẩu sáng nay!")
        
        # Reviewer 'Có Tâm'
        elif actor.role.name == "Reviewer 'Có Tâm'":
            mutes.append(f"review_{target_id}")
            night_results[target_id].append("🧐 Bạn bị **Reviewer** khen quá lời, mất quyền vote sáng nay!")
            messages.append(f"✍️ **REVIEW:** Idol **{target.name.upper()}** đã bị **Reviewer 'Có Tâm'** khen lấy khen để, không dám ho he gì sáng nay!")

    return messages, night_results, mutes, room.current_swaps
