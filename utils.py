import logging
import datetime
from config import logger, NOTIFICATION_GROUP_ID, is_admin as config_is_admin

async def send_notification_to_group(bot, message_text: str) -> bool:
    """Отправить уведомление в группу"""
    if not NOTIFICATION_GROUP_ID:
        return False
    
    try:
        await bot.send_message(
            chat_id=NOTIFICATION_GROUP_ID,
            text=message_text,
            parse_mode='HTML'
        )
        return True
    except Exception as e:
        logger.error(f"Ошибка при отправке уведомления в группу: {e}")
        return False

async def check_foreman_has_object(user_id: int) -> bool:
    """Проверить, назначен ли прораб на объект"""
    from database import get_foreman_objects
    objects = get_foreman_objects(user_id)
    return len(objects) > 0

def is_admin(user_id: int) -> bool:
    """Проверить, является ли пользователь администратором"""
    # Сначала проверяем из конфига
    if config_is_admin(user_id):
        return True
    
    # Затем из базы данных
    try:
        from database import is_admin as db_is_admin
        return db_is_admin(user_id)
    except Exception as e:
        logger.error(f"Ошибка при проверке прав администратора для {user_id}: {e}")
        return False

async def process_estimate_excel_file(file_bytes, file_name):
    """Обработка Excel файла со сметой"""
    try:
        import pandas as pd
        import io
        
        df = pd.read_excel(io.BytesIO(file_bytes))
        
        if df.empty:
            logger.error("Excel file is empty")
            return None
        
        df.columns = df.columns.astype(str).str.lower().str.strip()
        
        code_columns = ['шифр', 'код', 'code', 'номер', 'п/п', '№ п/п']
        name_columns = ['наименование', 'название', 'name', 'работа', 'вид работ']
        unit_columns = ['единица', 'ед.изм', 'ед. изм', 'unit', 'единица измерения']
        volume_columns = ['объем', 'количество', 'кол-во', 'volume', 'объем по смете']
        
        code_col = name_col = unit_col = volume_col = None
        
        for col in df.columns:
            if not code_col and any(kw in col for kw in code_columns):
                code_col = col
            if not name_col and any(kw in col for kw in name_columns):
                name_col = col
            if not unit_col and any(kw in col for kw in unit_columns):
                unit_col = col
            if not volume_col and any(kw in col for kw in volume_columns):
                volume_col = col
        
        if not all([code_col, name_col, unit_col, volume_col]):
            missing = []
            if not code_col: missing.append("Шифр/Код")
            if not name_col: missing.append("Наименование")
            if not unit_col: missing.append("Единица измерения")
            if not volume_col: missing.append("Объем")
            logger.error(f"Missing required columns: {missing}")
            return None
        
        works_data = []
        for index, row in df.iterrows():
            try:
                code = str(row[code_col]).strip() if pd.notna(row[code_col]) else ""
                name = str(row[name_col]).strip() if pd.notna(row[name_col]) else ""
                unit = str(row[unit_col]).strip() if pd.notna(row[unit_col]) else ""
                volume_raw = row[volume_col] if pd.notna(row[volume_col]) else 0
                
                if isinstance(volume_raw, str):
                    volume_raw = volume_raw.replace(',', '.').strip()
                volume = float(volume_raw) if volume_raw else 0.0
                
                if not code and not name:
                    continue
                
                if code and name and unit:
                    works_data.append({
                        'code': code,
                        'name': name,
                        'unit': unit,
                        'planned_volume': volume,
                        'completed_volume': 0.0
                    })
            except Exception as e:
                logger.warning(f"Error processing row {index}: {e}")
                continue
        
        logger.info(f"Successfully processed {len(works_data)} works")
        return works_data
        
    except Exception as e:
        logger.error(f"Error processing Excel file: {e}")
        return None

# ============ ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ============

def validate_telegram_id(telegram_id: str) -> bool:
    """Проверка корректности Telegram ID"""
    try:
        tid = int(telegram_id)
        return tid > 0
    except ValueError:
        return False

def format_phone_number(phone: str) -> str:
    """Форматирование номера телефона"""
    # Удаляем все нецифровые символы
    digits = ''.join(filter(str.isdigit, phone))
    
    if len(digits) == 11 and digits.startswith('7'):
        # Российский номер: +7 XXX XXX XX XX
        return f"+7 {digits[1:4]} {digits[4:7]} {digits[7:9]} {digits[9:11]}"
    elif len(digits) == 10:
        # Номер без кода страны
        return f"+7 {digits[:3]} {digits[3:6]} {digits[6:8]} {digits[8:10]}"
    else:
        return phone

def truncate_text(text: str, max_length: int = 100) -> str:
    """Обрезать текст до указанной длины с многоточием"""
    if len(text) <= max_length:
        return text
    return text[:max_length] + '...'

def format_date_russian(date: datetime.datetime) -> str:
    """Форматировать дату на русском языке"""
    months = {
        1: 'января', 2: 'февраля', 3: 'марта', 4: 'апреля',
        5: 'мая', 6: 'июня', 7: 'июля', 8: 'августа',
        9: 'сентября', 10: 'октября', 11: 'ноября', 12: 'декабря'
    }
    return f"{date.day} {months[date.month]} {date.year}"

def parse_custom_date(date_string: str) -> datetime.datetime:
    """Парсинг даты из строки в разных форматах"""
    from datetime import datetime
    
    formats = ['%d.%m.%Y', '%d.%m.%y', '%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y']
    
    for fmt in formats:
        try:
            return datetime.strptime(date_string.strip(), fmt)
        except ValueError:
            continue
    
    raise ValueError(f"Не удалось распознать дату: {date_string}")