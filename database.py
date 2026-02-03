from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import random
import json

class BattleSystem:
    def __init__(self, database, shop_system):
        self.db = database
        self.shop = shop_system
        
        # ضریب‌های محاسبه نبرد
        self.battle_coefficients = {
            'attack': 1.0,
            'defense': 1.2,
            'terrain_advantage': 1.15,
            'surprise_factor': 1.25
        }
    
    def create_war(self, attacker_user_id: int, defender_country_id: int, 
                   reason: str, ai_validation: str) -> int:
        """ایجاد جنگ جدید"""
        attacker_country = self.db.get_user_country(attacker_user_id)
        
        if not attacker_country:
            return None
        
        # ایجاد رکورد جنگ
        war_id = self.db.create_war_record(
            attacker_country_id=attacker_country['id'],
            defender_country_id=defender_country_id,
            reason=reason,
            ai_validation=ai_validation
        )
        
        # ثبت اولین حرکت (اعلام جنگ)
        self.db.create_war_move(
            war_id=war_id,
            country_id=attacker_country['id'],
            move_type='declare',
            description=f"اعلام جنگ به دلیل: {reason}"
        )
        
        # ارسال اعلان به مدافع
        defender_country = self.db.get_country(defender_country_id)
        
        return war_id
    
    def attack(self, war_id: int, attacker_country_id: int, 
               attack_description: str) -> Tuple[bool, str, Dict]:
        """انجام حمله در جنگ"""
        # بررسی نوبت
        if not self.is_attacker_turn(war_id, attacker_country_id):
            return False, "نوبت شما برای حمله نیست!", {}
        
        # استخراج اطلاعات از توضیحات حمله
        attack_data = self.parse_attack_description(attack_description)
        
        if not attack_data:
            return False, "فرمت حمله صحیح نیست!", {}
        
        # بررسی موجودی تجهیزات
        can_attack, message = self.validate_attack_resources(
            attacker_country_id, attack_data
        )
        
        if not can_attack:
            return False, message, {}
        
        # کسر تجهیزات استفاده شده
        self.deduct_used_resources(attacker_country_id, attack_data)
        
        # ثبت حرکت حمله
        move_id = self.db.create_war_move(
            war_id=war_id,
            country_id=attacker_country_id,
            move_type='attack',
            description=attack_description
        )
        
        # محاسبه خسارت
        damage = self.calculate_damage(attacker_country_id, attack_data)
        
        return True, "حمله ثبت شد!", {
            'move_id': move_id,
            'damage': damage,
            'used_resources': attack_data
        }
    
    def defend(self, war_id: int, defender_country_id: int,
               defense_description: str) -> Tuple[bool, str, Dict]:
        """انجام دفاع در جنگ"""
        # بررسی نوبت
        if not self.is_defender_turn(war_id, defender_country_id):
            return False, "نوبت شما برای دفاع نیست!", {}
        
        # استخراج اطلاعات دفاع
        defense_data = self.parse_defense_description(defense_description)
        
        if not defense_data:
            return False, "فرمت دفاع صحیح نیست!", {}
        
        # بررسی موجودی تجهیزات دفاعی
        can_defend, message = self.validate_defense_resources(
            defender_country_id, defense_data
        )
        
        if not can_defend:
            return False, message, {}
        
        # کسر تجهیزات دفاعی
        self.deduct_used_resources(defender_country_id, defense_data)
        
        # ثبت حرکت دفاع
        move_id = self.db.create_war_move(
            war_id=war_id,
            country_id=defender_country_id,
            move_type='defend',
            description=defense_description
        )
        
        # محاسبه دفاع
        defense_power = self.calculate_defense_power(defender_country_id, defense_data)
        
        return True, "دفاع ثبت شد!", {
            'move_id': move_id,
            'defense_power': defense_power,
            'used_resources': defense_data
        }
    
    def parse_attack_description(self, description: str) -> Optional[Dict]:
        """تجزیه توضیحات حمله"""
        try:
            # نمونه: "200 موشک بالستیک به پایتخت، 50 جنگنده F-35 برای پشتیبانی"
            parts = description.split('،')
            
            attack_data = {
                'missiles': 0,
                'aircraft': 0,
                'troops': 0,
                'naval': 0,
                'target': 'عمومی'
            }
            
            for part in parts:
                part = part.strip().lower()
                
                if 'موشک' in part:
                    # استخراج تعداد موشک
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            attack_data['missiles'] += int(word)
                            break
                
                elif 'جنگنده' in part or 'هواپیما' in part:
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            attack_data['aircraft'] += int(word)
                            break
                
                elif 'سرباز' in part or 'نیرو' in part or 'لشکر' in part:
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            attack_data['troops'] += int(word)
                            break
                
                elif 'ناو' in part or 'کشتی' in part or 'زیردریایی' in part:
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            attack_data['naval'] += int(word)
                            break
            
            return attack_data if any(attack_data.values()) else None
            
        except:
            return None
    
    def parse_defense_description(self, description: str) -> Optional[Dict]:
        """تجزیه توضیحات دفاع"""
        try:
            # نمونه: "100 پدافند هوایی، 50 سامانه رادار، استقرار 5000 سرباز"
            parts = description.split('،')
            
            defense_data = {
                'air_defense': 0,
                'radar': 0,
                'troops': 0,
                'walls': 0,
                'strategy': 'دفاع استاندارد'
            }
            
            for part in parts:
                part = part.strip().lower()
                
                if 'پدافند' in part or 'ضدهوایی' in part:
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            defense_data['air_defense'] += int(word)
                            break
                
                elif 'رادار' in part:
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            defense_data['radar'] += int(word)
                            break
                
                elif 'سرباز' in part or 'نیرو' in part:
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            defense_data['troops'] += int(word)
                            break
                
                elif 'دیوار' in part or 'حصار' in part:
                    words = part.split()
                    for i, word in enumerate(words):
                        if word.isdigit():
                            defense_data['walls'] += int(word)
                            break
                
                elif any(word in part for word in ['محاصره', 'مقاومت', 'عقب‌نشینی', 'ضدحمله']):
                    defense_data['strategy'] = part
            
            return defense_data
            
        except:
            return None
    
    def validate_attack_resources(self, country_id: int, attack_data: Dict) -> Tuple[bool, str]:
        """بررسی موجودی تجهیزات برای حمله"""
        inventory = self.db.get_country_inventory(country_id)
        
        # بررسی موشک‌ها
        missiles_needed = attack_data.get('missiles', 0)
        missiles_available = self.count_items(inventory['offensive'], [201, 205])  # موشک‌ها
        
        if missiles_needed > missiles_available:
            return False, f"موشک کافی ندارید! نیاز: {missiles_needed} - موجود: {missiles_available}"
        
        # بررسی جنگنده‌ها
        aircraft_needed = attack_data.get('aircraft', 0)
        aircraft_available = self.count_items(inventory['offensive'], [202])  # جنگنده‌ها
        
        if aircraft_needed > aircraft_available:
            return False, f"جنگنده کافی ندارید! نیاز: {aircraft_needed} - موجود: {aircraft_available}"
        
        # بررسی نیروها
        troops_needed = attack_data.get('troops', 0)
        troops_available = sum(item['quantity'] for item in inventory['troops'])
        
        if troops_needed > troops_available:
            return False, f"نیروی انسانی کافی ندارید! نیاز: {troops_needed} - موجود: {troops_available}"
        
        return True, "موجودی کافی است"
    
    def validate_defense_resources(self, country_id: int, defense_data: Dict) -> Tuple[bool, str]:
        """بررسی موجودی تجهیزات برای دفاع"""
        inventory = self.db.get_country_inventory(country_id)
        
        # بررسی پدافندها
        air_defense_needed = defense_data.get('air_defense', 0)
        air_defense_available = self.count_items(inventory['defense'], [101, 104])  # پدافندها
        
        if air_defense_needed > air_defense_available:
            return False, f"پدافند کافی ندارید! نیاز: {air_defense_needed} - موجود: {air_defense_available}"
        
        # بررسی سیستم‌های رادار
        radar_needed = defense_data.get('radar', 0)
        radar_available = self.count_items(inventory['defense'], [103])  # رادارها
        
        if radar_needed > radar_available:
            return False, f"سیستم رادار کافی ندارید! نیاز: {radar_needed} - موجود: {radar_available}"
        
        return True, "موجودی کافی است"
    
    def count_items(self, items: List[Dict], item_ids: List[int]) -> int:
        """شمردن تعداد آیتم‌های خاص"""
        count = 0
        for item in items:
            if item['item_id'] in item_ids:
                count += item['quantity']
        return count
    
    def deduct_used_resources(self, country_id: int, resources: Dict):
        """کسر تجهیزات استفاده شده"""
        # این تابع باید تجهیزات استفاده شده را از موجودی کم کند
        # پیاده‌سازی کامل نیاز به جزئیات بیشتر دارد
        pass
    
    def calculate_damage(self, attacker_id: int, attack_data: Dict) -> float:
        """محاسبه خسارت حمله"""
        base_damage = 0
        
        # محاسبه بر اساس تجهیزات
        base_damage += attack_data.get('missiles', 0) * 100
        base_damage += attack_data.get('aircraft', 0) * 150
        base_damage += attack_data.get('troops', 0) * 10
        base_damage += attack_data.get('naval', 0) * 200
        
        # ضریب شانس
        luck_factor = random.uniform(0.8, 1.2)
        
        return base_damage * luck_factor
    
    def calculate_defense_power(self, defender_id: int, defense_data: Dict) -> float:
        """محاسبه قدرت دفاع"""
        base_defense = 0
        
        # محاسبه بر اساس تجهیزات دفاعی
        base_defense += defense_data.get('air_defense', 0) * 120
        base_defense += defense_data.get('radar', 0) * 80
        base_defense += defense_data.get('troops', 0) * 15
        base_defense += defense_data.get('walls', 0) * 50
        
        # ضریب استراتژی
        strategy_bonus = 1.0
        strategy = defense_data.get('strategy', '').lower()
        
        if 'ضدحمله' in strategy:
            strategy_bonus = 1.3
        elif 'محاصره' in strategy:
            strategy_bonus = 1.2
        elif 'مقاومت' in strategy:
            strategy_bonus = 1.15
        
        return base_defense * strategy_bonus
    
    def is_attacker_turn(self, war_id: int, country_id: int) -> bool:
        """بررسی نوبت حمله"""
        last_move = self.db.get_last_war_move(war_id)
        
        if not last_move:
            # اولین حرکت باید توسط مهاجم باشد
            war = self.db.get_war(war_id)
            return war['attacker_country_id'] == country_id
        
        # اگر آخرین حرکت دفاع بوده، نوبت حمله است
        if last_move['move_type'] == 'defend':
            return last_move['country_id'] != country_id
        
        # اگر آخرین حرکت حمله بوده، نوبت دفاع است
        return False
    
    def is_defender_turn(self, war_id: int, country_id: int) -> bool:
        """بررسی نوبت دفاع"""
        last_move = self.db.get_last_war_move(war_id)
        
        if not last_move:
            return False  # ابتدا باید حمله شود
        
        # اگر آخرین حرکت حمله بوده، نوبت دفاع است
        if last_move['move_type'] == 'attack':
            war = self.db.get_war(war_id)
            defender_id = war['defender_country_id']
            return defender_id == country_id
        
        return False
    
    def end_war(self, war_id: int, winner_country_id: Optional[int] = None):
        """پایان دادن به جنگ"""
        war = self.db.get_war(war_id)
        
        if not war:
            return
        
        # محاسبه خسارات
        war_moves = self.db.get_war_moves(war_id)
        
        # بر اساس تاریخچه جنگ، خسارات محاسبه می‌شود
        attacker_losses = self.calculate_losses(war['attacker_country_id'], war_moves)
        defender_losses = self.calculate_losses(war['defender_country_id'], war_moves)
        
        # اعمال خسارات
        self.apply_losses(war['attacker_country_id'], attacker_losses)
        self.apply_losses(war['defender_country_id'], defender_losses)
        
        # ثبت نتیجه
        self.db.end_war(war_id, winner_country_id)
        
        # پاداش به برنده
        if winner_country_id:
            self.give_war_rewards(winner_country_id, war_id)
    
    def calculate_losses(self, country_id: int, war_moves: List[Dict]) -> Dict:
        """محاسبه خسارات کشور"""
        # این تابع باید بر اساس حرکات جنگ، خسارات را محاسبه کند
        # پیاده‌سازی ساده‌شده:
        return {
            'troops': random.randint(100, 1000),
            'equipment': random.randint(10, 100),
            'economy': random.randint(5, 50)
        }
    
    def apply_losses(self, country_id: int, losses: Dict):
        """اعمال خسارات به کشور"""
        # کسر نیروها
        current_troops = self.db.get_troop_count(country_id)
        new_troops = max(0, current_troops - losses['troops'])
        self.db.update_troop_count(country_id, new_troops)
        
        # کسر تجهیزات (به صورت تصادفی)
        inventory = self.db.get_country_inventory(country_id)
        
        for category in ['defense', 'offensive']:
            for item in inventory.get(category, []):
                if item['quantity'] > 0:
                    lost = min(item['quantity'], random.randint(0, losses['equipment'] // 10))
                    if lost > 0:
                        self.db.add_to_inventory(
                            country_id, category, item['item_id'], -lost
                        )
        
        # کسر اقتصادی
        country = self.db.get_country(country_id)
        economic_loss = int(country['balance'] * (losses['economy'] / 100))
        new_balance = max(0, country['balance'] - economic_loss)
        self.db.update_country_balance(country_id, new_balance)
    
    def give_war_rewards(self, winner_country_id: int, war_id: int):
        """اعطای پاداش به برنده جنگ"""
        war = self.db.get_war(war_id)
        
        # پاداش پایه
        base_reward = 50000
        
        # پاداش بر اساس مدت جنگ
        war_duration = datetime.now() - war['start_time']
        duration_bonus = min(war_duration.days * 1000, 20000)
        
        # پاداش نهایی
        total_reward = base_reward + duration_bonus
        
        # واریز پاداش
        country = self.db.get_country(winner_country_id)
        new_balance = country['balance'] + total_reward
        self.db.update_country_balance(winner_country_id, new_balance)
        
        # افزایش آمار پیروزی
        self.db.increment_wins(winner_country_id)
        
        # ثبت تراکنش
        self.db.create_transaction(
            country_id=winner_country_id,
            amount=total_reward,
            transaction_type='war_reward',
            description=f"پاداش پیروزی در جنگ #{war_id}"
        )