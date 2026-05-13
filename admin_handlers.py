"""Обработчики для административной панели (прорабы, объекты, админы, сметы)"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler

from config import logger
from database import (
    get_all_foremen, get_all_objects, get_all_admins, get_all_estimates,
    add_foreman, update_foreman, delete_foreman, assign_foreman_to_object,
    unassign_foreman_from_object, get_user_by_id, get_object_by_id,
    add_admin, delete_admin, add_estimate, delete_estimate,
    add_object, update_object, delete_object, save_object_estimate
)
from utils import is_admin, process_estimate_excel_file
from states import (
    ADMIN_MENU, OBJECT_MENU, ADMIN_USER_MENU, ESTIMATE_MENU,
    WAITING_FOR_NAME, WAITING_FOR_PHONE, WAITING_FOR_TELEGRAM_ID,
    WAITING_FOR_OBJECT_NAME, WAITING_FOR_OBJECT_ADDRESS, WAITING_FOR_OBJECT_DESCRIPTION,
    WAITING_FOR_OBJECT_CONTRACT, WAITING_FOR_OBJECT_DATE_PERIOD, WAITING_FOR_OBJECT_ESTIMATE_FILE,
    ADD_ADMIN, DELETE_ADMIN, WAITING_FOR_ESTIMATE_OBJECT, WAITING_FOR_ESTIMATE_PROJECT_NAME,
    WAITING_FOR_ESTIMATE_TOTAL_COST, WAITING_FOR_ESTIMATE_MATERIALS_COST,
    WAITING_FOR_ESTIMATE_LABOR_COST, WAITING_FOR_ESTIMATE_DELETE,
    SELECT_FOREMAN_TO_EDIT, SELECT_EDIT_FIELD, WAITING_FOR_NEW_VALUE,
    SELECT_FOREMAN_TO_DELETE, CONFIRM_DELETE_FOREMAN,
    SELECT_FOREMAN_TO_ASSIGN, SELECT_OBJECT_TO_ASSIGN,
    SELECT_FOREMAN_TO_UNASSIGN, CONFIRM_UNASSIGN_FOREMAN,
    DELETE_OBJECT, CONFIRM_DELETE_OBJECT, SELECT_OBJECT_TO_EDIT,
    ASSIGN_OBJECT
)

# ============ МЕНЮ АДМИНИСТРАТОРА ============

async def admin_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback'ов из меню администратора"""
    if update.callback_query is None or update.effective_user is None:
        return ADMIN_MENU
    
    user_id = update.effective_user.id
    query = update.callback_query
    await query.answer()
    
    if query.data == 'foremen':
        return await foremen_menu(update, context)
    elif query.data == 'objects':
        return await objects_menu(update, context)
    elif query.data == 'admins':
        return await admins_menu(update, context)
    elif query.data == 'estimates':
        return await estimates_menu(update, context)
    elif query.data == 'back_to_admin':
        from handlers.common_handlers import admin_menu
        return await admin_menu(update, context)
    elif query.data == 'switch_to_foreman_mode':
        if not is_admin(user_id):
            await query.edit_message_text("У вас нет прав для этого действия.")
            return ADMIN_MENU
        if context.user_data is None:
            context.user_data = {}
        context.user_data['admin_mode'] = 'foreman'
        from handlers.foreman_handlers import foreman_menu
        return await foreman_menu(update, context)
    return ADMIN_MENU

# ============ УПРАВЛЕНИЕ ПРОРАБАМИ ============

async def foremen_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления прорабами"""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить", callback_data='add_foreman')],
        [InlineKeyboardButton("✏️ Изменить данные", callback_data='edit_foreman')],
        [InlineKeyboardButton("🗑 Удалить", callback_data='delete_foreman')],
        [InlineKeyboardButton("📌 Назначить на объект", callback_data='assign_foreman')],
        [InlineKeyboardButton("📌❌ Снять с объекта", callback_data='unassign_foreman')],
        [InlineKeyboardButton("🔄 Управление объектами", callback_data='manage_foreman_objects')],
        [InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text="Управление прорабами. Выберите действие:",
            reply_markup=reply_markup
        )
    elif update.message:
        await update.message.reply_text(
            text="Управление прорабами. Выберите действие:",
            reply_markup=reply_markup
        )
    
    return ADMIN_MENU

async def add_foreman_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать добавление прораба"""
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("Введите ФИО прораба:")
    elif update.message:
        await update.message.reply_text("Введите ФИО прораба:")
    return WAITING_FOR_NAME

async def process_foreman_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ФИО прораба"""
    if not update.message or not update.message.text:
        return WAITING_FOR_NAME
    name = update.message.text.strip()
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['new_foreman_name'] = name
    await update.message.reply_text("Введите номер телефона прораба:")
    return WAITING_FOR_PHONE

async def process_foreman_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка телефона прораба"""
    if not update.message or not update.message.text:
        return WAITING_FOR_PHONE
    phone = update.message.text.strip()
    
    if context.user_data is None:
        context.user_data = {}
    context.user_data['new_foreman_phone'] = phone
    await update.message.reply_text("Введите Telegram ID прораба:")
    return WAITING_FOR_TELEGRAM_ID

async def process_foreman_telegram_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка Telegram ID и сохранение прораба"""
    if not update.message or not update.message.text:
        return WAITING_FOR_TELEGRAM_ID
    telegram_id = update.message.text.strip()
    
    try:
        telegram_id_int = int(telegram_id)
    except ValueError:
        await update.message.reply_text("Ошибка! Telegram ID должен быть числом. Попробуйте снова:")
        return WAITING_FOR_TELEGRAM_ID
    
    name = context.user_data.get('new_foreman_name')
    phone = context.user_data.get('new_foreman_phone')
    
    if get_user_by_id(telegram_id_int):
        await update.message.reply_text("Прораб с таким Telegram ID уже существует!")
        return ConversationHandler.END
    
    add_foreman(telegram_id_int, name, phone)
    keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data='admin_menu')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        f"Прораб {name} успешно добавлен!\nTelegram ID: {telegram_id}\nТелефон: {phone}",
        reply_markup=reply_markup
    )
    
    context.user_data.clear()
    return ConversationHandler.END

async def edit_foreman_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор прораба для редактирования"""
    foremen = get_all_foremen()
    if not foremen:
        if update.callback_query:
            await update.callback_query.edit_message_text("Нет прорабов для изменения.")
        return ADMIN_MENU
    
    keyboard = [[InlineKeyboardButton(f["name"], callback_data=f"edit_foreman_{f['telegram_id']}")] for f in foremen]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.edit_message_text("Выберите прораба для изменения:", reply_markup=reply_markup)
    return SELECT_FOREMAN_TO_EDIT

async def select_edit_field(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор поля для редактирования"""
    query = update.callback_query
    if not query or not query.data:
        return ADMIN_MENU
    
    telegram_id = int(query.data.replace("edit_foreman_", ""))
    context.user_data['edit_foreman_id'] = telegram_id
    
    keyboard = [
        [InlineKeyboardButton("ФИО", callback_data="edit_field_name")],
        [InlineKeyboardButton("Телефон", callback_data="edit_field_phone")],
        [InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Что изменить?", reply_markup=reply_markup)
    return SELECT_EDIT_FIELD

async def waiting_for_new_value(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ожидание нового значения"""
    query = update.callback_query if hasattr(update, 'callback_query') else None
    
    if query and query.data:
        if query.data == "edit_field_name":
            context.user_data['edit_field'] = 'name'
            await query.edit_message_text("Введите новое ФИО:")
            return WAITING_FOR_NEW_VALUE
        elif query.data == "edit_field_phone":
            context.user_data['edit_field'] = 'phone'
            await query.edit_message_text("Введите новый телефон:")
            return WAITING_FOR_NEW_VALUE
        elif query.data == 'back_to_admin':
            from handlers.common_handlers import admin_menu
            return await admin_menu(update, context)
    elif update.message and update.message.text:
        field = context.user_data.get('edit_field')
        value = update.message.text.strip()
        telegram_id = context.user_data.get('edit_foreman_id')
        
        if field and telegram_id:
            update_foreman(telegram_id, {field: value})
            await update.message.reply_text(f"Данные прораба обновлены: {field} → {value}")
        
        context.user_data.pop('edit_field', None)
        context.user_data.pop('edit_foreman_id', None)
        return ConversationHandler.END
    
    return WAITING_FOR_NEW_VALUE

async def delete_foreman_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор прораба для удаления"""
    foremen = get_all_foremen()
    if not foremen:
        await update.callback_query.edit_message_text("Нет прорабов для удаления.")
        return ADMIN_MENU
    
    keyboard = [[InlineKeyboardButton(f["name"], callback_data=f"delete_foreman_{f['telegram_id']}")] for f in foremen]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите прораба для удаления:", reply_markup=reply_markup)
    return SELECT_FOREMAN_TO_DELETE

async def confirm_delete_foreman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение удаления прораба"""
    query = update.callback_query
    telegram_id = int(query.data.replace("delete_foreman_", ""))
    context.user_data['delete_foreman_id'] = telegram_id
    
    keyboard = [
        [InlineKeyboardButton("✅ Да, удалить", callback_data="confirm_delete_foreman")],
        [InlineKeyboardButton("❌ Отмена", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Вы уверены, что хотите удалить этого прораба?", reply_markup=reply_markup)
    return CONFIRM_DELETE_FOREMAN

async def process_delete_foreman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаление прораба"""
    query = update.callback_query
    telegram_id = context.user_data.get('delete_foreman_id')
    
    if telegram_id:
        delete_foreman(telegram_id)
        await query.edit_message_text("Прораб успешно удален.")
    
    context.user_data.pop('delete_foreman_id', None)
    from handlers.common_handlers import admin_menu
    return await admin_menu(update, context)

async def assign_foreman_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор прораба для назначения на объект"""
    foremen = get_all_foremen()
    objects = get_all_objects()
    
    if not foremen:
        await update.callback_query.edit_message_text("Нет прорабов для назначения.")
        return ADMIN_MENU
    if not objects:
        await update.callback_query.edit_message_text("Нет объектов для назначения.")
        return ADMIN_MENU
    
    keyboard = [[InlineKeyboardButton(f["name"], callback_data=f"assign_foreman_{f['telegram_id']}")] for f in foremen]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите прораба:", reply_markup=reply_markup)
    
    context.user_data['assign_objects'] = objects
    return SELECT_FOREMAN_TO_ASSIGN

async def select_object_for_foreman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор объекта для назначения прораба"""
    query = update.callback_query
    telegram_id = int(query.data.replace("assign_foreman_", ""))
    context.user_data['assign_foreman_id'] = telegram_id
    objects = context.user_data.get('assign_objects', [])
    
    if not objects:
        await query.edit_message_text("Нет доступных объектов.")
        return ADMIN_MENU
    
    keyboard = [[InlineKeyboardButton(obj["name"], callback_data=f"assign_object_{obj['_id']}")] for obj in objects]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Выберите объект:", reply_markup=reply_markup)
    return SELECT_OBJECT_TO_ASSIGN

async def process_assign_foreman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Назначение прораба на объект"""
    query = update.callback_query
    object_id = query.data.replace("assign_object_", "")
    telegram_id = context.user_data.get('assign_foreman_id')
    
    obj = get_object_by_id(object_id)
    if not obj:
        await query.edit_message_text("Объект не найден.")
        return ADMIN_MENU
    
    object_name = obj.get('name')
    foreman = get_user_by_id(telegram_id)
    foreman_name = foreman.get('name', 'Неизвестно') if foreman else 'Неизвестно'
    
    assign_foreman_to_object(telegram_id, object_name)
    await query.edit_message_text(f"✅ Прораб '{foreman_name}' назначен на объект '{object_name}'.")
    
    context.user_data.pop('assign_foreman_id', None)
    context.user_data.pop('assign_objects', None)
    from handlers.common_handlers import admin_menu
    return await admin_menu(update, context)

# ============ УПРАВЛЕНИЕ ОБЪЕКТАМИ ============

async def objects_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления объектами"""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить", callback_data='add_object')],
        [InlineKeyboardButton("📄 Посмотреть", callback_data='view_object')],
        [InlineKeyboardButton("✏️ Изменить", callback_data='edit_object')],
        [InlineKeyboardButton("🗑 Удалить", callback_data='delete_object')],
        [InlineKeyboardButton("👷‍♂️ Назначить прораба", callback_data='assign_object_foreman')],
        [InlineKeyboardButton("🔢 Шифры работ", callback_data='manage_object_codes')],
        [InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("Управление объектами. Выберите действие:", reply_markup=reply_markup)
    return OBJECT_MENU

async def objects_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback'ов из меню объектов"""
    if update.callback_query is None:
        return OBJECT_MENU
    
    query = update.callback_query
    await query.answer()
    
    if query.data == 'add_object':
        return await add_object_handler(update, context)
    elif query.data == 'view_object':
        return await view_object_handler(update, context)
    elif query.data == 'edit_object':
        return await edit_object_handler(update, context)
    elif query.data == 'delete_object':
        return await delete_object_handler(update, context)
    elif query.data == 'assign_object_foreman':
        return await assign_object_foreman_handler(update, context)
    elif query.data == 'back_to_admin':
        from handlers.common_handlers import admin_menu
        return await admin_menu(update, context)
    elif query.data == 'manage_object_codes':
        return await manage_object_codes_handler(update, context)
    elif query.data.startswith('set_object_code_'):
        return await set_object_code_handler(update, context)
    return OBJECT_MENU

async def add_object_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать добавление объекта"""
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("Введите название объекта:")
    return WAITING_FOR_OBJECT_NAME

async def process_object_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка названия объекта"""
    context.user_data['new_object_name'] = update.message.text.strip()
    await update.message.reply_text("Введите номер договора (или '-' если нет):")
    return WAITING_FOR_OBJECT_CONTRACT

async def process_object_contract_first(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка договора"""
    context.user_data['new_object_contract'] = update.message.text.strip()
    await update.message.reply_text("Введите период проекта (например, 23.06-29.06):")
    return WAITING_FOR_OBJECT_DATE_PERIOD

async def process_object_date_period(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка периода"""
    context.user_data['new_object_date_period'] = update.message.text.strip()
    await update.message.reply_text("Введите адрес объекта (или '-' если нет):")
    return WAITING_FOR_OBJECT_ADDRESS

async def process_object_address(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка адреса"""
    context.user_data['new_object_address'] = update.message.text.strip()
    await update.message.reply_text("Введите описание объекта (или '-' если нет):")
    return WAITING_FOR_OBJECT_DESCRIPTION

async def process_object_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка описания и запрос Excel файла"""
    context.user_data['new_object_description'] = update.message.text.strip()
    
    keyboard = [[InlineKeyboardButton("Пропустить загрузку сметы", callback_data='skip_estimate')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "📊 Загрузите Excel файл со сметой объекта.\n\n"
        "Файл должен содержать колонки:\n"
        "• Шифр (код работы)\n"
        "• Наименование работы\n"
        "• Единица измерения\n"
        "• Объем по смете\n\n"
        "Или нажмите кнопку ниже, чтобы создать объект без сметы:",
        reply_markup=reply_markup
    )
    return WAITING_FOR_OBJECT_ESTIMATE_FILE

async def process_object_estimate_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка Excel файла со сметой"""
    if update.callback_query and update.callback_query.data == 'skip_estimate':
        await update.callback_query.answer()
        return await finalize_object_creation(update, context, works_data=None)
    
    if not update.message or not update.message.document:
        await update.message.reply_text("❌ Пожалуйста, загрузите Excel файл или нажмите кнопку 'Пропустить'.")
        return WAITING_FOR_OBJECT_ESTIMATE_FILE
    
    document = update.message.document
    if not document.file_name.lower().endswith(('.xlsx', '.xls')):
        await update.message.reply_text("❌ Пожалуйста, загрузите файл в формате Excel (.xlsx или .xls)")
        return WAITING_FOR_OBJECT_ESTIMATE_FILE
    
    try:
        file = await context.bot.get_file(document.file_id)
        file_bytes = await file.download_as_bytearray()
        works_data = await process_estimate_excel_file(file_bytes, document.file_name)
        
        if not works_data:
            await update.message.reply_text("❌ Не удалось обработать файл. Проверьте формат данных.")
            return WAITING_FOR_OBJECT_ESTIMATE_FILE
        
        await update.message.reply_text(f"✅ Смета загружена успешно!\n📊 Обработано работ: {len(works_data)}")
        return await finalize_object_creation(update, context, works_data)
        
    except Exception as e:
        logger.error(f"Error processing estimate file: {e}")
        await update.message.reply_text("❌ Ошибка при обработке файла.")
        return WAITING_FOR_OBJECT_ESTIMATE_FILE

async def finalize_object_creation(update, context, works_data=None):
    """Завершение создания объекта"""
    name = context.user_data.get('new_object_name', '')
    contract = context.user_data.get('new_object_contract', '')
    date_period = context.user_data.get('new_object_date_period', '')
    address = context.user_data.get('new_object_address', '')
    description = context.user_data.get('new_object_description', '')
    
    new_object = add_object(name, address, description, contract, date_period)
    
    if works_data and new_object:
        object_id = str(new_object['_id'])
        save_object_estimate(object_id, works_data)
        message = f"✅ Объект '{name}' создан со сметой!\n📊 Загружено работ: {len(works_data)}"
    else:
        message = f"✅ Объект '{name}' успешно создан!"
    
    keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data='admin_menu')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(message, reply_markup=reply_markup)
    else:
        await update.message.reply_text(message, reply_markup=reply_markup)
    
    context.user_data.clear()
    return await objects_menu(update, context)

async def view_object_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Просмотр всех объектов"""
    objects = get_all_objects()
    if not objects:
        await update.callback_query.edit_message_text("Нет объектов для отображения.")
        return OBJECT_MENU
    
    message = "📋 Список объектов:\n\n"
    for obj in objects:
        message += f"🏗 *{obj.get('name', 'Без названия')}*\n"
        if obj.get('contract') and obj.get('contract') != '-':
            message += f"📄 Договор: {obj.get('contract')}\n"
        if obj.get('date_period') and obj.get('date_period') != '-':
            message += f"📅 Период: {obj.get('date_period')}\n"
        message += f"📍 Адрес: {obj.get('address', 'Не указан')}\n\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text(message, reply_markup=reply_markup, parse_mode='Markdown')
    return OBJECT_MENU

async def edit_object_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор объекта для редактирования"""
    objects = get_all_objects()
    if not objects:
        await update.callback_query.edit_message_text("Нет объектов для изменения.")
        return OBJECT_MENU
    
    keyboard = [[InlineKeyboardButton(obj.get('name'), callback_data=f"edit_object_{str(obj['_id'])}")] for obj in objects]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите объект для изменения:", reply_markup=reply_markup)
    return SELECT_OBJECT_TO_EDIT

async def select_object_field_to_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор поля для редактирования объекта"""
    query = update.callback_query
    object_id = query.data.replace("edit_object_", "")
    context.user_data['edit_object_id'] = object_id
    
    keyboard = [
        [InlineKeyboardButton("Название", callback_data="edit_object_name")],
        [InlineKeyboardButton("Договор", callback_data="edit_object_contract")],
        [InlineKeyboardButton("Период", callback_data="edit_object_date_period")],
        [InlineKeyboardButton("Адрес", callback_data="edit_object_address")],
        [InlineKeyboardButton("Описание", callback_data="edit_object_description")],
        [InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Что вы хотите изменить?", reply_markup=reply_markup)
    return SELECT_EDIT_FIELD

async def process_edit_object(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка редактирования объекта"""
    query = update.callback_query if hasattr(update, 'callback_query') else None
    
    if query and query.data:
        if query.data.startswith("edit_object_"):
            field = query.data.replace("edit_object_", "")
            context.user_data['edit_object_field'] = field
            
            field_names = {
                "name": "название объекта", "contract": "договор",
                "date_period": "период", "address": "адрес объекта",
                "description": "описание объекта"
            }
            await query.edit_message_text(f"Введите новое значение для {field_names.get(field, field)}:")
            return WAITING_FOR_NEW_VALUE
    elif update.message and update.message.text:
        object_id = context.user_data.get('edit_object_id')
        field = context.user_data.get('edit_object_field')
        value = update.message.text.strip()
        
        if object_id and field:
            update_object(object_id, {field: value})
            await update.message.reply_text(f"✅ Объект обновлен!")
        
        context.user_data.pop('edit_object_id', None)
        context.user_data.pop('edit_object_field', None)
        return await objects_menu(update, context)
    
    return WAITING_FOR_NEW_VALUE

async def delete_object_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор объекта для удаления"""
    objects = get_all_objects()
    if not objects:
        await update.callback_query.edit_message_text("Нет объектов для удаления.")
        return OBJECT_MENU
    
    keyboard = [[InlineKeyboardButton(obj.get('name'), callback_data=f"delete_object_{str(obj['_id'])}")] for obj in objects]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите объект для удаления:", reply_markup=reply_markup)
    return DELETE_OBJECT

async def confirm_delete_object(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение удаления объекта"""
    query = update.callback_query
    object_id = query.data.replace("delete_object_", "")
    context.user_data['delete_object_id'] = object_id
    
    keyboard = [
        [InlineKeyboardButton("✅ Да, удалить", callback_data="confirm_delete_object")],
        [InlineKeyboardButton("❌ Отмена", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Вы уверены, что хотите удалить этот объект?", reply_markup=reply_markup)
    return CONFIRM_DELETE_OBJECT

async def process_delete_object(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаление объекта"""
    query = update.callback_query
    object_id = context.user_data.get('delete_object_id')
    
    if object_id:
        delete_object(object_id)
        await query.edit_message_text("Объект успешно удален.")
    
    context.user_data.pop('delete_object_id', None)
    return await objects_menu(update, context)

async def assign_object_foreman_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор объекта для назначения прораба"""
    objects = get_all_objects()
    foremen = get_all_foremen()
    
    if not objects:
        await update.callback_query.edit_message_text("Нет объектов для назначения.")
        return OBJECT_MENU
    if not foremen:
        await update.callback_query.edit_message_text("Нет прорабов для назначения.")
        return OBJECT_MENU
    
    keyboard = [[InlineKeyboardButton(obj.get('name'), callback_data=f"select_foreman_for_object_{obj['_id']}")] for obj in objects]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите объект:", reply_markup=reply_markup)
    
    context.user_data['foremen_to_assign'] = foremen
    return ASSIGN_OBJECT

async def select_foreman_for_object(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор прораба для назначения на объект"""
    query = update.callback_query
    object_id = query.data.replace("select_foreman_for_object_", "")
    foremen = context.user_data.get('foremen_to_assign', [])
    
    keyboard = [[InlineKeyboardButton(f["name"], callback_data=f"assign_foreman_to_object_{object_id}_{f['telegram_id']}")] for f in foremen]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Выберите прораба:", reply_markup=reply_markup)
    return ASSIGN_OBJECT

async def process_assign_foreman_to_object(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Назначение прораба на объект"""
    query = update.callback_query
    parts = query.data.replace("assign_foreman_to_object_", "").split("_")
    object_id = parts[0]
    foreman_telegram_id = int(parts[1])
    
    obj = get_object_by_id(object_id)
    object_name = obj.get('name')
    foreman = get_user_by_id(foreman_telegram_id)
    foreman_name = foreman.get('name', 'Неизвестно') if foreman else 'Неизвестно'
    
    assign_foreman_to_object(foreman_telegram_id, object_name)
    await query.edit_message_text(f"✅ Прораб '{foreman_name}' назначен на объект '{object_name}'.")
    
    context.user_data.pop('foremen_to_assign', None)
    return await objects_menu(update, context)

# ============ УПРАВЛЕНИЕ АДМИНИСТРАТОРАМИ ============

async def admins_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления администраторами"""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить", callback_data='add_admin')],
        [InlineKeyboardButton("🗑 Удалить", callback_data='delete_admin')],
        [InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("Управление администраторами. Выберите действие:", reply_markup=reply_markup)
    return ADMIN_USER_MENU

async def admins_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback'ов из меню администраторов"""
    query = update.callback_query
    await query.answer()
    
    if query.data == 'add_admin':
        await query.edit_message_text("Введите Telegram ID пользователя:")
        return ADD_ADMIN
    elif query.data == 'delete_admin':
        return await delete_admin_handler(update, context)
    elif query.data == 'back_to_admin':
        from handlers.common_handlers import admin_menu
        return await admin_menu(update, context)
    return ADMIN_USER_MENU

async def process_add_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Добавление администратора"""
    try:
        admin_id = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("Telegram ID должен быть числом. Попробуйте снова:")
        return ADD_ADMIN
    
    if add_admin(admin_id):
        await update.message.reply_text(f"Пользователь с ID {admin_id} добавлен в администраторы.")
    else:
        await update.message.reply_text("Не удалось добавить администратора.")
    return ConversationHandler.END

async def delete_admin_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор администратора для удаления"""
    admins = get_all_admins()
    if not admins:
        await update.callback_query.edit_message_text("Нет администраторов для удаления.")
        return ADMIN_USER_MENU
    
    keyboard = [[InlineKeyboardButton(f"ID: {admin}", callback_data=f"delete_admin_{admin}")] for admin in admins]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите администратора для удаления:", reply_markup=reply_markup)
    return DELETE_ADMIN

async def confirm_delete_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение удаления администратора"""
    query = update.callback_query
    admin_id = query.data.replace('delete_admin_', '')
    
    keyboard = [
        [InlineKeyboardButton("✅ Да, удалить", callback_data=f"confirm_delete_admin_{admin_id}")],
        [InlineKeyboardButton("❌ Отмена", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(f"Удалить администратора с ID {admin_id}?", reply_markup=reply_markup)
    return DELETE_ADMIN

async def process_delete_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаление администратора"""
    query = update.callback_query
    admin_id = int(query.data.replace('confirm_delete_admin_', ''))
    
    admins = get_all_admins()
    if len(admins) <= 1:
        await query.edit_message_text("Нельзя удалить последнего администратора!")
        return ADMIN_USER_MENU
    
    delete_admin(admin_id)
    await query.edit_message_text(f"Администратор с ID {admin_id} удален.")
    return ADMIN_USER_MENU

# ============ УПРАВЛЕНИЕ СМЕТАМИ ============

async def estimates_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления сметами"""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить", callback_data='add_estimate')],
        [InlineKeyboardButton("📄 Просмотреть", callback_data='view_estimate')],
        [InlineKeyboardButton("🗑 Удалить", callback_data='delete_estimate')],
        [InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("Управление сметами. Выберите действие:", reply_markup=reply_markup)
    return ESTIMATE_MENU

async def estimate_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback'ов из меню смет"""
    query = update.callback_query
    await query.answer()
    
    if query.data == 'add_estimate':
        return await add_estimate_handler(update, context)
    elif query.data == 'view_estimate':
        return await view_estimate_handler(update, context)
    elif query.data == 'delete_estimate':
        return await delete_estimate_handler(update, context)
    elif query.data == 'back_to_admin':
        from handlers.common_handlers import admin_menu
        return await admin_menu(update, context)
    elif query.data == 'back_to_estimates':
        return await estimates_menu(update, context)
    return ESTIMATE_MENU

async def add_estimate_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать добавление сметы"""
    objects = get_all_objects()
    if not objects:
        await update.callback_query.edit_message_text("Сначала добавьте объекты в разделе 'Объекты'.")
        return await estimates_menu(update, context)
    
    keyboard = [[InlineKeyboardButton(obj['name'], callback_data=f"est_obj_{obj['_id']}")] for obj in objects]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_estimates')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите объект для добавления сметы:", reply_markup=reply_markup)
    return WAITING_FOR_ESTIMATE_OBJECT

async def process_estimate_object(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора объекта для сметы"""
    query = update.callback_query
    context.user_data['estimate_object_id'] = query.data.replace('est_obj_', '')
    await query.edit_message_text("Введите название проекта:")
    return WAITING_FOR_ESTIMATE_PROJECT_NAME

async def process_estimate_project_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка названия проекта"""
    context.user_data['estimate_project_name'] = update.message.text.strip()
    await update.message.reply_text("Введите общую стоимость (в рублях):")
    return WAITING_FOR_ESTIMATE_TOTAL_COST

async def process_estimate_total_cost(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка общей стоимости"""
    try:
        context.user_data['estimate_total_cost'] = float(update.message.text.strip())
        await update.message.reply_text("Введите стоимость материалов (в рублях):")
        return WAITING_FOR_ESTIMATE_MATERIALS_COST
    except ValueError:
        await update.message.reply_text("Ошибка! Введите корректное число.")
        return WAITING_FOR_ESTIMATE_TOTAL_COST

async def process_estimate_materials_cost(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка стоимости материалов"""
    try:
        context.user_data['estimate_materials_cost'] = float(update.message.text.strip())
        await update.message.reply_text("Введите стоимость работ (в рублях):")
        return WAITING_FOR_ESTIMATE_LABOR_COST
    except ValueError:
        await update.message.reply_text("Ошибка! Введите корректное число.")
        return WAITING_FOR_ESTIMATE_MATERIALS_COST

async def process_estimate_labor_cost(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка стоимости работ и сохранение сметы"""
    try:
        labor_cost = float(update.message.text.strip())
        
        add_estimate(
            project_name=context.user_data.get('estimate_project_name', ''),
            total_cost=context.user_data.get('estimate_total_cost', 0),
            materials_cost=context.user_data.get('estimate_materials_cost', 0),
            labor_cost=labor_cost,
            object_id=context.user_data.get('estimate_object_id', '')
        )
        
        keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data='admin_menu')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Смета успешно добавлена!", reply_markup=reply_markup)
        
        context.user_data.clear()
        return await estimates_menu(update, context)
        
    except ValueError:
        await update.message.reply_text("Ошибка! Введите корректное число.")
        return WAITING_FOR_ESTIMATE_LABOR_COST

async def view_estimate_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Просмотр смет"""
    estimates = get_all_estimates()
    if not estimates:
        await update.callback_query.edit_message_text("Нет доступных смет!")
        return ESTIMATE_MENU
    
    message = "Список смет:\n\n"
    for est in estimates:
        message += f"Проект: {est['project_name']}\nОбщая стоимость: {est['total_cost']} руб.\n\n"
    
    await update.callback_query.edit_message_text(message)
    return ESTIMATE_MENU

async def delete_estimate_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор сметы для удаления"""
    estimates = get_all_estimates()
    if not estimates:
        await update.callback_query.edit_message_text("Нет доступных смет для удаления!")
        return ESTIMATE_MENU
    
    keyboard = [[InlineKeyboardButton(f"{est['project_name']}", callback_data=f"del_est_{est['_id']}")] for est in estimates]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_estimates')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.edit_message_text("Выберите смету для удаления:", reply_markup=reply_markup)
    return WAITING_FOR_ESTIMATE_DELETE

async def confirm_delete_estimate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаление сметы"""
    query = update.callback_query
    estimate_id = query.data.replace('del_est_', '')
    delete_estimate(estimate_id)
    await query.edit_message_text("Смета успешно удалена.")
    return await estimates_menu(update, context)

# ============ СНЯТИЕ ПРОРАБА С ОБЪЕКТА ============

async def unassign_foreman_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор прораба для снятия с объекта"""
    from database import get_all_foremen
    foremen = get_all_foremen()
    
    assigned_foremen = []
    for f in foremen:
        has_objects = False
        object_info = "Неизвестно"
        
        if f.get('object_names') and len(f.get('object_names', [])) > 0:
            has_objects = True
            object_names = f.get('object_names', [])
            if len(object_names) == 1:
                object_info = object_names[0]
            else:
                object_info = f"{object_names[0]} (+{len(object_names)-1})"
        elif f.get('object_name'):
            has_objects = True
            object_info = f.get('object_name')
        
        if has_objects:
            f['display_objects'] = object_info
            assigned_foremen.append(f)
    
    if not assigned_foremen:
        if update.callback_query:
            await update.callback_query.edit_message_text("Нет прорабов назначенных на объекты.")
        return ADMIN_MENU
    
    keyboard = [
        [InlineKeyboardButton(f"{f['name']} → {f.get('display_objects', 'Неизвестно')}", 
                             callback_data=f"unassign_foreman_{f['telegram_id']}")] 
        for f in assigned_foremen
    ]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(
            text="Выберите прораба для снятия с объекта:",
            reply_markup=reply_markup
        )
    
    return SELECT_FOREMAN_TO_UNASSIGN

async def confirm_unassign_foreman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение снятия прораба"""
    if not update.callback_query:
        return SELECT_FOREMAN_TO_UNASSIGN
        
    query = update.callback_query
    await query.answer()
    
    if not query.data or not query.data.startswith('unassign_foreman_'):
        return SELECT_FOREMAN_TO_UNASSIGN
        
    telegram_id = int(query.data.replace('unassign_foreman_', ''))
    
    from database import get_user_by_id
    foreman = get_user_by_id(telegram_id)
    if not foreman:
        await query.edit_message_text("Прораб не найден.")
        return ADMIN_MENU
    
    foreman_name = foreman.get('name', 'Неизвестно')
    
    object_info = "Неизвестно"
    if foreman.get('object_names') and len(foreman.get('object_names', [])) > 0:
        object_names = foreman.get('object_names', [])
        if len(object_names) == 1:
            object_info = object_names[0]
        else:
            object_info = f"{object_names[0]} и еще {len(object_names)-1} объект(ов)"
    elif foreman.get('object_name'):
        object_info = foreman.get('object_name')
    
    keyboard = [
        [InlineKeyboardButton("✅ Да, снять", callback_data=f"confirm_unassign_{telegram_id}")],
        [InlineKeyboardButton("❌ Отмена", callback_data='back_to_admin')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=f"Вы уверены, что хотите снять прораба '{foreman_name}' с объекта '{object_info}'?",
        reply_markup=reply_markup
    )
    
    return CONFIRM_UNASSIGN_FOREMAN

async def process_unassign_foreman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Снятие прораба с объекта"""
    query = update.callback_query
    if not query or not query.data or not query.data.startswith('confirm_unassign_'):
        return ADMIN_MENU
    
    await query.answer()
    
    telegram_id = int(query.data.replace('confirm_unassign_', ''))
    
    from database import unassign_foreman_from_object
    result = unassign_foreman_from_object(telegram_id)
    
    if result:
        await query.edit_message_text("Прораб успешно снят с объекта.")
    else:
        await query.edit_message_text("Не удалось снять прораба с объекта.")
    
    from handlers.common_handlers import admin_menu
    return await admin_menu(update, context)

# ============ УПРАВЛЕНИЕ ОБЪЕКТАМИ ПРОРАБА (ДЕТАЛЬНО) ============

async def manage_foreman_objects_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Детальное управление объектами прорабов"""
    from database import get_all_foremen
    foremen = get_all_foremen()
    
    if not foremen:
        if update.callback_query:
            await update.callback_query.edit_message_text(
                "Нет прорабов в системе.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')
                ]])
            )
        return ADMIN_MENU
    
    message = "👷‍♂️ **Управление объектами прорабов**\n\n"
    
    keyboard = []
    for foreman in foremen:
        foreman_name = foreman.get('name', 'Неизвестно')
        
        objects_info = []
        if foreman.get('object_names'):
            objects_info = foreman.get('object_names', [])
        elif foreman.get('object_name'):
            objects_info = [foreman.get('object_name')]
        
        objects_count = len(objects_info)
        objects_text = ', '.join(objects_info[:2])
        if objects_count > 2:
            objects_text += f" (+{objects_count-2})"
        elif objects_count == 0:
            objects_text = "нет объектов"
        
        message += f"👤 **{foreman_name}**\n"
        message += f"   📋 Объекты ({objects_count}): {objects_text}\n\n"
        
        keyboard.append([InlineKeyboardButton(
            f"🔧 {foreman_name} ({objects_count} объ.)",
            callback_data=f"manage_foreman_obj_{foreman['telegram_id']}"
        )])
    
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text=message,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    return ADMIN_MENU

async def manage_specific_foreman_objects(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Управление объектами конкретного прораба"""
    if not update.callback_query or not update.callback_query.data:
        return ADMIN_MENU
    
    query = update.callback_query
    await query.answer()
    
    if not query.data or not query.data.startswith('manage_foreman_obj_'):
        return ADMIN_MENU
    
    telegram_id = int(query.data.replace('manage_foreman_obj_', ''))
    
    from database import get_user_by_id, get_all_objects
    foreman = get_user_by_id(telegram_id)
    if not foreman:
        await query.edit_message_text("Прораб не найден.")
        return ADMIN_MENU
    
    foreman_name = foreman.get('name', 'Неизвестно')
    
    current_objects = []
    if foreman.get('object_names'):
        current_objects = foreman.get('object_names', [])
    elif foreman.get('object_name'):
        current_objects = [foreman.get('object_name')]
    
    all_objects = get_all_objects()
    available_objects = [obj for obj in all_objects if obj.get('name') not in current_objects]
    
    message = f"🔧 **Управление объектами прораба {foreman_name}**\n\n"
    
    if current_objects:
        message += f"📋 **Текущие объекты ({len(current_objects)}):**\n"
        for obj_name in current_objects:
            message += f"   • {obj_name}\n"
        message += "\n"
    else:
        message += "📋 **Текущие объекты:** нет\n\n"
    
    if available_objects:
        message += f"➕ **Доступные для назначения ({len(available_objects)}):**\n"
        for obj in available_objects[:3]:
            message += f"   • {obj.get('name', 'Без названия')}\n"
        if len(available_objects) > 3:
            message += f"   ... и еще {len(available_objects)-3}\n"
    else:
        message += "➕ **Доступные для назначения:** нет\n"
    
    keyboard = []
    if available_objects:
        keyboard.append([InlineKeyboardButton("➕ Назначить на объект", callback_data=f"add_obj_to_foreman_{telegram_id}")])
    if current_objects:
        keyboard.append([InlineKeyboardButton("➖ Снять с объекта", callback_data=f"remove_obj_from_foreman_{telegram_id}")])
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='manage_foreman_objects')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    context.user_data['managing_foreman_id'] = telegram_id
    
    await query.edit_message_text(
        text=message,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    
    return ADMIN_MENU

# ============ РЕДАКТИРОВАНИЕ ДАННЫХ ПРОРАБА АДМИНИСТРАТОРОМ ============

async def edit_foreman_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Редактирование данных прораба администратором"""
    from database import get_user_by_id
    user_id = update.effective_user.id
    
    foreman = get_user_by_id(user_id)
    
    if not foreman:
        if update.callback_query:
            await update.callback_query.answer()
            await update.callback_query.edit_message_text("❌ Вы не найдены в базе данных прорабов.")
        elif update.message:
            await update.message.reply_text("❌ Вы не найдены в базе данных прорабов.")
        return FOREMAN_MENU
    
    keyboard = [
        [InlineKeyboardButton("👤 ФИО", callback_data="edit_my_name")],
        [InlineKeyboardButton("📞 Телефон", callback_data="edit_my_phone")],
        [InlineKeyboardButton("◀️ Назад", callback_data='foreman_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = f"Ваши текущие данные:\n\n"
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

# ============ УПРАВЛЕНИЕ ШИФРАМИ РАБОТ ОБЪЕКТА ============

async def manage_object_codes_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Управление шифрами работ объекта"""
    from database import get_all_objects, get_object_estimate
    
    objects = get_all_objects()
    if not objects:
        if update.callback_query:
            await update.callback_query.edit_message_text("Нет объектов для управления шифрами.")
        return OBJECT_MENU
    
    keyboard = [
        [InlineKeyboardButton(obj.get('name', 'Без названия'), 
         callback_data=f"manage_codes_{str(obj['_id'])}")]
        for obj in objects
    ]
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data='back_to_admin')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text="Выберите объект для управления шифрами работ:",
            reply_markup=reply_markup
        )
    
    return OBJECT_MENU

async def set_object_code_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Установка или редактирование шифра работы для объекта"""
    if not update.callback_query:
        return OBJECT_MENU
    
    query = update.callback_query
    await query.answer()
    
    # Получаем данные из callback_data
    parts = query.data.replace('set_object_code_', '').split('_')
    object_id = parts[0]
    work_index = int(parts[1]) if len(parts) > 1 else None
    
    context.user_data['code_object_id'] = object_id
    context.user_data['code_work_index'] = work_index
    
    from database import get_object_estimate
    works = get_object_estimate(object_id)
    
    if work_index is not None and work_index < len(works):
        # Редактирование существующего шифра
        work = works[work_index]
        await query.edit_message_text(
            f"📝 Редактирование шифра работы\n\n"
            f"Текущий шифр: {work.get('code', 'Не задан')}\n"
            f"Работа: {work.get('name', 'Неизвестно')}\n\n"
            f"Введите новый шифр (код работы):"
        )
    else:
        # Добавление нового шифра
        await query.edit_message_text(
            f"➕ Добавление нового шифра работы\n\n"
            f"Введите шифр (код работы):"
        )
    
    return WAITING_FOR_OBJECT_CODE

async def process_object_code_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода шифра работы"""
    if not update.message or not update.message.text:
        return WAITING_FOR_OBJECT_CODE
    
    code = update.message.text.strip()
    context.user_data['new_object_code'] = code
    
    object_id = context.user_data.get('code_object_id')
    work_index = context.user_data.get('code_work_index')
    
    from database import get_object_estimate
    works = get_object_estimate(object_id)
    
    if work_index is not None and work_index < len(works):
        # Редактирование существующего
        work = works[work_index]
        await update.message.reply_text(
            f"Шифр: {code}\n"
            f"Работа: {work.get('name', 'Неизвестно')}\n\n"
            f"Введите название работы:"
        )
    else:
        # Добавление нового
        await update.message.reply_text(
            f"Шифр: {code}\n\n"
            f"Введите название работы:"
        )
    
    return WAITING_FOR_OBJECT_CODE_NAME

async def process_object_code_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода названия работы"""
    if not update.message or not update.message.text:
        return WAITING_FOR_OBJECT_CODE_NAME
    
    name = update.message.text.strip()
    context.user_data['new_object_code_name'] = name
    
    await update.message.reply_text(
        f"Название: {name}\n\n"
        f"Введите единицу измерения (например: м3, м2, шт, кг):"
    )
    
    return WAITING_FOR_OBJECT_CODE_UNIT

async def process_object_code_unit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода единицы измерения"""
    if not update.message or not update.message.text:
        return WAITING_FOR_OBJECT_CODE_UNIT
    
    unit = update.message.text.strip()
    context.user_data['new_object_code_unit'] = unit
    
    await update.message.reply_text(
        f"Единица измерения: {unit}\n\n"
        f"Введите плановый объём по смете:"
    )
    
    return WAITING_FOR_OBJECT_CODE_VOLUME

async def process_object_code_volume(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода объёма и сохранение шифра"""
    if not update.message or not update.message.text:
        return WAITING_FOR_OBJECT_CODE_VOLUME
    
    try:
        volume = float(update.message.text.replace(',', '.'))
    except ValueError:
        await update.message.reply_text("❌ Введите корректное число (например: 10.5):")
        return WAITING_FOR_OBJECT_CODE_VOLUME
    
    object_id = context.user_data.get('code_object_id')
    work_index = context.user_data.get('code_work_index')
    code = context.user_data.get('new_object_code')
    name = context.user_data.get('new_object_code_name')
    unit = context.user_data.get('new_object_code_unit')
    
    from database import get_object_estimate, save_object_estimate
    
    works = get_object_estimate(object_id)
    
    if work_index is not None and work_index < len(works):
        # Обновляем существующую работу
        works[work_index]['code'] = code
        works[work_index]['name'] = name
        works[work_index]['unit'] = unit
        works[work_index]['planned_volume'] = volume
        message = f"✅ Шифр работы успешно обновлён!"
    else:
        # Добавляем новую работу
        new_work = {
            'code': code,
            'name': name,
            'unit': unit,
            'planned_volume': volume,
            'completed_volume': 0.0
        }
        works.append(new_work)
        message = f"✅ Новая работа успешно добавлена!"
    
    save_object_estimate(object_id, works)
    
    keyboard = [[InlineKeyboardButton("◀️ Назад к объектам", callback_data='back_to_admin')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"{message}\n\n"
        f"📋 Данные работы:\n"
        f"🔧 Шифр: {code}\n"
        f"📝 Название: {name}\n"
        f"📏 Ед.изм: {unit}\n"
        f"📊 Объём: {volume}",
        reply_markup=reply_markup
    )
    
    # Очистка контекста
    context.user_data.pop('code_object_id', None)
    context.user_data.pop('code_work_index', None)
    context.user_data.pop('new_object_code', None)
    context.user_data.pop('new_object_code_name', None)
    context.user_data.pop('new_object_code_unit', None)
    
    return await objects_menu(update, context)

# Добавить в objects_menu_callback:
# elif query.data == 'manage_object_codes':
#     return await manage_object_codes_handler(update, context)
# elif query.data.startswith('set_object_code_'):
#     return await set_object_code_handler(update, context)