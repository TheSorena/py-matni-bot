import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import json

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)
from telegram.constants import ParseMode

from database import Database
from shop import ShopSystem
from battle_system import BattleSystem
from gemini_api import GeminiAI
from config import Config

# تنظیمات لاگ
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class WarGameBot:
    def __init__(self):
        self.config = Config()
        self.db = Database()
        self.shop = ShopSystem(self.db)
        self.battle = BattleSystem(self.db, self.shop)
        self.gemini = GeminiAI(self.config.GEMINI_API_KEY)
        
        # دیکشنری برای ذخیره ربات‌های فرزند
        self.child_bots = {}
        
        # وضعیت‌های کاربران
        self.user_states = {}
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """شروع ربات"""
        user = update.effective_user
        chat_id = update.effective_chat.id
        
        if chat_id > 0:  # چت خصوصی
            keyboard = [
                [InlineKeyboardButton("💰 خرید اشتراک", callback_data="buy_subscription")],
                [InlineKeyboardButton("ℹ️ راهنما", callback_data="help")],
                [InlineKeyboardButton("👑 ایجاد ربات جدید", callback_data="create_bot")]
            ]
            
            if self.db.is_admin(user.id):
                keyboard.append([InlineKeyboardButton("🔧 پنل مدیریت", callback_data="admin_panel")])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                f"👋 سلام {user.first_name}!\n\n"
                "به سیستم مدیریت بازی جنگ کشورها خوش آمدید!\n\n"
                "🛒 برای استفاده از سیستم، ابتدا اشتراک ماهانه خریداری کنید.\n"
                "🤖 سپس می‌توانید ربات مخصوص خود را ایجاد کنید.",
                reply_markup=reply_markup
            )
    
    async def create_new_bot(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """ایجاد ربات جدید برای کاربر"""
        query = update.callback_query
        await query.answer()
        
        user_id = query.from_user.id
        
        # بررسی اشتراک فعال
        subscription = self.db.get_subscription(user_id)
        if not subscription or subscription['expire_date'] < datetime.now():
            await query.edit_message_text(
                "❌ شما اشتراک فعال ندارید!\n"
                "لطفا ابتدا اشتراک ماهانه خریداری کنید.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("💰 خرید اشتراک", callback_data="buy_subscription")]
                ])
            )
            return
        
        # درخواست توکن ربات از کاربر
        self.user_states[user_id] = 'awaiting_bot_token'
        
        await query.edit_message_text(
            "🤖 لطفا توکن ربات جدید خود را ارسال کنید:\n\n"
            "1. به @BotFather مراجعه کنید\n"
            "2. دستور /newbot را ارسال کنید\n"
            "3. پس از دریافت توکن، آن را اینجا ارسال کنید\n\n"
            "⚠️ توجه: ربات باید قابلیت اضافه شدن به گروه را داشته باشد."
        )
    
    async def handle_bot_token(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """پردازش توکن ربات جدید"""
        user_id = update.effective_user.id
        
        if self.user_states.get(user_id) != 'awaiting_bot_token':
            return
        
        bot_token = update.message.text.strip()
        
        # ذخیره توکن در دیتابیس
        bot_id = self.db.create_user_bot(user_id, bot_token)
        
        # راه‌اندازی ربات فرزند
        child_bot_app = await self.setup_child_bot(bot_token, user_id)
        self.child_bots[bot_id] = child_bot_app
        
        # ارسال دستورالعمل‌ها
        instructions = (
            "✅ ربات شما با موفقیت ایجاد شد!\n\n"
            "📋 دستورالعمل‌های لازم:\n\n"
            "1. ربات را به یک گروه اضافه کنید و آن را ادمین کنید\n"
            "2. گروه بیانیه‌ها را ایجاد و ربات را به آن اضافه کنید\n"
            "3. گروه جنگ‌ها را ایجاد و ربات را به آن اضافه کنید\n\n"
            "🔧 دستورات ربات:\n"
            "/start - شروع ربات\n"
            "/add_country - اضافه کردن کشور جدید\n"
            "/send_statement - ارسال بیانیه\n"
            "/declare_war - اعلام جنگ\n"
            "/shop - فروشگاه\n"
            "/profile - پروفایل کشور\n"
            "/help - راهنما"
        )
        
        await update.message.reply_text(instructions)
        
        # حذف وضعیت
        del self.user_states[user_id]
    
    async def setup_child_bot(self, bot_token: str, owner_id: int):
        """راه‌اندازی ربات فرزند"""
        application = Application.builder().token(bot_token).build()
        
        # اضافه کردن هندلرها
        application.add_handler(CommandHandler("start", self.child_start))
        application.add_handler(CommandHandler("add_country", self.add_country))
        application.add_handler(CommandHandler("send_statement", self.send_statement))
        application.add_handler(CommandHandler("declare_war", self.declare_war))
        application.add_handler(CommandHandler("shop", self.shop_command))
        application.add_handler(CommandHandler("profile", self.profile))
        application.add_handler(CommandHandler("help", self.help_command))
        
        # شروع ربات
        await application.initialize()
        await application.start()
        await application.updater.start_polling()
        
        return application
    
    # ==================== توابع ربات فرزند ====================
    
    async def child_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """شروع ربات فرزند"""
        chat_type = update.effective_chat.type
        
        if chat_type == 'private':
            await update.message.reply_text(
                "👋 سلام! من ربات مدیر بازی جنگ کشورها هستم.\n\n"
                "لطفا مرا به گروه‌های زیر اضافه کنید:\n"
                "1. گروه اصلی کشور\n"
                "2. گروه بیانیه‌ها\n"
                "3. گروه جنگ‌ها\n\n"
                "سپس دستور /add_country را برای اضافه کردن کشور اجرا کنید."
            )
    
    async def add_country(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """اضافه کردن کشور جدید"""
        user_id = update.effective_user.id
        
        self.user_states[user_id] = 'adding_country'
        
        await update.message.reply_text(
            "🏛️ لطفا اطلاعات کشور خود را وارد کنید:\n\n"
            "1. نام کشور:\n"
            "2. نام رهبر:\n"
            "3. ایدی عددی رهبر (از @userinfobot دریافت کنید):\n\n"
            "فرمت:\n"
            "نام کشور\n"
            "نام رهبر\n"
            "ایدی رهبر"
        )
    
    async def send_statement(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """ارسال بیانیه"""
        user_id = update.effective_user.id
        
        self.user_states[user_id] = 'sending_statement'
        
        await update.message.reply_text(
            "📢 لطفا اطلاعات بیانیه را ارسال کنید:\n\n"
            "فرمت:\n"
            "نام کشور\n"
            "نام فرستنده\n"
            "متن بیانیه\n\n"
            "سپس عکس بیانیه را به صورت جداگانه ارسال کنید."
        )
    
    async def declare_war(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """اعلام جنگ"""
        user_id = update.effective_user.id
        
        # بررسی وجود کشور
        country = self.db.get_user_country(user_id)
        if not country:
            await update.message.reply_text(
                "❌ شما هنوز کشور ثبت نکرده‌اید!\n"
                "لطفا ابتدا با دستور /add_country کشور خود را ایجاد کنید."
            )
            return
        
        self.user_states[user_id] = 'declaring_war'
        
        # دریافت لیست کشورهای قابل حمله
        countries = self.db.get_other_countries(country['id'])
        
        if not countries:
            await update.message.reply_text("❌ کشور دیگری برای حمله وجود ندارد!")
            return
        
        # ایجاد کیبورد برای انتخاب کشور
        keyboard = []
        for c in countries:
            keyboard.append([
                InlineKeyboardButton(
                    f"🇺🇳 {c['name']} (رهبر: {c['leader_name']})",
                    callback_data=f"war_target_{c['id']}"
                )
            ])
        
        keyboard.append([InlineKeyboardButton("❌ انصراف", callback_data="cancel_war")])
        
        await update.message.reply_text(
            "⚔️ اعلام جنگ\n\n"
            "لطفا کشور مورد نظر برای حمله را انتخاب کنید:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    async def shop_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """دستور فروشگاه"""
        user_id = update.effective_user.id
        country = self.db.get_user_country(user_id)
        
        if not country:
            await update.message.reply_text(
                "❌ شما هنوز کشور ثبت نکرده‌اید!\n"
                "لطفا ابتدا با دستور /add_country کشور خود را ایجاد کنید."
            )
            return
        
        # ایجاد منوی فروشگاه
        keyboard = [
            [InlineKeyboardButton("💰 بخش درآمدی", callback_data="shop_income")],
            [InlineKeyboardButton("🛡️ بخش دفاعی", callback_data="shop_defense")],
            [InlineKeyboardButton("⚔️ بخش تهاجمی", callback_data="shop_offensive")],
            [InlineKeyboardButton("👨‍✈️ نیروی انسانی", callback_data="shop_troops")],
            [InlineKeyboardButton("📊 موجودی من", callback_data="my_inventory")]
        ]
        
        await update.message.reply_text(
            "🛒 **فروشگاه تجهیزات**\n\n"
            f"💰 موجودی: {country['balance']:,} واحد\n"
            f"💎 الماس: {country['diamonds']} عدد\n\n"
            "لطفا بخش مورد نظر را انتخاب کنید:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def profile(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """نمایش پروفایل کشور"""
        user_id = update.effective_user.id
        country = self.db.get_user_country(user_id)
        
        if not country:
            await update.message.reply_text(
                "❌ شما هنوز کشور ثبت نکرده‌اید!\n"
                "لطفا ابتدا با دستور /add_country کشور خود را ایجاد کنید."
            )
            return
        
        # دریافت تجهیزات کشور
        inventory = self.db.get_country_inventory(country['id'])
        
        # تولید متن پروفایل
        profile_text = self.generate_profile_text(country, inventory)
        
        await update.message.reply_text(
            profile_text,
            parse_mode=ParseMode.MARKDOWN
        )
    
    def generate_profile_text(self, country: Dict, inventory: Dict) -> str:
        """تولید متن پروفایل کشور"""
        text = f"🏛️ **پروفایل کشور {country['name']}**\n\n"
        text += f"👑 **رهبر:** {country['leader_name']}\n"
        text += f"📅 **تاسیس:** {country['created_at'].strftime('%Y-%m-%d')}\n"
        text += f"💰 **موجودی:** {country['balance']:,} واحد\n"
        text += f"💎 **الماس:** {country['diamonds']} عدد\n"
        text += f"🏆 **پیروزی‌ها:** {country['wins']}\n"
        text += f"💔 **شکست‌ها:** {country['losses']}\n\n"
        
        text += "📊 **تجهیزات درآمدی:**\n"
        for item in inventory.get('income', []):
            text += f"  • {item['name']}: {item['quantity']} عدد\n"
        
        text += "\n🛡️ **تجهیزات دفاعی:**\n"
        for item in inventory.get('defense', []):
            text += f"  • {item['name']}: {item['quantity']} عدد\n"
        
        text += "\n⚔️ **تجهیزات تهاجمی:**\n"
        for item in inventory.get('offensive', []):
            text += f"  • {item['name']}: {item['quantity']} عدد\n"
        
        text += "\n👨‍✈️ **نیروهای نظامی:**\n"
        for item in inventory.get('troops', []):
            text += f"  • {item['name']}: {item['quantity']} نفر\n"
        
        return text
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """دستور راهنما"""
        help_text = (
            "📚 **راهنمای دستورات**\n\n"
            
            "🏛️ **مدیریت کشور:**\n"
            "/add_country - ایجاد کشور جدید\n"
            "/profile - نمایش پروفایل کشور\n"
            "/send_statement - ارسال بیانیه\n\n"
            
            "⚔️ **سیستم جنگ:**\n"
            "/declare_war - اعلام جنگ به کشور دیگر\n"
            "/attack - حمله در جنگ جاری\n"
            "/defend - دفاع در جنگ جاری\n"
            "/surrender - تسلیم شدن در جنگ\n\n"
            
            "💰 **اقتصاد و فروشگاه:**\n"
            "/shop - ورود به فروشگاه\n"
            "/income - جمع‌آوری درآمد\n"
            "/transfer - انتقال پول به کشور دیگر\n\n"
            
            "👥 **مدیریت:**\n"
            "/allies - لیست متحدان\n"
            "/enemies - لیست دشمنان\n"
            "/ranking - رتبه‌بندی کشورها\n\n"
            
            "ℹ️ **اطلاعات:**\n"
            "/help - نمایش این راهنما\n"
            "/rules - قوانین بازی\n"
            "/support - پشتیبانی"
        )
        
        await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)
    
    # ==================== توابع کمکی ====================
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """پردازش پیام‌های متنی"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        if user_id in self.user_states:
            state = self.user_states[user_id]
            
            if state == 'adding_country':
                await self.process_country_info(update, message_text)
            elif state == 'sending_statement':
                await self.process_statement(update, message_text)
            elif state == 'declaring_war_reason':
                await self.process_war_reason(update, message_text)
    
    async def process_country_info(self, update: Update, message_text: str):
        """پردازش اطلاعات کشور"""
        user_id = update.effective_user.id
        lines = message_text.strip().split('\n')
        
        if len(lines) < 3:
            await update.message.reply_text(
                "❌ فرمت صحیح نیست! لطفا طبق فرمت گفته شده وارد کنید."
            )
            return
        
        country_name = lines[0].strip()
        leader_name = lines[1].strip()
        
        try:
            leader_id = int(lines[2].strip())
        except ValueError:
            await update.message.reply_text(
                "❌ ایدی رهبر باید عددی باشد!"
            )
            return
        
        # ذخیره کشور در دیتابیس
        country_id = self.db.create_country(
            user_id=user_id,
            country_name=country_name,
            leader_name=leader_name,
            leader_id=leader_id
        )
        
        # حذف وضعیت
        del self.user_states[user_id]
        
        await update.message.reply_text(
            f"✅ کشور **{country_name}** با موفقیت ایجاد شد!\n\n"
            f"👑 رهبر: {leader_name}\n"
            f"🆔 ایدی رهبر: {leader_id}\n\n"
            "💰 موجودی اولیه: 100,000 واحد\n"
            "💎 الماس اولیه: 10 عدد\n\n"
            "برای شروع از دستور /shop استفاده کنید.",
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def process_statement(self, update: Update, message_text: str):
        """پردازش بیانیه"""
        user_id = update.effective_user.id
        lines = message_text.strip().split('\n')
        
        if len(lines) < 3:
            await update.message.reply_text(
                "❌ فرمت صحیح نیست! لطفا طبق فرمت گفته شده وارد کنید."
            )
            return
        
        country_name = lines[0].strip()
        sender_name = lines[1].strip()
        statement_text = '\n'.join(lines[2:]).strip()
        
        # ذخیره بیانیه در دیتابیس
        statement_id = self.db.create_statement(
            user_id=user_id,
            country_name=country_name,
            sender_name=sender_name,
            text=statement_text
        )
        
        # تغییر وضعیت به انتظار عکس
        self.user_states[user_id] = f'awaiting_statement_photo_{statement_id}'
        
        await update.message.reply_text(
            "📸 لطفا عکس بیانیه را ارسال کنید."
        )
    
    async def handle_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """پردازش عکس بیانیه"""
        user_id = update.effective_user.id
        
        if user_id in self.user_states:
            state = self.user_states[user_id]
            
            if state.startswith('awaiting_statement_photo_'):
                statement_id = int(state.split('_')[-1])
                
                # دریافت عکس
                photo = update.message.photo[-1]
                photo_file = await photo.get_file()
                
                # آپلود عکس (در اینجا فقط ID ذخیره می‌شود)
                photo_id = photo.file_id
                
                # تکمیل بیانیه
                self.db.complete_statement(statement_id, photo_id)
                
                # حذف وضعیت
                del self.user_states[user_id]
                
                # ارسال بیانیه به گروه بیانیه‌ها
                await self.send_to_statement_group(statement_id)
                
                await update.message.reply_text(
                    "✅ بیانیه با موفقیت ثبت و ارسال شد!"
                )
    
    async def send_to_statement_group(self, statement_id: int):
        """ارسال بیانیه به گروه بیانیه‌ها"""
        # این تابع باید بیانیه را به گروه مربوطه ارسال کند
        # پیاده‌سازی بستگی به نحوه ذخیره گروه‌ها دارد
        pass
    
    # ==================== تابع اصلی ====================
    
    def run(self):
        """اجرای ربات اصلی"""
        application = Application.builder().token(self.config.MAIN_BOT_TOKEN).build()
        
        # اضافه کردن هندلرها
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CallbackQueryHandler(self.handle_callback))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        application.add_handler(MessageHandler(filters.PHOTO, self.handle_photo))
        
        # اجرای ربات
        application.run_polling(allowed_updates=Update.ALL_TYPES)

async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پردازش کلیک‌های اینلاین"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "buy_subscription":
        await self.show_subscription_options(query)
    elif data == "create_bot":
        await self.create_new_bot(update, context)
    elif data.startswith("shop_"):
        await self.show_shop_category(query, data)
    elif data.startswith("war_target_"):
        await self.select_war_target(query, data)
    elif data == "cancel_war":
        await query.edit_message_text("❌ اعلام جنگ لغو شد.")

async def show_subscription_options(self, query):
    """نمایش گزینه‌های اشتراک"""
    keyboard = [
        [InlineKeyboardButton("💰 خرید اشتراک ماهانه (59,000 تومان)", callback_data="confirm_subscription")],
        [InlineKeyboardButton("📊 وضعیت اشتراک", callback_data="subscription_status")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_main")]
    ]
    
    await query.edit_message_text(
        "🎫 **سیستم اشتراک**\n\n"
        "💎 اشتراک ماهانه: 59,000 تومان\n"
        "⏰ مدت اعتبار: 30 روز\n\n"
        "امکانات با اشتراک فعال:\n"
        "✅ ایجاد ربات شخصی\n"
        "✅ شرکت در بازی‌ها\n"
        "✅ دسترسی به تمام امکانات\n"
        "✅ پشتیبانی فنی\n\n"
        "لطفا گزینه مورد نظر را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )

async def show_shop_category(self, query, category):
    """نمایش دسته‌بندی فروشگاه"""
    user_id = query.from_user.id
    country = self.db.get_user_country(user_id)
    
    if not country:
        await query.answer("ابتدا کشور خود را ایجاد کنید!", show_alert=True)
        return
    
    category_name = category.replace("shop_", "")
    
    if category_name == "income":
        items = self.shop.get_income_items()
        title = "💰 **بخش درآمدی**"
    elif category_name == "defense":
        items = self.shop.get_defense_items()
        title = "🛡️ **بخش دفاعی**"
    elif category_name == "offensive":
        items = self.shop.get_offensive_items()
        title = "⚔️ **بخش تهاجمی**"
    elif category_name == "troops":
        items = self.shop.get_troop_items()
        title = "👨‍✈️ **نیروی انسانی**"
    else:
        return
    
    # ایجاد کیبورد آیتم‌ها
    keyboard = []
    for item in items:
        keyboard.append([
            InlineKeyboardButton(
                f"{item['name']} - {item['price']:,} واحد",
                callback_data=f"buy_{item['id']}"
            )
        ])
    
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_shop")])
    
    text = f"{title}\n\n"
    text += f"💰 موجودی شما: {country['balance']:,} واحد\n\n"
    
    for item in items:
        text += f"**{item['name']}**\n"
        text += f"💰 قیمت: {item['price']:,} واحد\n"
        text += f"📝 {item['description']}\n"
        text += f"📊 درآمد/کارایی: {item['value']}\n\n"
    
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )

async def select_war_target(self, query, data):
    """انتخاب هدف برای جنگ"""
    user_id = query.from_user.id
    target_country_id = int(data.replace("war_target_", ""))
    
    # ذخیره هدف موقت
    context.user_data['war_target'] = target_country_id
    self.user_states[user_id] = 'declaring_war_reason'
    
    target_country = self.db.get_country(target_country_id)
    
    await query.edit_message_text(
        f"⚔️ **اعلام جنگ به {target_country['name']}**\n\n"
        f"رهبر: {target_country['leader_name']}\n\n"
        "📝 لطفا دلیل جنگ خود را شرح دهید:\n"
        "(دلیل شما توسط هوش مصنوعی بررسی خواهد شد)",
        parse_mode=ParseMode.MARKDOWN
    )

async def process_war_reason(self, update: Update, message_text: str):
    """پردازش دلیل جنگ با هوش مصنوعی"""
    user_id = update.effective_user.id
    war_reason = message_text.strip()
    
    # بررسی دلیل با هوش مصنوعی
    is_valid, ai_response = await self.gemini.validate_war_reason(war_reason)
    
    if not is_valid:
        await update.message.reply_text(
            f"❌ دلیل جنگ شما توسط سیستم تایید نشد!\n\n"
            f"💡 نظر هوش مصنوعی:\n{ai_response}\n\n"
            "لطفا دلیل منطقی‌تری ارائه دهید."
        )
        return
    
    # دریافت هدف از context
    target_country_id = self.user_states.get(f'{user_id}_war_target')
    
    if not target_country_id:
        await update.message.reply_text("❌ خطایی رخ داد! لطفا مجددا تلاش کنید.")
        return
    
    # ایجاد جنگ جدید
    war_id = self.battle.create_war(
        attacker_user_id=user_id,
        defender_country_id=target_country_id,
        reason=war_reason,
        ai_validation=ai_response
    )
    
    # حذف وضعیت
    del self.user_states[user_id]
    if f'{user_id}_war_target' in self.user_states:
        del self.user_states[f'{user_id}_war_target']
    
    await update.message.reply_text(
        f"✅ جنگ با موفقیت اعلام شد!\n\n"
        f"🆔 کد جنگ: {war_id}\n"
        f"✅ دلیل شما تایید شد.\n\n"
        f"💡 نظر هوش مصنوعی:\n{ai_response}\n\n"
        "📢 اکنون نوبت شما برای حمله اول است.\n"
        "از دستور /attack استفاده کنید."
    )

if __name__ == "__main__":
    bot = WarGameBot()
    bot.run()