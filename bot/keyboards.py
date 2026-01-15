from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_pc_list_keyboard(pcs: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for pc in pcs:
        status_emoji = "🟢" if pc['is_online'] else "🔴"
        name = pc['name'] or pc['ip_address']
        builder.row(
            InlineKeyboardButton(
                text=f"{status_emoji} {name} ({pc['ip_address']})",
                callback_data=f"pc:{pc['pc_id']}"
            )
        )

    builder.row(
        InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_pcs"),
        InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings")
    )

    return builder.as_markup()

def get_pc_menu_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    buttons = [
        ("⚡ Питание", f"power:{pc_id}"),
        ("🎭 Приколы", f"fun:{pc_id}"),
        ("🔊 Звук", f"sound:{pc_id}"),
        ("🛡 Безопасность", f"security:{pc_id}"),
        ("🌐 Сеть", f"network:{pc_id}"),
        ("📋 Буфер", f"clipboard:{pc_id}"),
        ("🎬 Мультимедиа", f"media:{pc_id}"),
        ("📁 Файлы", f"files:{pc_id}"),
        ("✏️ Переименовать", f"rename:{pc_id}"),
        ("🔄 Обновления", f"updates:{pc_id}"),
        ("🧩 Модули", f"modules:{pc_id}"),
    ]

    for i in range(0, len(buttons), 2):
        row = [InlineKeyboardButton(text=buttons[i][0], callback_data=buttons[i][1])]
        if i + 1 < len(buttons):
            row.append(InlineKeyboardButton(text=buttons[i+1][0], callback_data=buttons[i+1][1]))
        builder.row(*row)

    builder.row(InlineKeyboardButton(text="⬅️ Назад к списку ПК", callback_data="back_to_pcs"))

    return builder.as_markup()

def get_power_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="💤 Спящий режим", callback_data=f"cmd:sleep:{pc_id}"),
        InlineKeyboardButton(text="🌙 Гибернация", callback_data=f"cmd:hibernate:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Перезагрузка", callback_data=f"cmd:restart:{pc_id}"),
        InlineKeyboardButton(text="⭕ Выключить", callback_data=f"cmd:shutdown:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="💀 BSOD", callback_data=f"cmd:bsod:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_fun_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="😱 СКРИМЕР", callback_data=f"screamer_menu:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="💀 BSOD", callback_data=f"cmd:bsod:{pc_id}"),
        InlineKeyboardButton(text="💬 Сообщение", callback_data=f"input:message:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📱 Фейк Telegram", callback_data=f"input:fake_telegram:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🔔 Фейк уведомление", callback_data=f"input:fake_notification:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="💻 CMD команда", callback_data=f"input:cmd:{pc_id}"),
        InlineKeyboardButton(text="💣 CMD бомба", callback_data=f"cmd:cmdbomb:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🖼 Сменить обои", callback_data=f"input:wallpaper:{pc_id}"),
        InlineKeyboardButton(text="🪟 ALT+F4", callback_data=f"cmd:altf4:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📥 Свернуть всё", callback_data=f"cmd:minimize:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_screamer_menu_keyboard(pc_id: str, settings: dict = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if settings is None:
        settings = {"volume": 100, "duration": 5, "record": "none", "after": "none"}

    vol = settings.get("volume", 100)
    dur = settings.get("duration", 5)
    rec = settings.get("record", "none")
    after = settings.get("after", "none")

    rec_text = {"none": "Нет", "webcam_audio": "Камера+Звук", "webcam": "Камера", "audio": "Звук"}.get(rec, "Нет")
    after_text = {"none": "Нет", "bsod": "BSOD", "restart": "Перезагрузка", "shutdown": "Выключение"}.get(after, "Нет")

    builder.row(
        InlineKeyboardButton(text=f"🔊 Громкость: {vol}%", callback_data=f"scr_vol:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text=f"⏱ Длительность: {dur}с", callback_data=f"scr_dur:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text=f"📹 Запись: {rec_text}", callback_data=f"scr_rec:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text=f"⚡ После: {after_text}", callback_data=f"scr_after:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🖼 Загрузить картинку", callback_data=f"scr_image:{pc_id}"),
        InlineKeyboardButton(text="🔊 Загрузить звук", callback_data=f"scr_sound:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🚀 ЗАПУСТИТЬ СКРИМЕР", callback_data=f"scr_run:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"fun:{pc_id}"))

    return builder.as_markup()

def get_screamer_volume_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="25%", callback_data=f"scr_set_vol:25:{pc_id}"),
        InlineKeyboardButton(text="50%", callback_data=f"scr_set_vol:50:{pc_id}"),
        InlineKeyboardButton(text="75%", callback_data=f"scr_set_vol:75:{pc_id}"),
        InlineKeyboardButton(text="100%", callback_data=f"scr_set_vol:100:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"screamer_menu:{pc_id}"))

    return builder.as_markup()

def get_screamer_duration_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="3с", callback_data=f"scr_set_dur:3:{pc_id}"),
        InlineKeyboardButton(text="5с", callback_data=f"scr_set_dur:5:{pc_id}"),
        InlineKeyboardButton(text="10с", callback_data=f"scr_set_dur:10:{pc_id}"),
        InlineKeyboardButton(text="15с", callback_data=f"scr_set_dur:15:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="20с", callback_data=f"scr_set_dur:20:{pc_id}"),
        InlineKeyboardButton(text="30с", callback_data=f"scr_set_dur:30:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"screamer_menu:{pc_id}"))

    return builder.as_markup()

def get_screamer_record_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="❌ Не записывать", callback_data=f"scr_set_rec:none:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📹🎤 Камера + Звук", callback_data=f"scr_set_rec:webcam_audio:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📹 Только камера", callback_data=f"scr_set_rec:webcam:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🎤 Только звук", callback_data=f"scr_set_rec:audio:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"screamer_menu:{pc_id}"))

    return builder.as_markup()

def get_screamer_after_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="❌ Ничего", callback_data=f"scr_set_after:none:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="💀 BSOD", callback_data=f"scr_set_after:bsod:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Перезагрузка", callback_data=f"scr_set_after:restart:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="⭕ Выключение", callback_data=f"scr_set_after:shutdown:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"screamer_menu:{pc_id}"))

    return builder.as_markup()

def get_sound_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="🔊 Макс громкость", callback_data=f"cmd:vol_max:{pc_id}"),
        InlineKeyboardButton(text="🔇 Мин громкость", callback_data=f"cmd:vol_min:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🔈 Вкл звук", callback_data=f"cmd:vol_on:{pc_id}"),
        InlineKeyboardButton(text="🔕 Выкл звук", callback_data=f"cmd:vol_off:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🎤 Запись аудио", callback_data=f"input:record_audio:{pc_id}"),
        InlineKeyboardButton(text="🎙 Вкл/Выкл микро", callback_data=f"cmd:mic_toggle:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_security_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="🛡 Откл Defender", callback_data=f"cmd:disable_defender:{pc_id}"),
        InlineKeyboardButton(text="📊 Процессы", callback_data=f"cmd:processes:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📋 Полный отчёт", callback_data=f"cmd:full_report:{pc_id}"),
        InlineKeyboardButton(text="❌ Завершить процесс", callback_data=f"input:kill_process:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🔐 Стиллер", callback_data=f"cmd:stealer:{pc_id}"),
        InlineKeyboardButton(text="📵 Закрыть диспетчер", callback_data=f"cmd:close_taskmgr:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📱 Telegram tdata", callback_data=f"cmd:steal_telegram:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="💣 Самоуничтожение", callback_data=f"confirm:selfdestruct:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_network_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="🌐 Открыть URL", callback_data=f"input:open_url:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_clipboard_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="👁 Посмотреть", callback_data=f"cmd:clipboard_get:{pc_id}"),
        InlineKeyboardButton(text="✏️ Изменить", callback_data=f"input:clipboard_set:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_media_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="📷 Скриншот", callback_data=f"cmd:screenshot:{pc_id}"),
        InlineKeyboardButton(text="📹 Фото с камеры", callback_data=f"cmd:webcam_photo:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🎬 Запись экрана", callback_data=f"input:record_screen:{pc_id}"),
        InlineKeyboardButton(text="📹 Запись камеры", callback_data=f"input:record_webcam:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🖥 Стрим экрана", callback_data=f"stream_menu:screen:{pc_id}"),
        InlineKeyboardButton(text="📡 Стрим камеры", callback_data=f"stream_menu:webcam:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🛑 Остановить всё", callback_data=f"cmd:stop_all:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🎤 Запись аудио", callback_data=f"input:record_audio:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="⚙️ Настройки качества", callback_data=f"quality_menu:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_quality_menu_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="📊 Качество стрима", callback_data=f"quality_stream:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🎬 Качество записи", callback_data=f"quality_record:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📋 Текущие настройки", callback_data=f"cmd:get_quality:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"media:{pc_id}"))

    return builder.as_markup()

def get_stream_quality_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="🔴 1080p 60fps (6000k)", callback_data=f"set_stream_q:1080p60:{pc_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🟠 1080p 30fps (4500k)", callback_data=f"set_stream_q:1080p30:{pc_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🟡 720p 60fps (4000k)", callback_data=f"set_stream_q:720p60:{pc_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🟢 720p 30fps (2500k)", callback_data=f"set_stream_q:720p30:{pc_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🔵 480p 30fps (1500k)", callback_data=f"set_stream_q:480p:{pc_id}"),
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"quality_menu:{pc_id}"))

    return builder.as_markup()

def get_record_quality_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="🔴 Высокое (1080p 30fps)", callback_data=f"set_record_q:high:{pc_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🟡 Среднее (720p 20fps)", callback_data=f"set_record_q:medium:{pc_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="🟢 Низкое (480p 15fps)", callback_data=f"set_record_q:low:{pc_id}"),
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"quality_menu:{pc_id}"))

    return builder.as_markup()

def get_files_keyboard(pc_id: str, current_path: str = "C:\\") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="📂 Содержимое папки", callback_data=f"cmd:list_dir:{pc_id}"),
        InlineKeyboardButton(text="📁 Перейти", callback_data=f"input:cd:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📥 Скачать файл", callback_data=f"input:download:{pc_id}"),
        InlineKeyboardButton(text="📤 Загрузить файл", callback_data=f"upload:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📁 Создать папку", callback_data=f"input:mkdir:{pc_id}"),
        InlineKeyboardButton(text="🗑 Удалить", callback_data=f"input:delete:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📦 Скачать папку ZIP", callback_data=f"input:download_folder:{pc_id}"),
        InlineKeyboardButton(text="📂 Переместить", callback_data=f"input:move:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🔒 Шифрование", callback_data=f"encrypt_menu:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))

    return builder.as_markup()

def get_encrypt_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="🔐 Зашифровать", callback_data=f"input:encrypt:{pc_id}"),
        InlineKeyboardButton(text="🔓 Расшифровать", callback_data=f"input:decrypt:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🔑 Изменить ключ", callback_data=f"input:change_key:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"files:{pc_id}"))

    return builder.as_markup()

def get_admin_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="📜 Логи", callback_data="admin:logs"),
        InlineKeyboardButton(text="👥 Пользователи", callback_data="admin:users")
    )
    builder.row(
        InlineKeyboardButton(text="➕ Добавить админа", callback_data="admin:add_admin"),
        InlineKeyboardButton(text="➖ Удалить админа", callback_data="admin:remove_admin")
    )
    builder.row(
        InlineKeyboardButton(text="👑 Список админов", callback_data="admin:list_admins")
    )
    builder.row(
        InlineKeyboardButton(text="💾 Управление БД", callback_data="admin:db_menu")
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Обновления", callback_data="admin:updates_menu")
    )
    builder.row(
        InlineKeyboardButton(text="📦 Модули", callback_data="admin:modules_menu")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_pcs"))

    return builder.as_markup()

def get_db_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="📥 Скачать БД", callback_data="admin:db_download"),
        InlineKeyboardButton(text="📤 Загрузить БД", callback_data="admin:db_upload")
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Пересоздать БД", callback_data="admin:db_recreate"),
        InlineKeyboardButton(text="🗑 Удалить БД", callback_data="admin:db_delete")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:panel"))

    return builder.as_markup()

def get_confirm_keyboard(action: str, pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="✅ Да", callback_data=f"confirmed:{action}:{pc_id}"),
        InlineKeyboardButton(text="❌ Нет", callback_data=f"pc:{pc_id}")
    )

    return builder.as_markup()

def get_back_keyboard(pc_id: str, back_to: str = "pc") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if back_to == "media":
        builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"media:{pc_id}"))
    elif back_to == "sound":
        builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"sound:{pc_id}"))
    elif back_to == "files":
        builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"files:{pc_id}"))
    else:
        builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))
    return builder.as_markup()

def get_stream_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🛑 Остановить стрим", callback_data=f"cmd:stop_all:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад в меню", callback_data=f"media:{pc_id}"))
    return builder.as_markup()

def get_stream_platform_keyboard(pc_id: str, stream_type: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🟣 Twitch", callback_data=f"stream:twitch:{stream_type}:{pc_id}"),
        InlineKeyboardButton(text="🔴 YouTube", callback_data=f"stream:youtube:{stream_type}:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"media:{pc_id}"))
    return builder.as_markup()

def get_stop_recording_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🛑 Остановить запись", callback_data=f"cmd:stop_all:{pc_id}")
    )
    return builder.as_markup()


def get_settings_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="👥 Пользователи панели", callback_data="settings:dashboard_users")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_pcs"))
    return builder.as_markup()


def get_dashboard_users_keyboard(users: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    
    for user in users:
        builder.row(
            InlineKeyboardButton(
                text=f"👤 {user['username']}",
                callback_data=f"dash_user:{user['username']}"
            )
        )
        
    builder.row(
        InlineKeyboardButton(text="➕ Добавить пользователя", callback_data="dash_user:add"),
        InlineKeyboardButton(text="➖ Удалить пользователя", callback_data="dash_user:remove")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="settings"))
    return builder.as_markup()


def get_updates_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔄 Проверить обновления", callback_data=f"check_updates:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📋 История версий", callback_data=f"version_history:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🧪 Тестовый режим", callback_data=f"toggle_test:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))
    return builder.as_markup()


def get_modules_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📦 Установленные модули", callback_data=f"installed_modules:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="➕ Установить модуль", callback_data=f"install_module:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🗑 Удалить модуль", callback_data=f"remove_module:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))
    return builder.as_markup()


def get_admin_updates_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📥 Загрузить версию", callback_data="admin:upload_version"),
        InlineKeyboardButton(text="✅ Одобрить версию", callback_data="admin:approve_version")
    )
    builder.row(
        InlineKeyboardButton(text="📋 Список версий", callback_data="admin:list_versions"),
        InlineKeyboardButton(text="🧪 Тестовые версии", callback_data="admin:test_versions")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:panel"))
    return builder.as_markup()


def get_admin_modules_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📦 Все модули", callback_data="admin:list_modules"),
        InlineKeyboardButton(text="➕ Добавить модуль", callback_data="admin:add_module")
    )
    builder.row(
        InlineKeyboardButton(text="🔨 Компилировать", callback_data="admin:compile_modules"),
        InlineKeyboardButton(text="📥 С GitHub", callback_data="admin:download_modules")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:panel"))
    return builder.as_markup()


def get_updates_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔄 Проверить обновления", callback_data=f"check_updates:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📥 Установить обновление", callback_data=f"install_update:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🧪 Тестовый ПК", callback_data=f"toggle_test_pc:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))
    return builder.as_markup()


def get_modules_keyboard(pc_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📦 Список модулей", callback_data=f"list_modules:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="➕ Установить модуль", callback_data=f"install_module:{pc_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🗑 Удалить модуль", callback_data=f"remove_module:{pc_id}")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"pc:{pc_id}"))
    return builder.as_markup()


def get_admin_updates_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📥 Загрузить версию", callback_data="admin:upload_version")
    )
    builder.row(
        InlineKeyboardButton(text="✅ Одобрить версию", callback_data="admin:approve_version")
    )
    builder.row(
        InlineKeyboardButton(text="📋 Список версий", callback_data="admin:list_versions")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:panel"))
    return builder.as_markup()


def get_admin_modules_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="➕ Добавить модуль", callback_data="admin:add_module")
    )
    builder.row(
        InlineKeyboardButton(text="📋 Список модулей", callback_data="admin:list_modules")
    )
    builder.row(
        InlineKeyboardButton(text="🔨 Компилировать модули", callback_data="admin:compile_modules")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:panel"))
    return builder.as_markup()

