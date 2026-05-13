#!/usr/bin/env python
"""Главный файл бота - точка входа"""

from telegram.ext import Application, CommandHandler, ConversationHandler, CallbackQueryHandler, MessageHandler, filters
from datetime import datetime
from config import BOT_TOKEN, logger
from handlers.common_handlers import start, menu_command, handle_keyboard_commands, admin_menu, _post_init
from handlers.admin_handlers import (
    admin_menu_callback, foremen_menu, add_foreman_handler, process_foreman_name,
    process_foreman_phone, process_foreman_telegram_id, edit_foreman_handler,
    select_edit_field, waiting_for_new_value, delete_foreman_handler,
    confirm_delete_foreman, process_delete_foreman, assign_foreman_handler,
    select_object_for_foreman, process_assign_foreman, unassign_foreman_handler,
    confirm_unassign_foreman, process_unassign_foreman, manage_foreman_objects_handler,
    manage_specific_foreman_objects, objects_menu, objects_menu_callback,
    add_object_handler, process_object_name, process_object_contract_first,
    process_object_date_period, process_object_address, process_object_description,
    process_object_estimate_file, view_object_handler, edit_object_handler,
    select_object_field_to_edit, process_edit_object, delete_object_handler,
    confirm_delete_object, process_delete_object, assign_object_foreman_handler,
    select_foreman_for_object, process_assign_foreman_to_object,
    admins_menu, admins_menu_callback, process_add_admin, delete_admin_handler,
    confirm_delete_admin, process_delete_admin, estimates_menu, estimate_menu_callback,
    add_estimate_handler, process_estimate_object, process_estimate_project_name,
    process_estimate_total_cost, process_estimate_materials_cost,
    process_estimate_labor_cost, view_estimate_handler, delete_estimate_handler,
    confirm_delete_estimate, unassign_foreman_handler, confirm_unassign_foreman, process_unassign_foreman,
    manage_foreman_objects_handler, manage_specific_foreman_objects, edit_foreman_data, manage_object_codes_handler, set_object_code_handler,
    process_object_code_input, process_object_code_name,
    process_object_code_unit, process_object_code_volume
)
from handlers.foreman_handlers import (
    foreman_menu, foreman_menu_callback, reports_menu, edit_my_data,
    edit_my_data_callback, process_my_new_value, handle_morning_report,
    handle_evening_report, handle_intermediate_report, handle_weekly_report,
    handle_reports_menu, handle_workday_question, handle_object_selection_from_keyboard, ask_workday_question, process_morning_weather_first
)
from handlers.report_handlers import (
    select_object_for_report, process_object_selection_for_report,
    start_report_creation, process_report_date_selection, process_custom_date_input,
    process_morning_workers, process_morning_itp_choice, process_itp_custom_number,
    handle_equipment_question, process_morning_equipment, process_morning_info,
    process_evening_work, process_evening_equipment, process_evening_plan,
    process_evening_info, process_evening_weather, process_intermediate_info,
    process_photos, handle_done_command, process_weekly_method_selection,
    process_work_code_search, process_work_selection, process_work_volume_input,
    process_excel_file_upload, process_intermediate_facts, process_weekly_summary, process_weekly_problems,
    process_weekly_plans, start_report_input_from_message, save_intermediate_report_with_photos
)
from states import (
    ADMIN_MENU, FOREMAN_MENU, OBJECT_MENU, ADMIN_USER_MENU, ESTIMATE_MENU,
    WAITING_FOR_NAME, WAITING_FOR_PHONE, WAITING_FOR_TELEGRAM_ID,
    WAITING_FOR_OBJECT_NAME, WAITING_FOR_OBJECT_ADDRESS, WAITING_FOR_OBJECT_DESCRIPTION,
    WAITING_FOR_OBJECT_CONTRACT, WAITING_FOR_OBJECT_DATE_PERIOD, WAITING_FOR_OBJECT_ESTIMATE_FILE,
    ADD_ADMIN, DELETE_ADMIN, WAITING_FOR_ESTIMATE_OBJECT, WAITING_FOR_ESTIMATE_PROJECT_NAME,
    WAITING_FOR_ESTIMATE_TOTAL_COST, WAITING_FOR_ESTIMATE_MATERIALS_COST,
    WAITING_FOR_ESTIMATE_LABOR_COST, WAITING_FOR_ESTIMATE_DELETE,
    SELECT_FOREMAN_TO_EDIT, SELECT_EDIT_FIELD, WAITING_FOR_NEW_VALUE,
    SELECT_FOREMAN_TO_DELETE, CONFIRM_DELETE_FOREMAN, SELECT_FOREMAN_TO_ASSIGN,
    SELECT_OBJECT_TO_ASSIGN, SELECT_FOREMAN_TO_UNASSIGN, CONFIRM_UNASSIGN_FOREMAN,
    DELETE_OBJECT, CONFIRM_DELETE_OBJECT, SELECT_OBJECT_TO_EDIT, ASSIGN_OBJECT,
    SELECT_OBJECT_FOR_REPORT, WAITING_FOR_REPORT_DATE, WAITING_FOR_CUSTOM_DATE,
    WAITING_FOR_MORNING_WORKERS, WAITING_FOR_MORNING_ITP, WAITING_FOR_MORNING_EQUIPMENT,
    WAITING_FOR_MORNING_INFO, WAITING_FOR_EVENING_WORK, WAITING_FOR_EVENING_EQUIPMENT,
    WAITING_FOR_EVENING_PLAN, WAITING_FOR_EVENING_INFO, WAITING_FOR_EVENING_WEATHER,
    WAITING_FOR_INTERMEDIATE_INFO, WAITING_FOR_PHOTOS, EDIT_MY_DATA, WAITING_FOR_MY_NEW_VALUE,
    WEEKLY_REPORT_METHOD_SELECTION, WAITING_FOR_EXCEL_FILE, WAITING_FOR_WORK_CODE_SEARCH,
    WAITING_FOR_WORK_VOLUME, WORK_CODE_SELECTION, WAITING_FOR_EQUIPMENT_QUESTION,
    WAITING_FOR_ITP_CUSTOM_NUMBER, ASK_WORKDAY, WAITING_FOR_MORNING_WEATHER,
    WAITING_FOR_OBJECT_CODE, WAITING_FOR_OBJECT_CODE_NAME, WAITING_FOR_OBJECT_CODE_UNIT,
    WAITING_FOR_OBJECT_CODE_VOLUME
)

from utils import (
    validate_telegram_id, format_phone_number, truncate_text,
    format_date_russian, parse_custom_date
)

def main() -> None:
    """Главная функция запуска бота"""
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN is not set in environment variables")
        return
    
    application = Application.builder().token(BOT_TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('start', start),
            CommandHandler('menu', menu_command),
            MessageHandler(filters.TEXT & ~filters.COMMAND, handle_keyboard_commands),
            CallbackQueryHandler(admin_menu, pattern=r"^admin_menu$"),
            CallbackQueryHandler(foreman_menu, pattern=r"^foreman_menu$")
        ],
        states={
            # Админ меню
            ADMIN_MENU: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_keyboard_commands),
                CallbackQueryHandler(admin_menu_callback, pattern=r"^(foremen|objects|admins|estimates|back_to_admin|switch_to_foreman_mode)$"),
                CallbackQueryHandler(admin_menu, pattern=r"^admin_menu$"),
                CallbackQueryHandler(add_foreman_handler, pattern=r"^add_foreman$"),
                CallbackQueryHandler(edit_foreman_handler, pattern=r"^edit_foreman$"),
                CallbackQueryHandler(delete_foreman_handler, pattern=r"^delete_foreman$"),
                CallbackQueryHandler(assign_foreman_handler, pattern=r"^assign_foreman$"),
                CallbackQueryHandler(unassign_foreman_handler, pattern=r"^unassign_foreman$"),
                CallbackQueryHandler(manage_foreman_objects_handler, pattern=r"^manage_foreman_objects$"),
                CallbackQueryHandler(manage_specific_foreman_objects, pattern=r"^manage_foreman_obj_\d+$")
            ],
            ASK_WORKDAY: [
                CallbackQueryHandler(ask_workday_question, pattern=r"^(workday_yes|workday_no)$")
            ],
            WAITING_FOR_MORNING_WEATHER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, process_morning_weather_first)
            ],
            WAITING_FOR_OBJECT_CODE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_code_input)
            ],
            WAITING_FOR_OBJECT_CODE_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_code_name)
            ],
            WAITING_FOR_OBJECT_CODE_UNIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_code_unit)
            ],
            WAITING_FOR_OBJECT_CODE_VOLUME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_code_volume)
            ],
            # Меню прораба
            FOREMAN_MENU: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_keyboard_commands),
                CallbackQueryHandler(foreman_menu, pattern=r"^foreman_menu$"),
                CallbackQueryHandler(foreman_menu_callback)
            ],
            
            # Редактирование своих данных
            EDIT_MY_DATA: [CallbackQueryHandler(edit_my_data_callback)],
            WAITING_FOR_MY_NEW_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_my_new_value)],
            
            # Управление объектами
            OBJECT_MENU: [CallbackQueryHandler(objects_menu_callback)],
            WAITING_FOR_OBJECT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_name)],
            WAITING_FOR_OBJECT_CONTRACT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_contract_first)],
            WAITING_FOR_OBJECT_DATE_PERIOD: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_date_period)],
            WAITING_FOR_OBJECT_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_address)],
            WAITING_FOR_OBJECT_DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_object_description)],
            WAITING_FOR_OBJECT_ESTIMATE_FILE: [
                MessageHandler(filters.Document.ALL, process_object_estimate_file),
                CallbackQueryHandler(process_object_estimate_file, pattern=r"^skip_estimate$")
            ],
            
            # Управление администраторами
            ADMIN_USER_MENU: [CallbackQueryHandler(admins_menu_callback)],
            ADD_ADMIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_add_admin)],
            DELETE_ADMIN: [
                CallbackQueryHandler(confirm_delete_admin, pattern=r"^delete_admin_\d+$"),
                CallbackQueryHandler(process_delete_admin, pattern=r"^confirm_delete_admin_\d+$"),
                CallbackQueryHandler(admin_menu, pattern=r"^back_to_admin$")
            ],
            
            # Управление сметами
            ESTIMATE_MENU: [CallbackQueryHandler(estimate_menu_callback)],
            WAITING_FOR_ESTIMATE_OBJECT: [
                CallbackQueryHandler(process_estimate_object, pattern=r"^est_obj_"),
                CallbackQueryHandler(estimates_menu, pattern=r"^back_to_estimates$")
            ],
            WAITING_FOR_ESTIMATE_PROJECT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_estimate_project_name)],
            WAITING_FOR_ESTIMATE_TOTAL_COST: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_estimate_total_cost)],
            WAITING_FOR_ESTIMATE_MATERIALS_COST: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_estimate_materials_cost)],
            WAITING_FOR_ESTIMATE_LABOR_COST: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_estimate_labor_cost)],
            WAITING_FOR_ESTIMATE_DELETE: [CallbackQueryHandler(confirm_delete_estimate, pattern=r"^del_est_")],
            
            # Добавление/редактирование/удаление прорабов
            WAITING_FOR_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_foreman_name)],
            WAITING_FOR_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_foreman_phone)],
            WAITING_FOR_TELEGRAM_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_foreman_telegram_id)],
            SELECT_FOREMAN_TO_EDIT: [CallbackQueryHandler(select_edit_field, pattern=r"^edit_foreman_\d+$")],
            SELECT_EDIT_FIELD: [CallbackQueryHandler(waiting_for_new_value, pattern=r"^edit_field_")],
            WAITING_FOR_NEW_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, waiting_for_new_value)],
            SELECT_FOREMAN_TO_DELETE: [CallbackQueryHandler(confirm_delete_foreman, pattern=r"^delete_foreman_\d+$")],
            CONFIRM_DELETE_FOREMAN: [CallbackQueryHandler(process_delete_foreman, pattern=r"^confirm_delete_foreman$")],
            
            # Назначение прорабов
            SELECT_FOREMAN_TO_ASSIGN: [CallbackQueryHandler(select_object_for_foreman, pattern=r"^assign_foreman_\d+$")],
            SELECT_OBJECT_TO_ASSIGN: [CallbackQueryHandler(process_assign_foreman, pattern=r"^assign_object_")],
            SELECT_FOREMAN_TO_UNASSIGN: [CallbackQueryHandler(confirm_unassign_foreman, pattern=r"^unassign_foreman_\d+$")],
            CONFIRM_UNASSIGN_FOREMAN: [CallbackQueryHandler(process_unassign_foreman, pattern=r"^confirm_unassign_\d+$")],
            ASSIGN_OBJECT: [
                CallbackQueryHandler(select_foreman_for_object, pattern=r"^select_foreman_for_object_"),
                CallbackQueryHandler(process_assign_foreman_to_object, pattern=r"^assign_foreman_to_object_")
            ],
            
            # Удаление объектов
            DELETE_OBJECT: [CallbackQueryHandler(confirm_delete_object, pattern=r"^delete_object_")],
            CONFIRM_DELETE_OBJECT: [CallbackQueryHandler(process_delete_object, pattern=r"^confirm_delete_object$")],
            SELECT_OBJECT_TO_EDIT: [CallbackQueryHandler(select_object_field_to_edit, pattern=r"^edit_object_")],
            
            # Отчёты
            SELECT_OBJECT_FOR_REPORT: [
                CallbackQueryHandler(process_object_selection_for_report, pattern=r"^select_obj_"),
                CallbackQueryHandler(reports_menu, pattern=r"^reports$")
            ],
            WAITING_FOR_REPORT_DATE: [CallbackQueryHandler(process_report_date_selection)],
            WAITING_FOR_CUSTOM_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_custom_date_input)],
            
            # Утренний отчёт
            WAITING_FOR_MORNING_WORKERS: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_morning_workers)],
            WAITING_FOR_MORNING_ITP: [CallbackQueryHandler(process_morning_itp_choice, pattern=r"^itp_(1|2|0|other)$")],
            WAITING_FOR_ITP_CUSTOM_NUMBER: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_itp_custom_number)],
            WAITING_FOR_EQUIPMENT_QUESTION: [CallbackQueryHandler(handle_equipment_question, pattern=r"^(equipment_yes|equipment_no)$")],
            WAITING_FOR_MORNING_EQUIPMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_morning_equipment)],
            WAITING_FOR_MORNING_INFO: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_morning_info)],
            
            # Вечерний отчёт
            WAITING_FOR_EVENING_WORK: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_evening_work)],
            WAITING_FOR_EVENING_EQUIPMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_evening_equipment)],
            WAITING_FOR_EVENING_PLAN: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_evening_plan)],
            WAITING_FOR_EVENING_INFO: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_evening_info)],
            WAITING_FOR_EVENING_WEATHER: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_evening_weather)],
            
            # Промежуточный отчёт
            WAITING_FOR_INTERMEDIATE_INFO: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_intermediate_info)],
            
            # Фотографии
            WAITING_FOR_PHOTOS: [
                MessageHandler(filters.PHOTO, process_photos),
                CommandHandler('done', handle_done_command)
            ],
            
            # Еженедельный отчёт
            WEEKLY_REPORT_METHOD_SELECTION: [CallbackQueryHandler(process_weekly_method_selection)],
            WAITING_FOR_WORK_CODE_SEARCH: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_work_code_search)],
            WORK_CODE_SELECTION: [CallbackQueryHandler(process_work_selection)],
            WAITING_FOR_WORK_VOLUME: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_work_volume_input)],
            WAITING_FOR_EXCEL_FILE: [MessageHandler(filters.Document.ALL, process_excel_file_upload)],
        },
        fallbacks=[
            CommandHandler('start', start),
            CommandHandler('menu', menu_command)
        ]
    )
    
    application.add_handler(conv_handler)
    application.post_init = _post_init
    application.run_polling()


if __name__ == "__main__":
    main()