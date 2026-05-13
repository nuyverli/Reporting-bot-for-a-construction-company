"""Общие обработчики (start, menu, и т.д.)"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import ContextTypes, ConversationHandler

from config import logger
from utils import is_admin
from database import get_user_by_id
from states import ADMIN_MENU, FOREMAN_MENU

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    if update.effective_user is None or update.message is None:
        return
        
    user = update.effective_user
    user_id = user.id
    
    print("привет это тест")
    
    if is_admin(user_id):
        # Приветствие для администратора
        await update.message.reply_text(
            f"👋 Здравствуйте, {user.first_name}!\n\n"
            "🤖 *Строительный бот*\n"
            "Вы вошли как *администратор*.\n\n"
            "📌 *Ваши возможности:*\n"
            "• 👷‍♂️ Управление прорабами\n"
            "• 🏗 Управление объектами\n"
            "• 🛂 Управление администраторами\n"
            "• 💵 Управление сметами\n"
            "• 👤 Режим прораба\n\n"
            "Выберите раздел:",
            parse_mode="Markdown"
        )
        keyboard = [
            [InlineKeyboardButton("👷‍♂️ Прорабы", callback_data='foremen')],
            [InlineKeyboardButton("🏗 Объекты", callback_data='objects')],
            [InlineKeyboardButton("🛂 Админы", callback_data='admins')],
            [InlineKeyboardButton("💵 Сметы", callback_data='estimates')],
            [InlineKeyboardButton("👤 Режим прораба", callback_data='switch_to_foreman_mode')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Панель администратора:", reply_markup=reply_markup)
        return ADMIN_MENU
    else:
        user_data = get_user_by_id(user_id)
        if user_data:
            await update.message.reply_text(
                f"👋 Здравствуйте, {user_data['name']}!\n\n"
                "🤖 *Строительный бот*\n"
                "Вы вошли как *прораб*.\n\n"
                "📌 *Ваши возможности:*\n"
                "• 📝 Отправка отчётов\n"
                "• ⚙️ Редактирование данных\n\n"
                "Используйте кнопки меню.",
                parse_mode="Markdown"
            )
            keyboard = [
                [InlineKeyboardButton("📝 Отчёты", callback_data='reports')],
                [InlineKeyboardButton("⚙️ Изменить данные", callback_data='edit_my_data')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text("Главное меню:", reply_markup=reply_markup)
            return FOREMAN_MENU
        else:
            await update.message.reply_text(
                "❌ У вас нет доступа к боту.\n\n"
                "Обратитесь к администратору для добавления в систему."
            )
            return ConversationHandler.END

async def menu_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /menu"""
    if update.effective_user is None or update.message is None:
        return
        
    user = update.effective_user
    user_id = user.id
    
    if is_admin(user_id):
        keyboard = [
            [InlineKeyboardButton("👷‍♂️ Прорабы", callback_data='foremen')],
            [InlineKeyboardButton("🏗 Объекты", callback_data='objects')],
            [InlineKeyboardButton("🛂 Админы", callback_data='admins')],
            [InlineKeyboardButton("💵 Сметы", callback_data='estimates')],
            [InlineKeyboardButton("👤 Режим прораба", callback_data='switch_to_foreman_mode')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Панель администратора. Выберите раздел:", reply_markup=reply_markup)
        return ADMIN_MENU
    else:
        user_data = get_user_by_id(user_id)
        if user_data:
            keyboard = [
                [InlineKeyboardButton("📝 Отчёты", callback_data='reports')],
                [InlineKeyboardButton("⚙️ Изменить данные", callback_data='edit_my_data')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text("Главное меню. Выберите действие:", reply_markup=reply_markup)
            return FOREMAN_MENU
        else:
            await update.message.reply_text("У вас нет доступа к боту.")
            return ConversationHandler.END

async def handle_keyboard_commands(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команд с постоянной клавиатуры"""
    if not update.message or not update.message.text:
        return
    
    user_id = update.effective_user.id if update.effective_user else 0
    text = update.message.text
    
    if text == "🏠 Главное меню" or text == "/menu":
        return await menu_command(update, context)
    
    # Для администраторов
    if is_admin(user_id):
        if context.user_data and context.user_data.get('admin_mode') == 'foreman':
            # Администратор в режиме прораба
            from handlers.foreman_handlers import foreman_menu
            return await foreman_menu(update, context)
        else:
            return await admin_menu(update, context)
    else:
        user_data = get_user_by_id(user_id)
        if user_data:
            from handlers.foreman_handlers import foreman_menu
            return await foreman_menu(update, context)
        else:
            await update.message.reply_text("У вас нет доступа к боту.")
            return

async def admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать меню администратора"""
    keyboard = [
        [InlineKeyboardButton("👷‍♂️ Прорабы", callback_data='foremen')],
        [InlineKeyboardButton("🏗 Объекты", callback_data='objects')],
        [InlineKeyboardButton("🛂 Админы", callback_data='admins')],
        [InlineKeyboardButton("💵 Сметы", callback_data='estimates')],
        [InlineKeyboardButton("👤 Режим прораба", callback_data='switch_to_foreman_mode')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text="Панель администратора. Выберите раздел:",
            reply_markup=reply_markup
        )
    elif update.message:
        await update.message.reply_text(
            text="Панель администратора. Выберите раздел:",
            reply_markup=reply_markup
        )
    
    return ADMIN_MENU

async def _post_init(application):
    """Post init callback for bot"""
    bot_info = await application.bot.get_me()
    logger.info(f"Bot info: {bot_info}")
    
    commands = [
        BotCommand("start", "Начать работу с ботом"),
        BotCommand("menu", "Показать главное меню")
    ]
    await application.bot.set_my_commands(commands)