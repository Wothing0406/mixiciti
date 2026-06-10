import mysql.connector
import os
import asyncio
import time

def get_db_connection():
    try:
        conn = mysql.connector.connect(
            host=os.getenv("DB_HOST", "db"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", "masoi_password"),
            database=os.getenv("DB_NAME", "masoi_db"),
            auth_plugin='mysql_native_password'
        )
        return conn
    except:
        return None

async def init_db():
    print("⏳ [DATABASE]: Đang kiểm tra kết nối MySQL...", flush=True)
    retries = 15
    conn = None
    while retries > 0:
        conn = get_db_connection()
        if conn: break
        retries -= 1
        print(f"⚠️ [DATABASE]: MySQL chưa sẵn sàng, thử lại sau 5s... ({retries} lần nữa)", flush=True)
        await asyncio.sleep(5)
    
    if not conn:
        print("❌ LỖI NGHIÊM TRỌNG: Không thể kết nối MySQL!", flush=True)
        return
    
    try:
        c = conn.cursor()
        
        # --- KHỞI TẠO CÁC BẢNG NẾU CHƯA CÓ ---
        print("🛠️ [DATABASE]: Đang kiểm tra và khởi tạo các bảng...", flush=True)

        # --- TẠO LẠI CÁC BẢNG VỚI SCHEMA MỚI NHẤT ---
        queries = [
            '''CREATE TABLE IF NOT EXISTS stats
               (user_id BIGINT PRIMARY KEY, name VARCHAR(255), wins INT DEFAULT 0, games INT DEFAULT 0,
                total_kills INT DEFAULT 0, total_saves INT DEFAULT 0, exp INT DEFAULT 0,
                level INT DEFAULT 1, coins INT DEFAULT 0, evil_games INT DEFAULT 0, 
                survival_count INT DEFAULT 0)''',
            
            '''CREATE TABLE IF NOT EXISTS user_roles
               (user_id BIGINT, role_name VARCHAR(255), count INT DEFAULT 0, wins INT DEFAULT 0,
                PRIMARY KEY (user_id, role_name))''',
            
            '''CREATE TABLE IF NOT EXISTS daily_rewards 
               (user_id BIGINT PRIMARY KEY, last_claim BIGINT DEFAULT 0, streak INT DEFAULT 0)''',
            
            '''CREATE TABLE IF NOT EXISTS inventory
               (user_id BIGINT, item_id VARCHAR(255), quantity INT DEFAULT 0,
                PRIMARY KEY (user_id, item_id))''',
            
            '''CREATE TABLE IF NOT EXISTS daily_tasks
               (user_id BIGINT, task_type VARCHAR(255), target_count INT, 
                current_count INT DEFAULT 0, reward_coins INT, reward_exp INT,
                is_claimed BOOLEAN DEFAULT FALSE, task_date DATE,
                PRIMARY KEY (user_id, task_type, task_date))'''
        ]
        
        for sql in queries:
            c.execute(sql)
            
        conn.commit()
        print("✅ [DATABASE]: Cơ sở dữ liệu đã sẵn sàng!", flush=True)
    except Exception as e:
        print(f"❌ [DATABASE]: Lỗi khởi tạo: {e}", flush=True)
    finally:
        if conn:
            c.close()
            conn.close()

def record_game_result(user_id, name, role_name, faction, won=False, kills=0, saves=0, survived=False, is_insured=False):
    conn = get_db_connection()
    if not conn: return
    try:
        c = conn.cursor()
        
        # PHẦN THƯỞNG CƠ BẢN
        exp_gain = 50 if won else (25 if is_insured else 15)
        coin_gain = 250 if won else 50
        if survived: coin_gain += 50
        
        # THƯỞNG LẬP CÔNG (Kills/Saves)
        exp_gain += (kills * 20) + (saves * 20)
        
        c.execute("INSERT INTO stats (user_id, name) VALUES (%s, %s) ON DUPLICATE KEY UPDATE name = VALUES(name)", (user_id, name))
        
        # LOGIC CẤP ĐỘ: Cần nhiều EXP hơn ở level cao (Quadratic scaling)
        c.execute("SELECT exp FROM stats WHERE user_id = %s", (user_id,))
        res = c.fetchone()
        current_exp = (res[0] if res else 0) + exp_gain
        
        # Công thức: EXP_FOR_LV_N = 100 * (n-1)^2
        # => level = sqrt(exp/100) + 1
        import math
        current_level = int(math.sqrt(current_exp / 100)) + 1
        
        c.execute("""UPDATE stats SET wins = wins + %s, games = games + 1, total_kills = total_kills + %s, 
                    total_saves = total_saves + %s, exp = %s, level = %s, coins = coins + %s,
                    evil_games = evil_games + %s, survival_count = survival_count + %s WHERE user_id = %s""", 
                (1 if won else 0, kills, saves, current_exp, current_level, coin_gain, 
                 1 if "Độc Hại" in str(faction) else 0, 1 if survived else 0, user_id))

        # CẬP NHẬT NHIỆM VỤ (Play game là mặc định)
        update_task_progress(user_id, "play_games")
        if won:
            if "Chính Nghĩa" in str(faction): update_task_progress(user_id, "win_good")
            elif "Độc Hại" in str(faction): update_task_progress(user_id, "win_evil")
        if kills > 0: update_task_progress(user_id, "kill_count", kills)
        if saves > 0: update_task_progress(user_id, "save_count", saves)

        # Cập nhật số lần chơi và số lần thắng cho từng Role
        if won:
            c.execute("""INSERT INTO user_roles (user_id, role_name, count, wins) 
                        VALUES (%s, %s, 1, 1) 
                        ON DUPLICATE KEY UPDATE count = count + 1, wins = wins + 1""", (user_id, role_name))
        else:
            c.execute("""INSERT INTO user_roles (user_id, role_name, count) 
                        VALUES (%s, %s, 1) 
                        ON DUPLICATE KEY UPDATE count = count + 1""", (user_id, role_name))
        conn.commit()
    finally:
        c.close()
        conn.close()

def get_user_stats(user_id):
    conn = get_db_connection()
    if not conn: return None, None
    try:
        c = conn.cursor()
        c.execute("SELECT name, wins, games, total_kills, total_saves, exp, level, coins, evil_games, survival_count FROM stats WHERE user_id = %s", (user_id,))
        stats = c.fetchone()
        if not stats: return None, None
        c.execute("SELECT role_name, count, wins FROM user_roles WHERE user_id = %s ORDER BY count DESC LIMIT 1", (user_id,))
        fav = c.fetchone()
        return stats, fav
    finally:
        c.close()
        conn.close()

def get_leaderboard(category="exp"):
    conn = get_db_connection()
    if not conn: return []
    try:
        c = conn.cursor()
        if category == "wins":
            c.execute("SELECT name, wins FROM stats ORDER BY wins DESC LIMIT 10")
        elif category == "losses":
            c.execute("SELECT name, (games - wins) as losses FROM stats ORDER BY losses DESC LIMIT 10")
        elif category == "survive":
            c.execute("SELECT name, survival_count FROM stats ORDER BY survival_count DESC LIMIT 10")
        elif category == "evil":
            c.execute("SELECT name, evil_games FROM stats ORDER BY evil_games DESC LIMIT 10")
        else: # exp
            c.execute("SELECT name, level FROM stats ORDER BY exp DESC LIMIT 10")
        return c.fetchall()
    finally:
        c.close()
        conn.close()

def claim_daily(user_id):
    now = int(time.time())
    conn = get_db_connection()
    if not conn: return False, 0, 0, 0
    try:
        c = conn.cursor()
        c.execute("SELECT last_claim, streak FROM daily_rewards WHERE user_id = %s", (user_id,))
        res = c.fetchone()
        
        last_claim = res[0] if res else 0
        streak = res[1] if res else 0
        
        # Kiểm tra 24h (86400 giây)
        cooldown = 86400
        if now - last_claim < cooldown:
            return False, 0, streak, cooldown - (now - last_claim)
        
        # Xử lý chuỗi (Nếu quá 48h thì reset chuỗi)
        if now - last_claim > 172800: # 48h
            streak = 1
        else:
            streak += 1
            
        # Tính thưởng: Base 200 + (streak * 50), tối đa 1000
        reward = min(200 + (streak * 50), 1000)
        
        c.execute("INSERT INTO daily_rewards (user_id, last_claim, streak) VALUES (%s, %s, %s) ON DUPLICATE KEY UPDATE last_claim = %s, streak = %s", 
                 (user_id, now, streak, now, streak))
        c.execute("INSERT INTO stats (user_id, coins) VALUES (%s, %s) ON DUPLICATE KEY UPDATE coins = coins + %s", (user_id, reward, reward))
        conn.commit()
        return True, reward, streak, 0
    finally:
        c.close()
        conn.close()

def buy_item(user_id, item_id, price):
    conn = get_db_connection()
    if not conn: return False, "Lỗi kết nối!"
    try:
        c = conn.cursor()
        c.execute("SELECT coins FROM stats WHERE user_id = %s", (user_id,))
        res = c.fetchone()
        if not res or res[0] < price: return False, "Thiếu Tày Coins!"
        c.execute("UPDATE stats SET coins = coins - %s WHERE user_id = %s", (price, user_id))
        c.execute("INSERT INTO inventory (user_id, item_id, quantity) VALUES (%s, %s, 1) ON DUPLICATE KEY UPDATE quantity = quantity + 1", (user_id, item_id))
        conn.commit()
        return True, "Mua thành công!"
    finally:
        c.close()
        conn.close()

def use_item(user_id, item_id):
    conn = get_db_connection()
    if not conn: return False
    try:
        c = conn.cursor()
        c.execute("SELECT quantity FROM inventory WHERE user_id = %s AND item_id = %s", (user_id, item_id))
        res = c.fetchone()
        if res and res[0] > 0:
            c.execute("UPDATE inventory SET quantity = quantity - 1 WHERE user_id = %s AND item_id = %s", (user_id, item_id))
            conn.commit()
            return True
        return False
    finally:
        c.close()
        conn.close()
def get_or_create_tasks(user_id):
    import datetime
    today = datetime.date.today()
    conn = get_db_connection()
    if not conn: return []
    try:
        c = conn.cursor()
        c.execute("SELECT task_type, target_count, current_count, reward_coins, reward_exp, is_claimed FROM daily_tasks WHERE user_id = %s AND task_date = %s", (user_id, today))
        tasks = c.fetchall()
        if tasks: return tasks
        
        # TẠO NHIỆM VỤ MỚI
        all_types = [
            ("win_good", "Thắng Phe Chính Nghĩa", 1, 300, 100),
            ("win_evil", "Thắng Phe Độc Hại", 1, 500, 150),
            ("kill_count", "Kẻ Phản Diện (Giết idol)", 2, 400, 120),
            ("save_count", "Người Hùng (Cứu idol)", 2, 400, 120),
            ("play_games", "Idol Cần Mẫn (Chơi game)", 3, 300, 80)
        ]
        chosen = random.sample(all_types, 3)
        for t_type, t_name, target, r_coins, r_exp in chosen:
            c.execute("INSERT INTO daily_tasks (user_id, task_type, target_count, reward_coins, reward_exp, task_date) VALUES (%s, %s, %s, %s, %s, %s)",
                    (user_id, t_type, target, r_coins, r_exp, today))
        conn.commit()
        return get_or_create_tasks(user_id)
    finally:
        c.close()
        conn.close()

def update_task_progress(user_id, task_type, increment=1):
    import datetime
    today = datetime.date.today()
    conn = get_db_connection()
    if not conn: return
    try:
        c = conn.cursor()
        c.execute("UPDATE daily_tasks SET current_count = current_count + %s WHERE user_id = %s AND task_type = %s AND task_date = %s AND is_claimed = FALSE",
                (increment, user_id, task_type, today))
        conn.commit()
    finally:
        c.close()
        conn.close()

def claim_task_reward(user_id, task_type):
    import datetime
    today = datetime.date.today()
    conn = get_db_connection()
    if not conn: return False, "Lỗi kết nối!"
    try:
        c = conn.cursor()
        c.execute("SELECT current_count, target_count, reward_coins, reward_exp, is_claimed, task_type FROM daily_tasks WHERE user_id = %s AND task_type = %s AND task_date = %s", (user_id, task_type, today))
        res = c.fetchone()
        if not res: return False, "Nhiệm vụ này không tồn tại trong danh sách của bạn!"
        curr, target, r_coins, r_exp, claimed, t_type = res
        
        t_name = {
            "win_good": "Thắng Phe Chính Nghĩa",
            "win_evil": "Thắng Phe Độc Hại",
            "kill_count": "Kẻ Phản Diện (Giết idol)",
            "save_count": "Người Hùng (Cứu idol)",
            "play_games": "Idol Cần Mẫn (Chơi game)"
        }.get(t_type, t_type)

        if claimed: return False, f"Idol ơi, bạn đã nhận thưởng cho nhiệm vụ **{t_name}** rồi mà!"
        if curr < target: return False, f"❌ Idol chưa hoàn thành nhiệm vụ **{t_name}** đâu! Gắng thêm chút nữa nhé!"
        
        c.execute("UPDATE daily_tasks SET is_claimed = TRUE WHERE user_id = %s AND task_type = %s AND task_date = %s", (user_id, task_type, today))
        c.execute("UPDATE stats SET coins = coins + %s, exp = exp + %s WHERE user_id = %s", (r_coins, r_exp, user_id))
        conn.commit()
        return True, f"🎊 Bạn nhận được **{r_coins} Coins** và **{r_exp} EXP** từ nhiệm vụ **{t_name}**. Đỉnh quá idol ơi!"
    finally:
        c.close()
        conn.close()

def get_inventory(user_id):
    conn = get_db_connection()
    if not conn: return []
    try:
        c = conn.cursor()
        c.execute("SELECT item_id, quantity FROM inventory WHERE user_id = %s AND quantity > 0", (user_id,))
        return c.fetchall()
    finally:
        c.close()
        conn.close()
