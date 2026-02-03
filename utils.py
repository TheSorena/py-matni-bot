import re
from typing import Optional, List, Dict
from datetime import datetime
import random

def validate_country_name(name: str) -> Tuple[bool, str]:
    """اعتبارسنجی نام کشور"""
    if not name or len(name.strip()) < 2:
        return False, "نام کشور باید حداقل ۲ حرف باشد"
    
    if len(name) > 50:
        return False, "نام کشور نمی‌تواند بیشتر از ۵۰ حرف باشد"
    
    # بررسی حروف مجاز
    if not re.match(r'^[\u0600-\u06FF\s\-\.]+$', name):
        return False, "نام کشور فقط می‌تواند شامل حروف فارسی، فاصله، خط تیره و نقطه باشد"
    
    return True, "نام کشور معتبر است"

def format_number(number: int) -> str:
    """قالب‌بندی اعداد با جداکننده هزارگان"""
    return f"{number:,}".replace(",", "،")

def calculate_time_ago(timestamp: datetime) -> str:
    """محاسبه زمان گذشته از یک تاریخ"""
    now = datetime.now()
    diff = now - timestamp
    
    if diff.days > 365:
        years = diff.days // 365
        return f"{years} سال پیش"
    elif diff.days > 30:
        months = diff.days // 30
        return f"{months} ماه پیش"
    elif diff.days > 0:
        return f"{diff.days} روز پیش"
    elif diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours} ساعت پیش"
    elif diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes} دقیقه پیش"
    else:
        return "همین الان"

def generate_war_code() -> str:
    """تولید کد منحصربه‌فرد برای جنگ"""
    timestamp = int(datetime.now().timestamp())
    random_part = random.randint(1000, 9999)
    return f"WAR-{timestamp}-{random_part}"

def parse_resource_string(resource_str: str) -> Dict[str, int]:
    """تجزیه رشته منابع به دیکشنری"""
    result = {}
    
    # نمونه: "موشک:100، جنگنده:50، سرباز:1000"
    parts = resource_str.split('،')
    
    for part in parts:
        part = part.strip()
        if ':' in part:
            key, value = part.split(':', 1)
            key = key.strip()
            try:
                value = int(value.strip())
                result[key] = value
            except ValueError:
                continue
    
    return result

def calculate_battle_score(attacker_power: float, defender_power: float) -> Dict[str, float]:
    """محاسبه امتیاز نبرد"""
    total_power = attacker_power + defender_power
    
    if total_power == 0:
        return {'attacker_score': 0, 'defender_score': 0}
    
    attacker_score = (attacker_power / total_power) * 100
    defender_score = (defender_power / total_power) * 100
    
    # اضافه کردن شانس
    attacker_luck = random.uniform(-5, 5)
    defender_luck = random.uniform(-5, 5)
    
    attacker_score += attacker_luck
    defender_score += defender_luck
    
    # محدود کردن به بازه 0-100
    attacker_score = max(0, min(100, attacker_score))
    defender_score = max(0, min(100, defender_score))
    
    return {
        'attacker_score': round(attacker_score, 1),
        'defender_score': round(defender_score, 1)
    }

def create_inventory_summary(inventory: Dict) -> str:
    """ایجاد خلاصه موجودی"""
    summary = []
    
    if inventory.get('income'):
        total_income_items = sum(item['quantity'] for item in inventory['income'])
        summary.append(f"💰 تأسیسات درآمدی: {total_income_items} واحد")
    
    if inventory.get('defense'):
        total_defense_items = sum(item['quantity'] for item in inventory['defense'])
        summary.append(f"🛡️ تجهیزات دفاعی: {total_defense_items} واحد")
    
    if inventory.get('offensive'):
        total_offensive_items = sum(item['quantity'] for item in inventory['offensive'])
        summary.append(f"⚔️ تجهیزات تهاجمی: {total_offensive_items} واحد")
    
    if inventory.get('troops'):
        total_troops = sum(item['quantity'] for item in inventory['troops'])
        summary.append(f"👨‍✈️ نیروی انسانی: {format_number(total_troops)} نفر")
    
    return "\n".join(summary) if summary else "موجودی خالی است"

def sanitize_text(text: str) -> str:
    """پاکسازی متن ورودی"""
    # حذف تگ‌های HTML
    text = re.sub(r'<[^>]+>', '', text)
    
    # محدود کردن طول
    if len(text) > 4000:
        text = text[:4000] + "..."
    
    return text.strip()

def calculate_upgrade_cost(current_level: int, base_price: int) -> int:
    """محاسبه هزینه ارتقاء"""
    # هزینه با فرمول نمایی افزایش می‌یابد
    multiplier = 1.5 ** (current_level - 1)
    return int(base_price * multiplier)