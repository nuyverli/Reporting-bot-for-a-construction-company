"""Обработчики отчётов (утренние, вечерние, промежуточные, еженедельные)"""

import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from config import logger, PYTZ_TIMEZONE
from database import (
    get_foreman_objects, get_object_by_id, get_user_by_id,
    save_morning_report, save_evening_report, save_intermediate_report,
    save_weekly_works_report, update_work_completed_volume, get_object_estimate
)
from utils import send_notification_to_group, check_foreman_has_object
from states import (
    FOREMAN_MENU, SELECT_OBJECT_FOR_REPORT, WAITING_FOR_REPORT_DATE,
    WAITING_FOR_CUSTOM_DATE, WAITING_FOR_MORNING_WORKERS, WAITING_FOR_MORNING_ITP,
    WAITING_FOR_MORNING_EQUIPMENT, WAITING_FOR_MORNING_INFO, WAITING_FOR_EVENING_WORK,
    WAITING_FOR_EVENING_EQUIPMENT, WAITING_FOR_EVENING_PLAN, WAITING_FOR_EVENING_INFO,
    WAITING_FOR_EVENING_WEATHER, WAITING_FOR_INTERMEDIATE_INFO, WAITING_FOR_PHOTOS,
    WEEKLY_REPORT_METHOD_SELECTION, WAITING_FOR_EXCEL_FILE, WAITING_FOR_WORK_CODE_SEARCH,
    WAITING_FOR_WORK_VOLUME, WORK_CODE_SELECTION, WAITING_FOR_EQUIPMENT_QUESTION,
    WAITING_FOR_ITP_CUSTOM_NUMBER
)

# ============ ВЫБОР ОБЪЕКТА ДЛЯ ОТЧЁТА ============

async def select_object_for_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать выбор объекта для создания отчёта"""
    if not update.callback_query:
        return FOREMAN_MENU
    
    user_id = update.effective_user.id if update.effective_user else 0
    report_type = update.callback_query.data
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['report_type'] = report_type
    
    objects = get_foreman_objects(user_id)
    
    if not objects:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text="❌ Вы не назначены ни на один объект.\nОбратитесь к администратору.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data='back_to_foreman_menu')
            ]])
        )
        return FOREMAN_MENU
    
    if len(objects) == 1:
        context.user_data['selected_object'] = objects[0]
        return await start_report_creation(update, context, report_type)
    
    # Несколько объектов - показываем выбор
    keyboard = []
    for obj in objects:
        if obj and '_id' in obj:
            object_name = obj.get('name', 'Неизвестный объект')
            keyboard.append([InlineKeyboardButton(
                f"🏗 {object_name}",
                callback_data=f'select_obj_{str(obj["_id"])}'
            )])
    
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='reports')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.callback_query.answer()
    await update.callback_query.edit_message_text(
        text="🏗 Выберите объект для создания отчёта:",
        reply_markup=reply_markup
    )
    
    return SELECT_OBJECT_FOR_REPORT

async def process_object_selection_for_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора объекта для отчёта"""
    if not update.callback_query or not update.callback_query.data:
        return FOREMAN_MENU
    
    callback_data = update.callback_query.data
    if not callback_data.startswith('select_obj_'):
        return FOREMAN_MENU
    
    object_id = callback_data.replace('select_obj_', '')
    selected_object = get_object_by_id(object_id)
    
    if not selected_object:
        await update.callback_query.answer("Объект не найден!")
        return SELECT_OBJECT_FOR_REPORT
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['selected_object'] = selected_object
    report_type = context.user_data.get('report_type', '')
    
    return await start_report_creation(update, context, report_type)

# ============ ВЫБОР ДАТЫ ДЛЯ ОТЧЁТА ============

async def start_report_creation(update: Update, context: ContextTypes.DEFAULT_TYPE, report_type: str):
    """Начать создание отчёта с выбором даты"""
    if not update.callback_query:
        return FOREMAN_MENU
    
    selected_object = context.user_data.get('selected_object')
    if not selected_object:
        return FOREMAN_MENU
    
    object_name = selected_object.get('name', 'Неизвестный объект')
    
    report_names = {
        'morning_report': 'Утренний', 'evening_report': 'Вечерний',
        'intermediate_report': 'Промежуточный', 'weekly_report': 'Еженедельный'
    }
    report_name = report_names.get(report_type, 'Неизвестный')
    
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
    
    await update.callback_query.answer()
    await update.callback_query.edit_message_text(
        text=f"{report_name} отчёт для объекта: {object_name}\n\n📅 Выберите дату отчёта:",
        reply_markup=reply_markup
    )
    
    return WAITING_FOR_REPORT_DATE

async def process_report_date_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора даты отчёта"""
    if not update.callback_query:
        return WAITING_FOR_REPORT_DATE
    
    query = update.callback_query
    await query.answer()
    
    selected_object = context.user_data.get('selected_object')
    if not selected_object:
        return FOREMAN_MENU
    
    object_name = selected_object.get('name', 'Неизвестный объект')
    report_type = context.user_data.get('report_type', '')
    
    if report_type == 'weekly_report' and query.data == 'date_last_week':
        today = datetime.datetime.now(PYTZ_TIMEZONE)
        start_of_this_week = today - datetime.timedelta(days=today.weekday())
        start_of_last_week = start_of_this_week - datetime.timedelta(days=7)
        context.user_data['report_date'] = start_of_last_week
        return await start_report_input(update, context, report_type, object_name, start_of_last_week)
        
    elif report_type == 'weekly_report' and query.data == 'date_current_week':
        today = datetime.datetime.now(PYTZ_TIMEZONE)
        start_of_this_week = today - datetime.timedelta(days=today.weekday())
        context.user_data['report_date'] = start_of_this_week
        return await start_report_input(update, context, report_type, object_name, start_of_this_week)
    
    elif query.data == 'date_today':
        report_date = datetime.datetime.now(PYTZ_TIMEZONE)
        context.user_data['report_date'] = report_date
        return await start_report_input(update, context, report_type, object_name, report_date)
        
    elif query.data == 'date_yesterday':
        report_date = datetime.datetime.now(PYTZ_TIMEZONE) - datetime.timedelta(days=1)
        context.user_data['report_date'] = report_date
        return await start_report_input(update, context, report_type, object_name, report_date)
        
    elif query.data == 'date_custom':
        await query.edit_message_text(
            text="📅 Введите дату отчёта в формате ДД.ММ.ГГГГ (например: 22.06.2025):",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data='back_to_date_selection')
            ]])
        )
        return WAITING_FOR_CUSTOM_DATE
        
    elif query.data == 'reports':
        from handlers.foreman_handlers import reports_menu
        return await reports_menu(update, context)
        
    elif query.data == 'back_to_date_selection':
        return await start_report_creation(update, context, report_type)
    
    return WAITING_FOR_REPORT_DATE

async def process_custom_date_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода пользовательской даты"""
    if not update.message or not update.message.text:
        return WAITING_FOR_CUSTOM_DATE
    
    date_text = update.message.text.strip()
    
    try:
        parsed_date = datetime.datetime.strptime(date_text, "%d.%m.%Y")
        now = datetime.datetime.now(PYTZ_TIMEZONE)
        report_date = parsed_date.replace(
            hour=now.hour, minute=now.minute, second=now.second,
            tzinfo=PYTZ_TIMEZONE
        )
        
        report_type = context.user_data.get('report_type', '')
        if report_type == 'weekly_report':
            weekday = report_date.weekday()
            start_of_week = report_date - datetime.timedelta(days=weekday)
            report_date = start_of_week
        
        context.user_data['report_date'] = report_date
        
        selected_object = context.user_data.get('selected_object')
        object_name = selected_object.get('name', 'Неизвестный объект')
        
        return await start_report_input_from_message(update, context, report_type, object_name, report_date)
        
    except ValueError:
        await update.message.reply_text(
            "❌ Неправильный формат даты. Используйте ДД.ММ.ГГГГ. Попробуйте снова:"
        )
        return WAITING_FOR_CUSTOM_DATE

# ============ НАЧАЛО ВВОДА ДАННЫХ ОТЧЁТА ============

async def start_report_input(update: Update, context: ContextTypes.DEFAULT_TYPE, report_type: str, object_name: str, report_date):
    """Начать ввод данных для отчёта"""
    chat_id = update.effective_chat.id
    
    if report_type == 'morning_report':
        await context.bot.send_message(chat_id=chat_id, text="👷 Введите количество рабочих на объекте:")
        return WAITING_FOR_MORNING_WORKERS
        
    elif report_type == 'evening_report':
        await context.bot.send_message(chat_id=chat_id, text="📋 Какие работы были выполнены сегодня?")
        return WAITING_FOR_EVENING_WORK

    elif report_type == 'intermediate_report':
        await context.bot.send_message(chat_id=chat_id, text="💬 Предоставьте информацию, имеющую значение:")
        return WAITING_FOR_INTERMEDIATE_INFO

    elif report_type == 'weekly_report':
        keyboard = [
            [InlineKeyboardButton("📝 Ручной ввод", callback_data='weekly_manual')],
            [InlineKeyboardButton("📤 Загрузить Excel", callback_data='weekly_excel')],
            [InlineKeyboardButton("◀️ Назад", callback_data='reports')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await context.bot.send_message(
            chat_id=chat_id,
            text="📊 Выберите способ заполнения еженедельного отчета:",
            reply_markup=reply_markup
        )
        return WEEKLY_REPORT_METHOD_SELECTION
    
    return FOREMAN_MENU

async def start_report_input_from_message(update: Update, context: ContextTypes.DEFAULT_TYPE, report_type: str, object_name: str, report_date):
    """Начать ввод отчёта после выбора даты (из сообщения)"""
    date_str = report_date.strftime("%d.%m.%Y")
    
    if report_type == 'morning_report':
        await update.message.reply_text(
            f"🌅 Утренний отчёт для объекта: {object_name}\nДата: {date_str}\n\n👷 Введите количество рабочих:"
        )
        return WAITING_FOR_MORNING_WORKERS
    elif report_type == 'evening_report':
        await update.message.reply_text(
            f"🌇 Вечерний отчёт для объекта: {object_name}\nДата: {date_str}\n\n📋 Опишите выполненные работы:"
        )
        return WAITING_FOR_EVENING_WORK
    elif report_type == 'intermediate_report':
        await update.message.reply_text(
            f"📍 Промежуточный отчёт для объекта: {object_name}\nДата: {date_str}\n\n💬 Введите информацию:"
        )
        return WAITING_FOR_INTERMEDIATE_INFO
    elif report_type == 'weekly_report':
        keyboard = [
            [InlineKeyboardButton("📝 Ручной ввод", callback_data='weekly_manual')],
            [InlineKeyboardButton("📤 Загрузить Excel", callback_data='weekly_excel')],
            [InlineKeyboardButton("◀️ Назад", callback_data='reports')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            f"📆 Еженедельный отчёт для объекта: {object_name}\nДата: {date_str}\n\nВыберите способ ввода:",
            reply_markup=reply_markup
        )
        return WEEKLY_REPORT_METHOD_SELECTION
    
    return FOREMAN_MENU

# ============ УТРЕННИЙ ОТЧЁТ ============

async def process_morning_workers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка количества рабочих"""
    try:
        workers_count = int(update.message.text)
        context.user_data['morning_workers'] = workers_count
        
        keyboard = [
            [InlineKeyboardButton("1", callback_data="itp_1"),
             InlineKeyboardButton("2", callback_data="itp_2"),
             InlineKeyboardButton("Нету", callback_data="itp_0"),
             InlineKeyboardButton("Другое", callback_data="itp_other")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("📋 Укажите количество ИТР на объекте:", reply_markup=reply_markup)
        return WAITING_FOR_MORNING_ITP
    except ValueError:
        await update.message.reply_text("❌ Введите число:")
        return WAITING_FOR_MORNING_WORKERS

async def process_morning_itp_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора количества ИТР"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "itp_other":
        await query.edit_message_text("Введите количество ИТР:")
        return WAITING_FOR_ITP_CUSTOM_NUMBER
    
    itp_map = {"itp_1": 1, "itp_2": 2, "itp_0": 0}
    context.user_data['morning_itp'] = str(itp_map.get(query.data, 0))
    
    keyboard = [
        [InlineKeyboardButton("✅ Да", callback_data="equipment_yes"),
         InlineKeyboardButton("❌ Нет", callback_data="equipment_no")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("🚜 Планируется ли сегодня техника?", reply_markup=reply_markup)
    return WAITING_FOR_EQUIPMENT_QUESTION

async def process_itp_custom_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка пользовательского числа ИТР"""
    try:
        itp_count = int(update.message.text)
        context.user_data['morning_itp'] = itp_count
        
        keyboard = [
            [InlineKeyboardButton("✅ Да", callback_data="equipment_yes"),
             InlineKeyboardButton("❌ Нет", callback_data="equipment_no")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("🚜 Планируется ли сегодня техника?", reply_markup=reply_markup)
        return WAITING_FOR_EQUIPMENT_QUESTION
    except ValueError:
        await update.message.reply_text("❌ Введите число:")
        return WAITING_FOR_ITP_CUSTOM_NUMBER

async def handle_equipment_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса о технике"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "equipment_yes":
        await query.edit_message_text("🚜 Введите информацию о технике:", reply_markup=None)
        return WAITING_FOR_MORNING_EQUIPMENT
    elif query.data == "equipment_no":
        context.user_data['morning_equipment'] = 'Техники не было'
        await query.delete_message()
        await context.bot.send_message(
            chat_id=query.from_user.id,
            text="ℹ️ Есть ли дополнительные сведения, которые могут быть важны?"
        )
        return WAITING_FOR_MORNING_INFO
    
    return WAITING_FOR_EQUIPMENT_QUESTION

async def process_morning_equipment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка информации о технике"""
    context.user_data['morning_equipment'] = update.message.text
    await update.message.reply_text("ℹ️ Есть ли дополнительные сведения?")
    return WAITING_FOR_MORNING_INFO

async def process_morning_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Сохранение утреннего отчёта"""
    try:
        user_id = update.effective_user.id
        user_data = get_user_by_id(user_id)
        
        if not user_data:
            await update.message.reply_text("❌ Ошибка: пользователь не найден")
            return FOREMAN_MENU
        
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date', datetime.datetime.now(PYTZ_TIMEZONE))
        
        if not selected_object:
            await update.message.reply_text("❌ Ошибка: объект не выбран")
            return FOREMAN_MENU
        
        object_id = str(selected_object['_id'])
        object_name = selected_object.get('name', 'Неизвестный объект')
        
        save_morning_report(
            user_id=user_id, object_id=object_id,
            workers_count=context.user_data.get('morning_workers', 0),
            itp_data=context.user_data.get('morning_itp', ''),
            equipment=context.user_data.get('morning_equipment', ''),
            info=update.message.text, date=report_date
        )
        
        notification_text = (
            f"🌅 <b>Утренний отчёт!</b>\n\n"
            f"👷‍♂️ Прораб: {user_data.get('name')}\n"
            f"🏗 Объект: {object_name}\n"
            f"📅 Дата: {report_date.strftime('%d.%m.%Y')}\n"
            f"👥 Рабочих: {context.user_data.get('morning_workers', 0)}\n"
            f"📋 ИТР: {context.user_data.get('morning_itp', '')}"
        )
        await send_notification_to_group(context.bot, notification_text)
        
        await update.message.reply_text(f"✅ Утренний отчёт для '{object_name}' сохранён!")
        
        # Очистка контекста
        for key in ['morning_workers', 'morning_itp', 'morning_equipment', 'selected_object', 'report_type', 'report_date']:
            context.user_data.pop(key, None)
        
        from handlers.foreman_handlers import foreman_menu
        return await foreman_menu(update, context)
        
    except Exception as e:
        logger.error(f"Error saving morning report: {e}")
        await update.message.reply_text("❌ Ошибка при сохранении отчёта")
        return FOREMAN_MENU

# ============ ВЕЧЕРНИЙ ОТЧЁТ ============

async def process_evening_work(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выполненных работ"""
    context.user_data['evening_work'] = update.message.text
    await update.message.reply_text(
        "📸 Прикрепите фотографии с объекта (можно несколько).\n"
        "После загрузки всех фото отправьте команду /done для продолжения."
    )
    return WAITING_FOR_PHOTOS

async def process_evening_equipment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка информации о технике на завтра"""
    context.user_data['evening_equipment'] = update.message.text
    await update.message.reply_text("📅 Введите план на завтра:")
    return WAITING_FOR_EVENING_PLAN

async def process_evening_plan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка плана на завтра"""
    context.user_data['evening_plan'] = update.message.text
    await update.message.reply_text("ℹ️ Введите важную информацию:")
    return WAITING_FOR_EVENING_INFO

async def process_evening_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка важной информации"""
    context.user_data['evening_info'] = update.message.text
    await update.message.reply_text("🌤 Какая погода?")
    return WAITING_FOR_EVENING_WEATHER

async def process_evening_weather(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Сохранение вечернего отчёта"""
    try:
        user_id = update.effective_user.id
        user_data = get_user_by_id(user_id)
        
        if not user_data:
            await update.message.reply_text("❌ Ошибка: пользователь не найден")
            return FOREMAN_MENU
        
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date', datetime.datetime.now(PYTZ_TIMEZONE))
        
        if not selected_object:
            await update.message.reply_text("❌ Ошибка: объект не выбран")
            return FOREMAN_MENU
        
        object_id = str(selected_object['_id'])
        object_name = selected_object.get('name', 'Неизвестный объект')
        
        photos = context.user_data.get('evening_report_photos', [])
        photo_count = len(photos)
        
        save_evening_report(
            user_id=user_id, object_id=object_id,
            completed_work=context.user_data.get('evening_work', ''),
            equipment=context.user_data.get('evening_equipment', ''),
            tomorrow_plan=context.user_data.get('evening_plan', ''),
            info=context.user_data.get('evening_info', ''),
            weather=update.message.text, photo_count=photo_count,
            drive_links=[], date=report_date
        )
        
        notification_text = (
            f"🌇 <b>Вечерний отчёт!</b>\n\n"
            f"👷‍♂️ Прораб: {user_data.get('name')}\n"
            f"🏗 Объект: {object_name}\n"
            f"📅 Дата: {report_date.strftime('%d.%m.%Y')}\n"
            f"📸 Фото: {photo_count} шт."
        )
        await send_notification_to_group(context.bot, notification_text)
        
        await update.message.reply_text(f"✅ Вечерний отчёт для '{object_name}' сохранён!")
        
        # Очистка контекста
        for key in ['evening_work', 'evening_equipment', 'evening_plan', 'evening_info', 'evening_report_photos', 'selected_object', 'report_type', 'report_date']:
            context.user_data.pop(key, None)
        
        from handlers.foreman_handlers import foreman_menu
        return await foreman_menu(update, context)
        
    except Exception as e:
        logger.error(f"Error saving evening report: {e}")
        await update.message.reply_text("❌ Ошибка при сохранении отчёта")
        return FOREMAN_MENU

# ============ ПРОМЕЖУТОЧНЫЙ ОТЧЁТ ============

async def process_intermediate_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка информации для промежуточного отчёта"""
    context.user_data['intermediate_info'] = update.message.text.strip()
    await update.message.reply_text(
        "📸 Теперь отправьте фотографии (можно несколько).\n"
        "После загрузки всех фото отправьте команду /done для продолжения."
    )
    return WAITING_FOR_PHOTOS

# ============ ОБРАБОТКА ФОТОГРАФИЙ ============

async def process_photos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка загруженных фотографий"""
    if update.message is None or update.message.photo is None:
        return WAITING_FOR_PHOTOS
    
    try:
        photo = update.message.photo[-1]
        photo_file = await photo.get_file()
        photo_bytes = await photo_file.download_as_bytearray()
        
        if context.user_data is None:
            context.user_data = {}
        
        if 'evening_report_photos' not in context.user_data:
            context.user_data['evening_report_photos'] = []
        
        context.user_data['evening_report_photos'].append({
            'file_id': photo.file_id,
            'data': photo_bytes,
            'file_name': f"photo_{len(context.user_data['evening_report_photos']) + 1}.jpg"
        })
        
        await update.message.reply_text(
            f"📸 Фото {len(context.user_data['evening_report_photos'])} получено!\n"
            "Можете отправить ещё фото или /done для продолжения."
        )
        return WAITING_FOR_PHOTOS
        
    except Exception as e:
        logger.error(f"Error processing photo: {e}")
        await update.message.reply_text("❌ Ошибка при обработке фото")
        return WAITING_FOR_PHOTOS

async def handle_done_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка команды /done для завершения загрузки фото"""
    if not update.message:
        return
    
    report_type = context.user_data.get('report_type')
    
    if report_type == 'evening_report':
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="🚜 Введите информацию о технике, которая потребуется завтра:"
        )
        return WAITING_FOR_EVENING_EQUIPMENT
    
    elif report_type == 'intermediate_report':
        return await save_intermediate_report_final(update, context)
    
    else:
        await update.message.reply_text("ℹ️ Команда /done сейчас не ожидается.")
        return FOREMAN_MENU

async def save_intermediate_report_final(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Сохранение промежуточного отчёта"""
    try:
        user_id = update.effective_user.id
        user_data = get_user_by_id(user_id)
        
        if not user_data:
            await update.message.reply_text("❌ Ошибка: пользователь не найден")
            return FOREMAN_MENU
        
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date', datetime.datetime.now(PYTZ_TIMEZONE))
        
        if not selected_object:
            await update.message.reply_text("❌ Ошибка: объект не выбран")
            return FOREMAN_MENU
        
        object_id = str(selected_object['_id'])
        object_name = selected_object.get('name', 'Неизвестный объект')
        intermediate_info = context.user_data.get('intermediate_info', '')
        photos = context.user_data.get('evening_report_photos', [])
        
        save_intermediate_report(
            user_id=user_id, object_id=object_id,
            comment=intermediate_info, photos=photos, date=report_date
        )
        
        notification_text = (
            f"📍 <b>Промежуточный отчёт!</b>\n\n"
            f"👷‍♂️ Прораб: {user_data.get('name')}\n"
            f"🏗 Объект: {object_name}\n"
            f"📅 Дата: {report_date.strftime('%d.%m.%Y')}\n"
            f"📸 Фото: {len(photos)} шт."
        )
        await send_notification_to_group(context.bot, notification_text)
        
        await update.message.reply_text(f"✅ Промежуточный отчёт для '{object_name}' сохранён!")
        
        for key in ['intermediate_info', 'evening_report_photos', 'selected_object', 'report_type', 'report_date']:
            context.user_data.pop(key, None)
        
        from handlers.foreman_handlers import foreman_menu
        return await foreman_menu(update, context)
        
    except Exception as e:
        logger.error(f"Error saving intermediate report: {e}")
        await update.message.reply_text("❌ Ошибка при сохранении отчёта")
        return FOREMAN_MENU

# ============ ЕЖЕНЕДЕЛЬНЫЙ ОТЧЁТ (Excel и ручной ввод) ============

async def process_weekly_method_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора метода ввода еженедельного отчёта"""
    query = update.callback_query
    await query.answer()
    
    if query.data == 'weekly_manual':
        await query.edit_message_text(
            text="🔍 Введите шифр работы для поиска в смете:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data='back_to_weekly_method')
            ]])
        )
        return WAITING_FOR_WORK_CODE_SEARCH
        
    elif query.data == 'weekly_excel':
        await query.edit_message_text(
            text="📊 Загрузите Excel файл с выполненными работами.\n\n"
                 "Файл должен содержать колонки:\n"
                 "• Код (шифр работы)\n"
                 "• Наименование\n"
                 "• Объем\n"
                 "• Единица измерения",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data='back_to_weekly_method')
            ]])
        )
        return WAITING_FOR_EXCEL_FILE
        
    elif query.data == 'back_to_weekly_method':
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date')
        
        if selected_object and report_date:
            object_name = selected_object.get('name')
            date_str = report_date.strftime("%d.%m.%Y")
            
            keyboard = [
                [InlineKeyboardButton("📝 Ручной ввод", callback_data='weekly_manual')],
                [InlineKeyboardButton("📤 Загрузить Excel", callback_data='weekly_excel')],
                [InlineKeyboardButton("◀️ Назад", callback_data='reports')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(
                text=f"📆 Еженедельный отчёт\nОбъект: {object_name}\nДата: {date_str}\n\nВыберите способ:",
                reply_markup=reply_markup
            )
        return WEEKLY_REPORT_METHOD_SELECTION
    
    return WEEKLY_REPORT_METHOD_SELECTION

async def process_work_code_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Поиск работы по шифру"""
    search_code = update.message.text.strip()
    selected_object = context.user_data.get('selected_object')
    
    if not selected_object:
        await update.message.reply_text("❌ Ошибка: объект не выбран")
        return FOREMAN_MENU
    
    object_id = str(selected_object['_id'])
    
    from database import search_works_in_estimate
    found_works = search_works_in_estimate(object_id, search_code)
    
    if not found_works:
        await update.message.reply_text(f"❌ Работы с шифром '{search_code}' не найдены.\nПопробуйте снова:")
        return WAITING_FOR_WORK_CODE_SEARCH
    
    context.user_data['found_works'] = found_works
    
    keyboard = []
    for i, work in enumerate(found_works[:10]):
        keyboard.append([InlineKeyboardButton(
            f"{work['code']} - {work['name']} ({work.get('unit', 'шт')})",
            callback_data=f'select_work_{i}'
        )])
    
    keyboard.append([InlineKeyboardButton("🔍 Новый поиск", callback_data='new_search')])
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_weekly_method')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(f"Найдено работ: {len(found_works)}\n\nВыберите работу:", reply_markup=reply_markup)
    return WORK_CODE_SELECTION

async def process_work_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора работы из списка"""
    query = update.callback_query
    await query.answer()
    
    if query.data == 'new_search':
        await query.edit_message_text(
            text="🔍 Введите шифр работы для поиска:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data='back_to_weekly_method')
            ]])
        )
        return WAITING_FOR_WORK_CODE_SEARCH
        
    elif query.data == 'back_to_weekly_method':
        return await process_weekly_method_selection(update, context)
        
    elif query.data.startswith('select_work_'):
        work_index = int(query.data.replace('select_work_', ''))
        found_works = context.user_data.get('found_works', [])
        
        if work_index < len(found_works):
            selected_work = found_works[work_index]
            context.user_data['selected_work'] = selected_work
            
            await query.edit_message_text(
                text=f"✅ Выбрана работа:\n"
                     f"🔧 Шифр: {selected_work['code']}\n"
                     f"📋 Название: selected_work['name']\n"
                     f"📏 Единица: {selected_work.get('unit', 'шт')}\n\n"
                     f"📊 Введите выполненный объем:",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад к поиску", callback_data='new_search')
                ]])
            )
            return WAITING_FOR_WORK_VOLUME
    
    return WORK_CODE_SELECTION

async def process_work_volume_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода объема работы"""
    try:
        volume = float(update.message.text.replace(',', '.'))
        selected_work = context.user_data.get('selected_work')
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date')
        
        if not selected_work or not selected_object:
            await update.message.reply_text("❌ Ошибка: данные не найдены")
            return FOREMAN_MENU
        
        object_name = selected_object.get('name', 'Неизвестный объект')
        date_str = report_date.strftime("%d.%m.%Y") if report_date else "неизвестно"
        
        if 'weekly_works' not in context.user_data:
            context.user_data['weekly_works'] = []
        
        context.user_data['weekly_works'].append({
            'code': selected_work['code'],
            'name': selected_work['name'],
            'unit': selected_work.get('unit', 'шт'),
            'volume': volume
        })
        
        await update.message.reply_text(
            f"✅ Работа добавлена!\n\n"
            f"🏗 Объект: {object_name}\n"
            f"📅 Дата: {date_str}\n"
            f"🔧 {selected_work['code']} - {selected_work['name']}: {volume} {selected_work.get('unit', 'шт')}\n\n"
            f"📊 Добавлено работ: {len(context.user_data['weekly_works'])}\n\n"
            f"Хотите добавить ещё?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("➕ Добавить ещё", callback_data='add_another_work')],
                [InlineKeyboardButton("✅ Завершить отчёт", callback_data='finish_weekly_report')]
            ])
        )
        return WEEKLY_REPORT_METHOD_SELECTION
        
    except ValueError:
        await update.message.reply_text("❌ Введите корректное число (например: 10.5):")
        return WAITING_FOR_WORK_VOLUME

async def process_excel_file_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка загрузки Excel файла для еженедельного отчёта"""
    if not update.message or not update.message.document:
        return WAITING_FOR_EXCEL_FILE
    
    document = update.message.document
    if not document.file_name.lower().endswith(('.xlsx', '.xls')):
        await update.message.reply_text("❌ Загрузите файл Excel (.xlsx или .xls)")
        return WAITING_FOR_EXCEL_FILE
    
    try:
        await update.message.reply_text("📊 Обрабатываю файл...")
        
        file = await document.get_file()
        file_bytes = await file.download_as_bytearray()
        
        import pandas as pd
        import io
        
        df = pd.read_excel(io.BytesIO(file_bytes))
        df.columns = df.columns.str.lower().str.strip()
        
        # Поиск нужных колонок
        code_col = name_col = volume_col = unit_col = None
        
        for col in df.columns:
            if 'код' in col or 'шифр' in col:
                code_col = col
            if 'наименование' in col or 'название' in col:
                name_col = col
            if 'объем' in col or 'количество' in col:
                volume_col = col
            if 'единица' in col:
                unit_col = col
        
        if not all([code_col, name_col, volume_col, unit_col]):
            await update.message.reply_text("❌ Не найдены нужные колонки в файле")
            return WAITING_FOR_EXCEL_FILE
        
        works = []
        for _, row in df.iterrows():
            try:
                code = str(row[code_col]).strip()
                if code == 'nan' or not code:
                    continue
                
                works.append({
                    'code': code,
                    'name': str(row[name_col]).strip(),
                    'volume': float(row[volume_col]),
                    'unit': str(row[unit_col]).strip()
                })
            except (ValueError, TypeError):
                continue
        
        if not works:
            await update.message.reply_text("❌ Нет валидных данных в файле")
            return WAITING_FOR_EXCEL_FILE
        
        context.user_data['weekly_works'] = works
        
        await update.message.reply_text(
            f"✅ Загружено работ: {len(works)}\n\n"
            f"Нажмите 'Завершить' для сохранения отчёта.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Завершить отчёт", callback_data='finish_weekly_report')],
                [InlineKeyboardButton("➕ Добавить вручную", callback_data='add_another_work')]
            ])
        )
        return WEEKLY_REPORT_METHOD_SELECTION
        
    except Exception as e:
        logger.error(f"Error processing Excel: {e}")
        await update.message.reply_text("❌ Ошибка при обработке файла")
        return WAITING_FOR_EXCEL_FILE

# ============ СТАРЫЕ ВЕРСИИ ОТЧЁТОВ ============

async def process_intermediate_facts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка фактов для промежуточного отчёта (старая версия)"""
    if not update.message or not update.message.text:
        return WAITING_FOR_INTERMEDIATE_FACTS
    
    try:
        from database import save_intermediate_report, get_user_by_id
        from google_services import add_intermediate_report
        
        user_id = update.effective_user.id if update.effective_user else 0
        user_data = get_user_by_id(user_id)
        
        if not user_data:
            await update.message.reply_text("Ошибка: пользователь не найден")
            return FOREMAN_MENU
        
        selected_object = context.user_data.get('selected_object')
        if not selected_object:
            await update.message.reply_text("❌ Ошибка: объект не выбран.")
            return FOREMAN_MENU
        
        report_date = context.user_data.get('report_date', datetime.datetime.now(PYTZ_TIMEZONE))
        object_id = str(selected_object['_id'])
        object_name = selected_object.get('name', 'Неизвестный объект')
        intermediate_comment = context.user_data.get('intermediate_comment', '')
        
        save_intermediate_report(
            user_id=user_id, object_id=object_id,
            comment=intermediate_comment, facts=update.message.text, date=report_date
        )
        
        add_intermediate_report(
            object_name=object_name, user_name=user_data.get('name', 'Неизвестно'),
            date=report_date, comment=intermediate_comment, facts=update.message.text
        )
        
        notification_text = (
            f"📍 <b>Промежуточный отчёт получен!</b>\n\n"
            f"👷‍♂️ <b>Прораб:</b> {user_data.get('name', 'Неизвестно')}\n"
            f"🏗 <b>Объект:</b> {object_name}\n"
            f"📅 <b>Дата:</b> {report_date.strftime('%d.%m.%Y')}"
        )
        await send_notification_to_group(context.bot, notification_text)
        
        await update.message.reply_text(f"✅ Промежуточный отчет для '{object_name}' сохранен!")
        
        for key in ['intermediate_comment', 'selected_object', 'report_type', 'report_date']:
            context.user_data.pop(key, None)
        
        from handlers.foreman_handlers import foreman_menu
        return await foreman_menu(update, context)
        
    except Exception as e:
        logger.error(f"Error saving intermediate report: {e}")
        await update.message.reply_text("Ошибка при сохранении отчета")
        return FOREMAN_MENU

async def process_weekly_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка сводки за неделю (старая версия)"""
    if not update.message or not update.message.text:
        return WAITING_FOR_WEEKLY_SUMMARY
    
    if context.user_data is not None:
        context.user_data['weekly_summary'] = update.message.text
    await update.message.reply_text("Опишите проблемы за неделю:")
    return WAITING_FOR_WEEKLY_PROBLEMS

async def process_weekly_problems(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка проблем за неделю (старая версия)"""
    if not update.message or not update.message.text:
        return WAITING_FOR_WEEKLY_PROBLEMS
    
    if context.user_data is not None:
        context.user_data['weekly_problems'] = update.message.text
    await update.message.reply_text("Введите планы на следующую неделю:")
    return WAITING_FOR_WEEKLY_PLANS

async def process_weekly_plans(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка планов и сохранение еженедельного отчёта (старая версия)"""
    if not update.message or not update.message.text:
        return WAITING_FOR_WEEKLY_PLANS
    
    try:
        from database import save_weekly_report, get_user_by_id
        from google_services import add_weekly_report
        
        user_id = update.effective_user.id if update.effective_user else 0
        user_data = get_user_by_id(user_id)
        
        if not user_data:
            await update.message.reply_text("Ошибка: пользователь не найден")
            return FOREMAN_MENU
        
        report_date = context.user_data.get('report_date', datetime.datetime.now(PYTZ_TIMEZONE))
        week_start = report_date - datetime.timedelta(days=report_date.weekday())
        week_end = week_start + datetime.timedelta(days=6)
        
        selected_object = context.user_data.get('selected_object')
        if not selected_object:
            await update.message.reply_text("❌ Ошибка: объект не выбран.")
            return FOREMAN_MENU
        
        object_id = str(selected_object['_id'])
        object_name = selected_object.get('name', 'Неизвестный объект')
        object_address = selected_object.get('address', 'Адрес не указан')
        
        weekly_summary = context.user_data.get('weekly_summary', '')
        weekly_problems = context.user_data.get('weekly_problems', '')
        
        save_weekly_report(
            user_id=user_id, object_id=object_id,
            summary=weekly_summary, problems=weekly_problems,
            next_week_plans=update.message.text, date=report_date
        )
        
        add_weekly_report(
            object_name=object_name, user_name=user_data.get('name', 'Неизвестно'),
            week_start=week_start, week_end=week_end, summary=weekly_summary,
            problems=weekly_problems, next_week_plans=update.message.text,
            works=context.user_data.get('weekly_works', []), object_address=object_address
        )
        
        await update.message.reply_text(f"✅ Еженедельный отчет для '{object_name}' сохранен!")
        
        for key in ['weekly_summary', 'weekly_problems', 'selected_object', 'report_type', 'report_date', 'weekly_works']:
            context.user_data.pop(key, None)
        
        from handlers.foreman_handlers import foreman_menu
        return await foreman_menu(update, context)
        
    except Exception as e:
        logger.error(f"Error saving weekly report: {e}")
        await update.message.reply_text("Ошибка при сохранении отчета")
        return FOREMAN_MENU

# ============ АЛЬТЕРНАТИВНЫЙ СТАРТ ОТЧЁТА ============

async def start_report_input_from_message(update: Update, context: ContextTypes.DEFAULT_TYPE, 
                                           report_type: str, object_name: str, report_date):
    """Начать ввод отчёта после выбора даты (альтернативная версия)"""
    if not update.message:
        return FOREMAN_MENU
        
    date_str = report_date.strftime("%d.%m.%Y")
    
    if report_type == 'morning_report':
        await update.message.reply_text(
            text=f"Утренний отчёт для объекта: {object_name}\nДата: {date_str}\n\nВведите количество рабочих на объекте:",
            reply_markup=None
        )
        return WAITING_FOR_MORNING_WORKERS
    elif report_type == 'evening_report':
        await update.message.reply_text(
            text=f"Вечерний отчёт для объекта: {object_name}\nДата: {date_str}\n\nОпишите выполненные работы:",
            reply_markup=None
        )
        return WAITING_FOR_EVENING_WORK
    elif report_type == 'intermediate_report':
        await update.message.reply_text(
            text=f"Промежуточный отчёт для объекта: {object_name}\nДата: {date_str}\n\nВведите комментарий:",
            reply_markup=None
        )
        return WAITING_FOR_INTERMEDIATE_INFO
    elif report_type == 'weekly_report':
        keyboard = [
            [InlineKeyboardButton("📝 Ручной ввод", callback_data='manual_weekly_input')],
            [InlineKeyboardButton("📤 Загрузить Excel", callback_data='excel_weekly_input')],
            [InlineKeyboardButton("◀️ Назад", callback_data='reports')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            text=f"Еженедельный отчёт для объекта: {object_name}\nДата: {date_str}\n\nВыберите способ ввода данных:",
            reply_markup=reply_markup
        )
        return WEEKLY_REPORT_METHOD_SELECTION
    
    return FOREMAN_MENU

# ============ СОХРАНЕНИЕ ПРОМЕЖУТОЧНОГО ОТЧЁТА С ФОТО ============

async def save_intermediate_report_with_photos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Сохранить промежуточный отчёт с фотографиями (через /done)"""
    try:
        from database import save_intermediate_report, get_user_by_id
        from google_services import add_intermediate_report
        
        user_id = update.effective_user.id
        user_data = get_user_by_id(user_id)
        
        if not user_data:
            await update.message.reply_text("Ошибка: пользователь не найден.")
            return FOREMAN_MENU
        
        selected_object = context.user_data.get('selected_object')
        report_date = context.user_data.get('report_date', datetime.datetime.now(PYTZ_TIMEZONE))
        object_id = str(selected_object['_id'])
        object_name = selected_object.get('name', 'Неизвестный объект')
        intermediate_info = context.user_data.get('intermediate_info', '')
        photos = context.user_data.get('evening_report_photos', [])
        
        # Обработка фото
        photo_count = len(photos)
        drive_links = []
        
        # Создаём папку для отчёта
        drive_folder_link = None
        try:
            from google_services import DRIVE_ROOT_ID, create_media_folder_path, get_folder_link
            
            if DRIVE_ROOT_ID and DRIVE_ROOT_ID != 'your_drive_root_folder_id':
                folder_id = create_media_folder_path(object_name, report_date)
                if folder_id:
                    drive_folder_link = get_folder_link(folder_id)
        except Exception as e:
            logger.error(f"Error creating report folder: {e}")
        
        # Загружаем фото на Google Drive
        if photo_count > 0:
            try:
                from google_services import upload_media_to_drive
                
                date_str = report_date.strftime("%Y-%m-%d")
                
                for i, photo_data in enumerate(photos):
                    file_result = upload_media_to_drive(
                        file_data=photo_data['data'],
                        file_name=f"intermediate_photo_{i+1}_{date_str}.jpg",
                        mime_type="image/jpeg",
                        object_name=object_name,
                        date=report_date
                    )
                    if file_result:
                        drive_links.append(file_result)
            except Exception as e:
                logger.error(f"Error uploading photos to Drive: {e}")
        
        # Сохраняем в базу
        save_intermediate_report(
            user_id=user_id,
            object_id=object_id,
            comment=intermediate_info,
            photos=photos,
            drive_links=drive_links,
            date=report_date
        )
        
        # Сохраняем в Google Sheets
        add_intermediate_report(
            object_name=object_name,
            user_name=user_data.get('name', 'Неизвестно'),
            date=report_date,
            comment=intermediate_info,
            photos=photos,
            drive_links=drive_links
        )
        
        # Уведомление в группу
        notification_text = (
            f"📍 <b>Промежуточный отчёт получен!</b>\n\n"
            f"👷‍♂️ <b>Прораб:</b> {user_data.get('name', 'Неизвестно')}\n"
            f"🏗 <b>Объект:</b> {object_name}\n"
            f"📅 <b>Дата:</b> {report_date.strftime('%d.%m.%Y')}\n"
            f"💬 <b>Информация:</b> {intermediate_info[:150]}\n"
            f"📸 <b>Фото:</b> {photo_count} шт."
        )
        await send_notification_to_group(context.bot, notification_text)
        
        date_str = report_date.strftime("%d.%m.%Y")
        await update.message.reply_text(
            f"✅ Промежуточный отчет для объекта '{object_name}' за {date_str} успешно сохранен!\n"
            f"📸 Загружено фотографий: {photo_count}"
        )
        
        # Очищаем контекст
        for key in ['intermediate_info', 'evening_report_photos', 'selected_object', 'report_type', 'report_date']:
            context.user_data.pop(key, None)
        
        from handlers.foreman_handlers import foreman_menu
        return await foreman_menu(update, context)
        
    except Exception as e:
        logger.error(f"Ошибка при сохранении промежуточного отчета: {e}")
        await update.message.reply_text("Произошла ошибка при сохранении отчета.")
        return FOREMAN_MENU