from enum import Enum
from typing import Optional

class Faction(Enum):
    GOOD = "Chính Nghĩa (Anh Em)"
    EVIL = "Độc Hại (Phe Ác)"
    NEUTRAL = "Hỗn Loạn (Tự Do)"

class Role:
    def __init__(self, name: str, faction: Faction, description: str, power_desc: str):
        self.name = name
        self.faction = faction
        self.description = description
        self.power_desc = power_desc

# --- DANH SÁCH VAI TRÒ MIXI-CITY 2026 ---

ROLES = {
    # PHE CHÍNH NGHĨA (GOOD)
    "toc_truong": Role(
        "Tộc Trưởng", Faction.GOOD, 
        "Lãnh đạo bộ tộc MixiCity đầy uy quyền.", 
        "Mỗi đêm, chọn 1 idol để bảo vệ. Người đó sẽ không thể bị 'đăng xuất' bởi Kẻ Báo Đời."
    ),
    "check_var": Role(
        "Trưởng Ban Check Var", Faction.GOOD, 
        "Bậc thầy soi profile và check var idol.", 
        "Kiểm tra profile của một người để biết họ là Anh Em hay Kẻ Báo Đời."
    ),
    "an_thuyen": Role(
        "An Thuyên", Faction.GOOD, 
        "Tấm khiên vững chắc.", 
        "Thụ động: Giảm 1 phiếu vote nhận vào. Chủ động: Xóa sạch vote trên mình."
    ),
    "streamer_het_thoi": Role(
        "Streamer Hết Thời", Faction.GOOD, 
        "Idol một thời nay chuyển sang spam donate dạo.", 
        "Mỗi đêm chọn 1 người. Nếu là Phe Ác, kẻ đó sẽ bị 'choáng' bởi donate và mất lượt hành động."
    ),
    "dan_thuong": Role(
        "Dân Thường", Faction.GOOD, 
        "Idol chuyên hóng chuyện.", 
        "Không có kỹ năng đặc biệt. Cố gắng suy luận để vote kick kẻ báo đời."
    ),

    # PHE ĐỘC HẠI (EVIL)
    "mo_hon": Role(
        "Chiến Thần Mỏ Hỗn", Faction.EVIL, 
        "Kẻ hủy diệt stream.", 
        "Chọn 1 người để 'đăng xuất' khỏi stream mỗi đêm."
    ),
    "hacker": Role(
        "Hacker Lương Sơn", Faction.EVIL, 
        "Thao túng dữ liệu.", 
        "Làm sai lệch kết quả Check Var của mục tiêu trong đêm đó."
    ),
    "vu_bao": Role(
        "Vũ 'Báo'", Faction.EVIL, 
        "Thánh báo đời.", 
        "Đổi mục tiêu kỹ năng của 1 idol sang người khác."
    ),
    "giang_ho_mang": Role(
        "Giang Hồ Mạng", Faction.EVIL, 
        "Thích đạo lý và va chạm.", 
        "Cấm chat 1 người phe Tốt vào sáng hôm sau."
    ),
    "reviewer_co_tam": Role(
        "Reviewer 'Có Tâm'", Faction.EVIL, 
        "Reviewer chuyên nghiệp với những lời khen 'chí mạng'.", 
        "Khen ngợi mục tiêu quá mức khiến họ bị 'ngợp' và mất quyền vote vào sáng hôm sau."
    ),

    # PHE HỖN LOẠN (NEUTRAL)
    "nguoi_tay": Role(
        "Người Tày", Faction.NEUTRAL, 
        "Idol Người Tày đầy bí ẩn và vui nhộn.", 
        "Không có kỹ năng đặc biệt. Mục tiêu duy nhất là sống sót đến cuối stream để giành chiến thắng."
    ),
    "phap_su_36": Role(
        "Pháp Sư 36", Faction.NEUTRAL, 
        "Bậc thầy tráo đổi.", 
        "Tráo đổi số phiếu vote của 2 người bất kỳ ở phút chót."
    ),
    "idol_top_top": Role(
        "Idol Top Top", Faction.NEUTRAL, 
        "Càng chửi càng nổi.", 
        "Thắng ngay lập tức nếu bị anh em vote kick khỏi stream."
    ),
    "thanh_simp": Role(
        "Thánh Simp", Faction.NEUTRAL, 
        "Yêu đơn phương là hạnh phúc.", 
        "Chọn 1 Crush. Crush thắng = Bạn thắng. Crush chết = Bạn chết."
    )
}
