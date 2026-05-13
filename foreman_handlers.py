"""Обработчики для меню прораба и отчётов"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from config import logger
from database import get_user_by_id, update_foreman, get_foreman_objects
from utils import is_admin, check_foreman_has_object
from states import FOREMAN_MENU, EDIT_MY_DATA, WAITING_FOR_MY_NEW_VALUE, SELECT_OBJECT_FOR_REPORT
from handlers.report_handlers import select_object_for_report

# ============ МЕНЮ ПРОРАБА ============

async def foreman_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать меню прораба"""
    user_id = update.effective_user.id if update.effective_user else 0
    
    keyboard = [
        [InlineKeyboardButton("📊 Отчёты", callback_data='reports')],
        [InlineKeyboardButton("👤 Мои данные", callback_data='edit_my_data')]
    ]
    
    if is_admin(user_id):
        keyboard.append([InlineKeyboardButton("🔧 Режим админа", callback_data='switch_to_admin_mode')])

    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text="📋 Меню прораба. Выберите действие:",
            reply_markup=reply_markup
        )
    elif update.message:
        await update.message.reply_text(
            text="📋 Меню прораба. Выберите действие:",
            reply_markup=reply_markup
        )
    
    return FOREMAN_MENU

async def foreman_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback'ов из меню прораба"""
    if update.callback_query is None or update.effective_user is None:
        return FOREMAN_MENU
        
    user_id = update.effective_user.id
    query = update.callback_query
    await query.answer()
    
    if query.data == 'reports':
        return await reports_menu(update, context)
    elif query.data == 'edit_my_data':
        return await edit_my_data(update, context)
    elif query.data in ['morning_report', 'evening_report', 'intermediate_report', 'weekly_report']:
        return await select_object_for_report(update, context)
    elif query.data == 'back_to_foreman_menu':
        return await foreman_menu(update, context)
    elif query.data == 'switch_to_admin_mode':
        if not is_admin(user_id):
            await query.edit_message_text("У вас нет прав для этого действия.")
            return FOREMAN_MENU
        if context.user_data is None:
            context.user_data = {}
        context.user_data['admin_mode'] = 'admin'
        from handlers.common_handlers import admin_menu
        return await admin_menu(update, context)
    
    return FOREMAN_MENU

async def reports_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню выбора типа отчёта"""
    user_id = update.effective_user.id if update.effective_user else 0
    has_object = await check_foreman_has_object(user_id)
    
    if not has_object:
        keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data='back_to_foreman_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        if update.callback_query:
            await update.callback_query.answer()
            await update.callback_query.edit_message_text(
                text="❌ Вы не назначены ни на один объект.\nОбратитесь к администратору для назначения на объект.",
                reply_markup=reply_markup
            )
        return FOREMAN_MENU
    
    keyboard = [
        [InlineKeyboardButton("🌅 Утренний", callback_data='morning_report')],
        [InlineKeyboardButton("📍 Промежуточный", callback_data='intermediate_report')],
        [InlineKeyboardButton("🌇 Вечерний", callback_data='evening_report')],
        [InlineKeyboardButton("📆 Еженедельный", callback_data='weekly_report')],
        [InlineKeyboardButton("◀️ Назад", callback_data='back_to_foreman_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text="📝 Выберите тип отчёта:",
            reply_markup=reply_markup
        )
    
    return FOREMAN_MENU

# ============ РЕДАКТИРОВАНИЕ ДАННЫХ ПРОРАБА ============

async def edit_my_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Редактирование собственных данных прораба"""
    if not update.effective_user:
        return FOREMAN_MENU
    
    user_id = update.effective_user.id
    foreman = get_user_by_id(user_id)
    
    if not foreman:
        if update.callback_query:
            await update.callback_query.answer()
            await update.callback_query.edit_message_text("❌ Вы не найдены в базе данных прорабов.")
        return FOREMAN_MENU
    
    keyboard = [
        [InlineKeyboardButton("👤 ФИО", callback_data="edit_my_name")],
        [InlineKeyboardButton("📞 Телефон", callback_data="edit_my_phone")],
        [InlineKeyboardButton("◀️ Назад", callback_data='foreman_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = f"📋 Ваши текущие данные:\n\n"
    text += f"👤 ФИО: {foreman.get('name', 'Не указано')}\n"
    text += f"📞 Телефон: {foreman.get('phone', 'Не указан')}\n"
    text += f"📱 Telegram ID: {foreman.get('telegram_id', 'Не указан')}\n\n"
    text += "Что хотите изменить?"
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text=text, reply_markup=reply_markup)
    elif update.message:
        await update.message.reply_text(text=text, reply_markup=reply_markup)
    
    return EDIT_MY_DATA

async def edit_my_data_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора поля для изменения"""
    query = update.callback_query
    if not query:
        return EDIT_MY_DATA
    
    await query.answer()
    
    if query.data == "edit_my_name":
        if context.user_data is not None:
            context.user_data['edit_my_field'] = 'name'
        await query.edit_message_text("Введите новое ФИО:")
        return WAITING_FOR_MY_NEW_VALUE
    elif query.data == "edit_my_phone":
        if context.user_data is not None:
            context.user_data['edit_my_field'] = 'phone'
        await query.edit_message_text("Введите новый номер телефона:")
        return WAITING_FOR_MY_NEW_VALUE
    elif query.data == 'foreman_menu':
        return await foreman_menu(update, context)
    
    return EDIT_MY_DATA

async def process_my_new_value(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка нового значения поля"""
    if not update.message or not update.message.text:
        await update.message.reply_text("❌ Пожалуйста, введите корректное значение.")
        return WAITING_FOR_MY_NEW_VALUE
    
    if not update.effective_user:
        await update.message.reply_text("❌ Ошибка: пользователь не определен.")
        return FOREMAN_MENU
    
    user_id = update.effective_user.id
    new_value = update.message.text.strip()
    field = context.user_data.get('edit_my_field') if context.user_data else None
    
    if not field:
        await update.message.reply_text("❌ Ошибка: поле не определено.")
        return FOREMAN_MENU
    
    try:
        update_foreman(user_id, {field: new_value})
        field_name = "ФИО" if field == "name" else "Телефон"
        await update.message.reply_text(f"✅ {field_name} успешно обновлено!")
        
        if context.user_data:
            context.user_data.pop('edit_my_field', None)
        
        return await foreman_menu(update, context)
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка при обновлении данных: {str(e)}")
        return FOREMAN_MENU

# ============ ОБРАБОТЧИКИ ДЛЯ КОМАНД С КЛАВИАТУРЫ ============

async def handle_morning_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать утренний отчет"""
    user_id = update.effective_user.id if update.effective_user else 0
    
    has_object = await check_foreman_has_object(user_id)
    if not has_object:
        keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data='back_to_foreman_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "❌ Вы не назначены ни на один объект.\nОбратитесь к администратору.",
            reply_markup=reply_markup
        )
        return FOREMAN_MENU
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['report_type'] = 'morning_report'
    
    return await select_object_for_report(update, context)

async def handle_evening_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать вечерний отчет"""
    user_id = update.effective_user.id if update.effective_user else 0
    
    has_object = await check_foreman_has_object(user_id)
    if not has_object:
        keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data='back_to_foreman_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "❌ Вы не назначены ни на один объект.\nОбратитесь к администратору.",
            reply_markup=reply_markup
        )
        return FOREMAN_MENU
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['report_type'] = 'evening_report'
    
    return await select_object_for_report(update, context)

async def handle_intermediate_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать промежуточный отчет"""
    user_id = update.effective_user.id if update.effective_user else 0
    
    has_object = await check_foreman_has_object(user_id)
    if not has_object:
        keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data='back_to_foreman_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "❌ Вы не назначены ни на один объект.\nОбратитесь к администратору.",
            reply_markup=reply_markup
        )
        return FOREMAN_MENU
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['report_type'] = 'intermediate_report'
    
    return await select_object_for_report(update, context)

async def handle_weekly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать еженедельный отчет"""
    user_id = update.effective_user.id if update.effective_user else 0
    
    has_object = await check_foreman_has_object(user_id)
    if not has_object:
        keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data='back_to_foreman_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "❌ Вы не назначены ни на один объект.\nОбратитесь к администратору.",
            reply_markup=reply_markup
        )
        return FOREMAN_MENU
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['report_type'] = 'weekly_report'
    
    return await select_object_for_report(update, context)

async def handle_reports_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик меню отчетов"""
    return await reports_menu(update, context)

# ============ ВОПРОС О РАБОЧЕМ ДНЕ ============

async def handle_workday_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса о рабочем дне для утреннего отчёта"""
    if not update.callback_query:
        return WAITING_FOR_WORKDAY_ANSWER
    
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id if query.from_user else 0
    today = datetime.datetime.now(PYTZ_TIMEZONE).strftime('%Y-%m-%d')
    
    if query.data == "workday_yes":
        if context.bot_data is None:
            context.bot_data = {}
        context.bot_data[f"workday_{user_id}_{today}"] = "yes"
        
        await query.edit_message_text(
            "✅ Понятно, хорошего выходного!\n\n"
            "Спасибо за информацию. Вечернее напоминание отправлено не будет.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🏠 Главное меню", callback_data='foreman_menu')
            ]])
        )
        
        if context.user_data is not None:
            context.user_data.pop('selected_object', None)
            context.user_data.pop('report_type', None)
            context.user_data.pop('report_date', None)
        
        return FOREMAN_MENU
        
    elif query.data == "workday_no":
        if context.bot_data is None:
            context.bot_data = {}
        context.bot_data[f"workday_{user_id}_{today}"] = "no"
        
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date')
        
        if not selected_object or not report_date:
            await query.edit_message_text(
                "❌ Ошибка: данные отчёта не найдены.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🏠 Главное меню", callback_data='foreman_menu')
                ]])
            )
            return FOREMAN_MENU
        
        object_name = selected_object.get('name', 'Неизвестный объект')
        date_str = report_date.strftime("%d.%m.%Y")
        
        await query.edit_message_text(
            text=f"Утренний отчёт для объекта: {object_name}\nДата: {date_str}\n\nКакая погода?",
            reply_markup=None
        )
        return WAITING_FOR_MORNING_WEATHER
        
    elif query.data == "reports":
        return await reports_menu(update, context)
    
    return WAITING_FOR_WORKDAY_ANSWER

# ============ ВЫБОР ОБЪЕКТА ЧЕРЕЗ ТЕКСТОВУЮ КЛАВИАТУРУ ============

async def handle_object_selection_from_keyboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора объекта через текстовую клавиатуру"""
    if not update.message or not update.message.text:
        return SELECT_OBJECT_FOR_REPORT
    
    text = update.message.text
    user_id = update.effective_user.id if update.effective_user else 0
    
    if text == "◀️ Назад":
        await update.message.reply_text(
            "Главное меню. Выберите действие:",
            reply_markup=None
        )
        return await foreman_menu(update, context)
    
    if text.startswith("🏗 "):
        object_name = text.replace("🏗 ", "")
        
        from database import get_foreman_objects
        objects = get_foreman_objects(user_id)
        selected_object = None
        
        for obj in objects:
            if obj and obj.get('name') == object_name:
                selected_object = obj
                break
        
        if not selected_object:
            await update.message.reply_text(
                "❌ Объект не найден. Попробуйте еще раз.",
                reply_markup=None
            )
            return await foreman_menu(update, context)
        
        if context.user_data is None:
            context.user_data = {}
        context.user_data['selected_object'] = selected_object
        
        report_type = context.user_data.get('report_type', '')
        
        report_type_names = {
            'morning_report': 'Утренний',
            'evening_report': 'Вечерний', 
            'intermediate_report': 'Промежуточный',
            'weekly_report': 'Еженедельный'
        }
        
        report_name = report_type_names.get(report_type, 'Неизвестный')
        
        if report_type == 'weekly_report':
            keyboard = [
                [InlineKeyboardButton("📅 Прошлая неделя", callback_data='date_last_week')],
                [InlineKeyboardButton("📅 Текущая неделя", callback_data='date_current_week')],
                [InlineKeyboardButton("📅 Другая дата", callback_data='date_custom')],
                [InlineKeyboardButton("◀️ Назад", callback_data='reports')]
            ]
        else:
            keyboard = [
                [InlineKeyboardButton("📅 Сегодня", callback_data='date_today')],
                [InlineKeyboardButton("📅 Вчера", callback_data='date_yesterday')],
                [InlineKeyboardButton("📅 Другая дата", callback_data='date_custom')],
                [InlineKeyboardButton("◀️ Назад", callback_data='reports')]
            ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"{report_name} отчёт для объекта: {object_name}\n\nВыберите дату отчёта:",
            reply_markup=reply_markup
        )
        return WAITING_FOR_REPORT_DATE
    
    await update.message.reply_text(
        "Пожалуйста, выберите объект из предложенных вариантов или нажмите 'Назад'."
    )
    return SELECT_OBJECT_FOR_REPORT

# ============ ВОПРОС О РАБОЧЕМ ДНЕ (ПЕРЕД УТРЕННИМ ОТЧЁТОМ) ============

async def ask_workday_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Спросить прораба, рабочий ли сегодня день перед утренним отчётом"""
    if not update.callback_query:
        return ASK_WORKDAY
    
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id if update.effective_user else 0
    today = datetime.datetime.now(PYTZ_TIMEZONE).strftime('%Y-%m-%d')
    
    if query.data == "workday_yes":
        # Сегодня выходной - сохраняем статус и завершаем отчёт
        if context.bot_data is None:
            context.bot_data = {}
        context.bot_data[f"workday_{user_id}_{today}"] = "yes"
        
        await query.edit_message_text(
            "✅ Понятно, хорошего выходного!\n\n"
            "Спасибо за информацию. Утренний отчёт не требуется.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🏠 Главное меню", callback_data='foreman_menu')
            ]])
        )
        
        # Очищаем контекст
        if context.user_data is not None:
            context.user_data.pop('selected_object', None)
            context.user_data.pop('report_type', None)
            context.user_data.pop('report_date', None)
        
        return FOREMAN_MENU
        
    elif query.data == "workday_no":
        # Сегодня рабочий день - продолжаем заполнение отчёта
        if context.bot_data is None:
            context.bot_data = {}
        context.bot_data[f"workday_{user_id}_{today}"] = "no"
        
        # Получаем данные из контекста
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date')
        
        if not selected_object or not report_date:
            await query.edit_message_text(
                "❌ Ошибка: данные отчёта не найдены.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🏠 Главное меню", callback_data='foreman_menu')
                ]])
            )
            return FOREMAN_MENU
        
        object_name = selected_object.get('name', 'Неизвестный объект')
        date_str = report_date.strftime("%d.%m.%Y")
        
        # Спрашиваем погоду (НЕ количество рабочих - порядок изменён!)
        await query.edit_message_text(
            text=f"🌅 Утренний отчёт для объекта: {object_name}\nДата: {date_str}\n\n🌤 Какая сегодня погода?",
            reply_markup=None
        )
        return WAITING_FOR_MORNING_WEATHER
    
    return ASK_WORKDAY

# Добавить функцию для обработки погоды (потом количество рабочих)
async def process_morning_weather_first(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка погоды в утреннем отчёте (сначала погода, потом рабочие)"""
    if not update.message or not update.message.text:
        return WAITING_FOR_MORNING_WEATHER
    
    context.user_data['morning_weather'] = update.message.text
    
    await update.message.reply_text("👷 Введите количество рабочих на объекте:")
    return WAITING_FOR_MORNING_WORKERS