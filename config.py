import os
import logging
import pytz
from dotenv import load_dotenv
import datetime
load_dotenv()

# Логирование
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Токен бота
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Часовой пояс
TIMEZONE = os.getenv('TIMEZONE', 'Europe/Moscow')
PYTZ_TIMEZONE = pytz.timezone(TIMEZONE)

# ID группы для уведомлений
NOTIFICATION_GROUP_ID = os.getenv('NOTIFICATION_GROUP_ID', '')

# Администраторы из переменной окружения
ADMIN_IDS_ENV = os.getenv('ADMIN_IDS', '')

# Функция проверки администратора (будет дополнена из БД)
def is_admin(user_id: int) -> bool:
    """Проверить, является ли пользователь администратором"""
    if ADMIN_IDS_ENV:
        admin_ids_list = [int(aid.strip()) for aid in ADMIN_IDS_ENV.split(',') if aid.strip().isdigit()]
        if user_id in admin_ids_list:
            logger.info(f"Пользователь {user_id} найден в переменной окружения ADMIN_IDS")
            return True
    return False

# Флаг режима отладки
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'