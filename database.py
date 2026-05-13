"""Работа с MongoDB базой данных"""

import os
from datetime import datetime
from pymongo import MongoClient
from bson import ObjectId
from config import logger

# Подключение к MongoDB
MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('DB_NAME', 'construction_bot')

client = MongoClient(MONGODB_URI)
db = client[DB_NAME]

# Коллекции
users_collection = db['users']
objects_collection = db['objects']
admins_collection = db['admins']
estimates_collection = db['estimates']
reports_collection = db['reports']
works_collection = db['works']

# ============ РАБОТА С ПОЛЬЗОВАТЕЛЯМИ (ПРОРАБАМИ) ============

def add_foreman(telegram_id: int, name: str, phone: str) -> bool:
    """Добавить нового прораба"""
    try:
        users_collection.update_one(
            {'telegram_id': telegram_id},
            {'$set': {
                'telegram_id': telegram_id,
                'name': name,
                'phone': phone,
                'role': 'foreman',
                'object_names': []  # Список объектов для нового формата
            }},
            upsert=True
        )
        logger.info(f"Foreman {name} added successfully")
        return True
    except Exception as e:
        logger.error(f"Error adding foreman: {e}")
        return False

def get_user_by_id(telegram_id: int) -> dict:
    """Получить пользователя по Telegram ID"""
    try:
        user = users_collection.find_one({'telegram_id': telegram_id})
        return user
    except Exception as e:
        logger.error(f"Error getting user: {e}")
        return None

def get_all_foremen() -> list:
    """Получить всех прорабов"""
    try:
        foremen = list(users_collection.find({'role': 'foreman'}))
        return foremen
    except Exception as e:
        logger.error(f"Error getting foremen: {e}")
        return []

def update_foreman(telegram_id: int, data: dict) -> bool:
    """Обновить данные прораба"""
    try:
        result = users_collection.update_one(
            {'telegram_id': telegram_id},
            {'$set': data}
        )
        return result.modified_count > 0
    except Exception as e:
        logger.error(f"Error updating foreman: {e}")
        return False

def delete_foreman(telegram_id: int) -> bool:
    """Удалить прораба"""
    try:
        result = users_collection.delete_one({'telegram_id': telegram_id})
        return result.deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting foreman: {e}")
        return False

# ============ РАБОТА С ОБЪЕКТАМИ ============

def add_object(name: str, address: str, description: str, contract: str, date_period: str) -> dict:
    """Добавить новый объект"""
    try:
        obj = {
            'name': name,
            'address': address,
            'description': description,
            'contract': contract,
            'date_period': date_period,
            'foreman_id': None,
            'foreman_name': None
        }
        result = objects_collection.insert_one(obj)
        obj['_id'] = result.inserted_id
        logger.info(f"Object {name} added successfully")
        return obj
    except Exception as e:
        logger.error(f"Error adding object: {e}")
        return None

def get_all_objects() -> list:
    """Получить все объекты"""
    try:
        objects = list(objects_collection.find())
        return objects
    except Exception as e:
        logger.error(f"Error getting objects: {e}")
        return []

def get_object_by_id(object_id: str) -> dict:
    """Получить объект по ID"""
    try:
        obj = objects_collection.find_one({'_id': ObjectId(object_id)})
        return obj
    except Exception as e:
        logger.error(f"Error getting object: {e}")
        return None

def get_object_by_name(name: str) -> dict:
    """Получить объект по названию"""
    try:
        obj = objects_collection.find_one({'name': name})
        return obj
    except Exception as e:
        logger.error(f"Error getting object by name: {e}")
        return None

def update_object(object_id: str, data: dict) -> bool:
    """Обновить данные объекта"""
    try:
        result = objects_collection.update_one(
            {'_id': ObjectId(object_id)},
            {'$set': data}
        )
        return result.modified_count > 0
    except Exception as e:
        logger.error(f"Error updating object: {e}")
        return False

def delete_object(object_id: str) -> bool:
    """Удалить объект"""
    try:
        result = objects_collection.delete_one({'_id': ObjectId(object_id)})
        return result.deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting object: {e}")
        return False

# ============ НАЗНАЧЕНИЕ ПРОРАБОВ НА ОБЪЕКТЫ ============

def assign_foreman_to_object(telegram_id: int, object_name: str) -> bool:
    """Назначить прораба на объект (поддерживает множество объектов)"""
    try:
        # Добавляем объект в список объектов прораба
        result = users_collection.update_one(
            {'telegram_id': telegram_id},
            {'$addToSet': {'object_names': object_name}}
        )
        
        # Для обратной совместимости также обновляем объект
        objects_collection.update_one(
            {'name': object_name},
            {'$set': {
                'foreman_id': telegram_id,
                'foreman_name': get_user_by_id(telegram_id).get('name', '') if get_user_by_id(telegram_id) else ''
            }}
        )
        
        return result.modified_count > 0
    except Exception as e:
        logger.error(f"Error assigning foreman to object: {e}")
        return False

def unassign_foreman_from_object(telegram_id: int) -> bool:
    """Снять прораба со всех объектов (оставить только object_names)"""
    try:
        result = users_collection.update_one(
            {'telegram_id': telegram_id},
            {'$set': {'object_names': []}}
        )
        return result.modified_count > 0
    except Exception as e:
        logger.error(f"Error unassigning foreman: {e}")
        return False

def get_foreman_objects(telegram_id: int) -> list:
    """Получить объекты прораба"""
    try:
        foreman = get_user_by_id(telegram_id)
        if not foreman:
            return []
        
        # Новый формат (список объектов)
        if foreman.get('object_names'):
            objects = []
            for obj_name in foreman['object_names']:
                obj = get_object_by_name(obj_name)
                if obj:
                    objects.append(obj)
            return objects
        
        # Старый формат (один объект)
        if foreman.get('object_name'):
            obj = get_object_by_name(foreman['object_name'])
            return [obj] if obj else []
        
        return []
    except Exception as e:
        logger.error(f"Error getting foreman objects: {e}")
        return []

# ============ РАБОТА С АДМИНИСТРАТОРАМИ ============

def add_admin(telegram_id: int) -> bool:
    """Добавить администратора"""
    try:
        admins_collection.update_one(
            {'telegram_id': telegram_id},
            {'$set': {'telegram_id': telegram_id, 'role': 'admin'}},
            upsert=True
        )
        return True
    except Exception as e:
        logger.error(f"Error adding admin: {e}")
        return False

def is_admin(telegram_id: int) -> bool:
    """Проверить, является ли пользователь администратором"""
    try:
        admin = admins_collection.find_one({'telegram_id': telegram_id})
        return admin is not None
    except Exception as e:
        logger.error(f"Error checking admin: {e}")
        return False

def get_all_admins() -> list:
    """Получить всех администраторов"""
    try:
        admins = list(admins_collection.find())
        return [admin['telegram_id'] for admin in admins]
    except Exception as e:
        logger.error(f"Error getting admins: {e}")
        return []

def delete_admin(telegram_id: int) -> bool:
    """Удалить администратора"""
    try:
        result = admins_collection.delete_one({'telegram_id': telegram_id})
        return result.deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting admin: {e}")
        return False

# ============ РАБОТА СО СМЕТАМИ ============

def add_estimate(project_name: str, total_cost: float, materials_cost: float, labor_cost: float, object_id: str) -> bool:
    """Добавить смету"""
    try:
        estimate = {
            'project_name': project_name,
            'total_cost': total_cost,
            'materials_cost': materials_cost,
            'labor_cost': labor_cost,
            'object_id': object_id,
            'created_at': None  # можно добавить datetime
        }
        estimates_collection.insert_one(estimate)
        return True
    except Exception as e:
        logger.error(f"Error adding estimate: {e}")
        return False

def get_all_estimates() -> list:
    """Получить все сметы"""
    try:
        estimates = list(estimates_collection.find())
        return estimates
    except Exception as e:
        logger.error(f"Error getting estimates: {e}")
        return []

def delete_estimate(estimate_id: str) -> bool:
    """Удалить смету"""
    try:
        result = estimates_collection.delete_one({'_id': ObjectId(estimate_id)})
        return result.deleted_count > 0
    except Exception as e:
        logger.error(f"Error deleting estimate: {e}")
        return False

def save_object_estimate(object_id: str, works_data: list) -> bool:
    """Сохранить смету объекта (работы)"""
    try:
        # Удаляем старую смету
        works_collection.delete_one({'object_id': object_id})
        
        # Сохраняем новую
        works_collection.insert_one({
            'object_id': object_id,
            'works': works_data,
            'created_at': None
        })
        return True
    except Exception as e:
        logger.error(f"Error saving object estimate: {e}")
        return False

def get_object_estimate(object_id: str) -> list:
    """Получить смету объекта"""
    try:
        estimate = works_collection.find_one({'object_id': object_id})
        return estimate.get('works', []) if estimate else []
    except Exception as e:
        logger.error(f"Error getting object estimate: {e}")
        return []

def update_work_completed_volume(object_id: str, work_code: str, volume: float) -> bool:
    """Обновить выполненный объем работы в смете объекта"""
    try:
        estimate = works_collection.find_one({'object_id': object_id})
        if not estimate:
            return False
        
        works = estimate.get('works', [])
        updated = False
        
        for work in works:
            if work.get('code') == work_code:
                current = work.get('completed_volume', 0)
                work['completed_volume'] = current + volume
                updated = True
                break
        
        if updated:
            works_collection.update_one(
                {'object_id': object_id},
                {'$set': {'works': works}}
            )
        return updated
    except Exception as e:
        logger.error(f"Error updating work volume: {e}")
        return False

def search_works_in_estimate(object_id: str, search_code: str) -> list:
    """Поиск работ в смете по шифру"""
    try:
        estimate = works_collection.find_one({'object_id': object_id})
        if not estimate:
            return []
        
        works = estimate.get('works', [])
        results = []
        
        for work in works:
            code = work.get('code', '')
            if search_code.lower() in code.lower():
                results.append(work)
        
        return results
    except Exception as e:
        logger.error(f"Error searching works: {e}")
        return []

# ============ СОХРАНЕНИЕ ОТЧЁТОВ ============

def save_morning_report(user_id: int, object_id: str, workers_count: int, 
                        itp_data: str, equipment: str, info: str, date: datetime) -> bool:
    """Сохранить утренний отчёт"""
    try:
        report = {
            'user_id': user_id,
            'object_id': object_id,
            'type': 'morning',
            'workers_count': workers_count,
            'itp_data': itp_data,
            'equipment': equipment,
            'info': info,
            'date': date,
            'created_at': datetime.now()
        }
        reports_collection.insert_one(report)
        logger.info(f"Morning report saved for user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Error saving morning report: {e}")
        return False

def save_evening_report(user_id: int, object_id: str, completed_work: str, 
                        equipment: str, tomorrow_plan: str, info: str, 
                        weather: str, photo_count: int, drive_links: list, date: datetime) -> bool:
    """Сохранить вечерний отчёт"""
    try:
        report = {
            'user_id': user_id,
            'object_id': object_id,
            'type': 'evening',
            'completed_work': completed_work,
            'equipment': equipment,
            'tomorrow_plan': tomorrow_plan,
            'info': info,
            'weather': weather,
            'photo_count': photo_count,
            'drive_links': drive_links,
            'date': date,
            'created_at': datetime.now()
        }
        reports_collection.insert_one(report)
        logger.info(f"Evening report saved for user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Error saving evening report: {e}")
        return False

def save_intermediate_report(user_id: int, object_id: str, comment: str, 
                             facts: str = None, photos: list = None, 
                             drive_links: list = None, date: datetime = None) -> bool:
    """Сохранить промежуточный отчёт"""
    try:
        report = {
            'user_id': user_id,
            'object_id': object_id,
            'type': 'intermediate',
            'comment': comment,
            'facts': facts or '',
            'photos': photos or [],
            'drive_links': drive_links or [],
            'date': date or datetime.now(PYTZ_TIMEZONE),
            'created_at': datetime.now()
        }
        reports_collection.insert_one(report)
        logger.info(f"Intermediate report saved for user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Error saving intermediate report: {e}")
        return False

def save_weekly_report(user_id: int, object_id: str, summary: str, 
                       problems: str, next_week_plans: str, date: datetime) -> bool:
    """Сохранить еженедельный отчёт"""
    try:
        report = {
            'user_id': user_id,
            'object_id': object_id,
            'type': 'weekly',
            'summary': summary,
            'problems': problems,
            'next_week_plans': next_week_plans,
            'date': date,
            'created_at': datetime.now()
        }
        reports_collection.insert_one(report)
        logger.info(f"Weekly report saved for user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Error saving weekly report: {e}")
        return False

def save_weekly_works_report(user_id: int, object_id: str, works: list, date: datetime) -> bool:
    """Сохранить еженедельный отчёт с работами"""
    try:
        report = {
            'user_id': user_id,
            'object_id': object_id,
            'type': 'weekly_works',
            'works': works,
            'date': date,
            'created_at': datetime.now()
        }
        reports_collection.insert_one(report)
        logger.info(f"Weekly works report saved for user {user_id}, works: {len(works)}")
        return True
    except Exception as e:
        logger.error(f"Error saving weekly works report: {e}")
        return False

def update_work_completed_volume(object_id: str, work_code: str, volume: float) -> bool:
    """Обновить выполненный объём работы в смете объекта"""
    try:
        estimate = works_collection.find_one({'object_id': object_id})
        if not estimate:
            logger.warning(f"No estimate found for object {object_id}")
            return False
        
        works = estimate.get('works', [])
        updated = False
        
        for work in works:
            if work.get('code') == work_code:
                current = work.get('completed_volume', 0)
                work['completed_volume'] = current + volume
                updated = True
                break
        
        if updated:
            works_collection.update_one(
                {'object_id': object_id},
                {'$set': {'works': works}}
            )
            logger.info(f"Updated completed volume for work {work_code} on object {object_id}: +{volume}")
        
        return updated
    except Exception as e:
        logger.error(f"Error updating work completed volume: {e}")
        return False

def unassign_foreman_from_object(telegram_id: int) -> bool:
    """Снять прораба со всех объектов"""
    try:
        result = users_collection.update_one(
            {'telegram_id': telegram_id},
            {'$set': {'object_names': [], 'object_name': None}}
        )
        logger.info(f"Foreman {telegram_id} unassigned from all objects")
        return result.modified_count > 0
    except Exception as e:
        logger.error(f"Error unassigning foreman: {e}")
        return False

# ============ МИГРАЦИЯ И ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ============

def get_foreman_objects_old_format(telegram_id: int) -> list:
    """Получить объекты прораба (старый формат для обратной совместимости)"""
    try:
        foreman = get_user_by_id(telegram_id)
        if not foreman:
            return []
        
        # Старый формат - одно поле object_name
        if foreman.get('object_name'):
            obj = get_object_by_name(foreman['object_name'])
            return [obj] if obj else []
        
        # Новый формат - массив object_names
        if foreman.get('object_names'):
            objects = []
            for obj_name in foreman['object_names']:
                obj = get_object_by_name(obj_name)
                if obj:
                    objects.append(obj)
            return objects
        
        return []
    except Exception as e:
        logger.error(f"Error getting foreman objects (old format): {e}")
        return []

def migrate_foreman_objects_to_new_format() -> dict:
    """Миграция старых данных о объектах прорабов в новый формат"""
    try:
        migrated = 0
        all_foremen = get_all_foremen()
        
        for foreman in all_foremen:
            telegram_id = foreman.get('telegram_id')
            object_name = foreman.get('object_name')
            object_names = foreman.get('object_names', [])
            
            # Если есть старый формат и нет нового
            if object_name and not object_names:
                users_collection.update_one(
                    {'telegram_id': telegram_id},
                    {'$set': {'object_names': [object_name]}}
                )
                migrated += 1
                logger.info(f"Migrated foreman {telegram_id}: {object_name}")
        
        logger.info(f"Migration complete. Migrated {migrated} foremen")
        return {'migrated': migrated}
        
    except Exception as e:
        logger.error(f"Error migrating foreman objects: {e}")
        return {'migrated': 0, 'error': str(e)}

def get_all_foremen_with_objects() -> list:
    """Получить всех прорабов с их объектами (для детального отображения)"""
    try:
        foremen = get_all_foremen()
        result = []
        
        for foreman in foremen:
            objects = []
            
            # Новый формат
            if foreman.get('object_names'):
                for obj_name in foreman['object_names']:
                    obj = get_object_by_name(obj_name)
                    if obj:
                        objects.append(obj)
            # Старый формат
            elif foreman.get('object_name'):
                obj = get_object_by_name(foreman['object_name'])
                if obj:
                    objects.append(obj)
            
            result.append({
                'telegram_id': foreman.get('telegram_id'),
                'name': foreman.get('name'),
                'phone': foreman.get('phone'),
                'objects': objects
            })
        
        return result
    except Exception as e:
        logger.error(f"Error getting foremen with objects: {e}")
        return []

def get_object_estimate_summary(object_id: str) -> dict:
    """Получить сводку по смете объекта (общие объёмы)"""
    try:
        estimate = works_collection.find_one({'object_id': object_id})
        if not estimate:
            return {'total_works': 0, 'total_planned_volume': 0, 'total_completed_volume': 0}
        
        works = estimate.get('works', [])
        total_planned = sum(w.get('planned_volume', 0) for w in works)
        total_completed = sum(w.get('completed_volume', 0) for w in works)
        
        return {
            'total_works': len(works),
            'total_planned_volume': total_planned,
            'total_completed_volume': total_completed
        }
    except Exception as e:
        logger.error(f"Error getting estimate summary: {e}")
        return {'total_works': 0, 'total_planned_volume': 0, 'total_completed_volume': 0}

def search_works_by_name(object_id: str, search_name: str) -> list:
    """Поиск работ в смете по названию"""
    try:
        estimate = works_collection.find_one({'object_id': object_id})
        if not estimate:
            return []
        
        works = estimate.get('works', [])
        results = []
        
        for work in works:
            name = work.get('name', '')
            if search_name.lower() in name.lower():
                results.append(work)
        
        return results[:20]  # Максимум 20 результатов
    except Exception as e:
        logger.error(f"Error searching works by name: {e}")
        return []