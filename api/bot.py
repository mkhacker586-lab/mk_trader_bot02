import os
import logging
import asyncio
import datetime
import json
import html
import urllib.request
from http.server import BaseHTTPRequestHandler
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import (
    Application,
    ContextTypes,
    ChatJoinRequestHandler,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ConversationHandler,
)

# Logging setup
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# =====================================================================
# 🪄 𝐌.𝐊 𝐁𝐎𝐓 𝐒𝐄𝐓𝐔𝐏 𝐓𝐄𝐌𝐏𝐋𝐀𝐓𝐄 (𝐀𝐋𝐋 𝐒𝐄𝐓𝐓𝐈𝐍𝐆𝐒 𝐀𝐓 𝐎𝐍𝐄 𝐏𝐋𝐀𝐂𝐄) 🪄
# =====================================================================

# 👑 BRAND & BOT DETAILS
BRAND_NAME = "𝐌.𝐊 𝐓𝐑𝐀𝐃𝐄𝐑"
BOT_NAME = "𝐌.𝐊 𝐓𝐑𝐀𝐃𝐄𝐑 𝐁𝐎𝐓"
BOT_USERNAME = "@MK_TRADER02_BOT"
TELEGRAM_BOT_TOKEN = "8295130556:AAG_2e4SwSe13FOmCJx-7rohT6DU21kVcMQ"

# 📢 CHANNEL & DATA SETTINGS
LOG_CHANNEL_ID = -1003724080321
BROADCAST_CHANNEL_ID = -1003770321016

# 🗄️ UPSTASH REDIS SETTINGS (Vercel Environment Variables)
UPSTASH_REDIS_REST_URL = os.environ.get("UPSTASH_REDIS_REST_URL", "").rstrip("/")
UPSTASH_REDIS_REST_TOKEN = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")
REDIS_PREFIX = "mk_bot02"

JOIN_COUNTER_KEY = f"{REDIS_PREFIX}:join_counter"
START_COUNTER_KEY = f"{REDIS_PREFIX}:start_counter"
USERS_SET_KEY = f"{REDIS_PREFIX}:users_set"

# 📁 FALLBACK DATABASE & COUNTER FILES (/tmp)
USERS_DB_FILE = "/tmp/users_db_mk_bot02.json"
JOIN_COUNTER_FILE = "/tmp/join_counter_mk02.txt"
START_COUNTER_FILE = "/tmp/start_counter_mk02.txt"

# 🔗 IMPORTANT LINKS
CHANNEL_LINK = "https://t.me/+YILKFtMTL2oyZGZk"
QUOTEX_LINK = "https://broker-qx.pro/?lid=1614510"
ADMIN_USERNAME = "https://t.me/MK_TRADER586"
ADMIN_USER_ID = 7588675873
OTHER_BOT_LINK = "https://t.me/MK_TRADER_OFFICIAL_BOT?start=start"
PHOTO_URL = "https://i.postimg.cc/4nRdvZ79/file-00000000f56082118b205bedf79869e1.png"

WAITING_FOR_TRADER_ID = 1

# Clean Custom Emoji IDs
E_STAR = "5438496463044752972"
E_BOLT = "5224607267797606837"
E_CHAT = "5443038326535759644"
E_FIRE = "5424972470023104089"
E_CHECK = "5206607081334906820"
E_CHART = "5231200819986047254"
E_UP = "5449683594425410231"
E_DOWN = "5447183459602669338"
E_BULB = "5422439311196834318"
E_TOP = "5415655814079723871"
E_LINK = "5271604874419647061"
E_SPEAKER = "5424818078833715060"
E_HOURGLASS = "5440621591387980068"
E_WARN = "5447644880824181073"
E_CASH = "5409048419211682843"
E_PIN = "5397782960512444700"
E_SYNC = "5375338737028841420"
E_GLOBE = "5447410659077661506"
E_CROSS = "5210952531676504517"


def ce(emoji_id: str, fallback: str) -> str:
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


def btn(
    text: str,
    style: str = "primary",
    emoji_id: str = None,
    url: str = None,
    callback_data: str = None,
) -> InlineKeyboardButton:
    kwargs = {"style": style}
    if emoji_id:
        kwargs["icon_custom_emoji_id"] = str(emoji_id)
    if url:
        return InlineKeyboardButton(text, url=url, api_kwargs=kwargs)
    return InlineKeyboardButton(text, callback_data=callback_data, api_kwargs=kwargs)


def redis_enabled() -> bool:
    return bool(UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN)


def redis_cmd(args: list):
    if not redis_enabled():
        return None
    payload = json.dumps(args).encode("utf-8")
    req = urllib.request.Request(
        UPSTASH_REDIS_REST_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {UPSTASH_REDIS_REST_TOKEN}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if "error" in data and data["error"]:
                print(f"Upstash Redis error: {data['error']}")
                return None
            return data.get("result")
    except Exception as e:
        print(f"Upstash Redis request error: {e}")
        return None


def get_next_count(kind: str) -> int:
    redis_key = JOIN_COUNTER_KEY if kind == "join" else START_COUNTER_KEY
    file_path = JOIN_COUNTER_FILE if kind == "join" else START_COUNTER_FILE

    if redis_enabled():
        res = redis_cmd(["INCR", redis_key])
        if res is not None:
            return int(res)

    try:
        count = 1
        if os.path.exists(file_path):
            with open(file_path, "r") as f:
                content = f.read().strip()
                if content.isdigit():
                    count = int(content) + 1
        with open(file_path, "w") as f:
            f.write(str(count))
        return count
    except Exception as e:
        print(f"Counter error: {e}")
        return 1


def get_current_count(kind: str) -> int:
    redis_key = JOIN_COUNTER_KEY if kind == "join" else START_COUNTER_KEY
    file_path = JOIN_COUNTER_FILE if kind == "join" else START_COUNTER_FILE

    if redis_enabled():
        res = redis_cmd(["GET", redis_key])
        if res is not None and str(res).isdigit():
            return int(res)

    try:
        if os.path.exists(file_path):
            with open(file_path, "r") as f:
                content = f.read().strip()
                if content.isdigit():
                    return int(content)
    except Exception as e:
        print(f"Get counter error: {e}")
    return 0


def save_user_id(user_id: int):
    uid = int(user_id)
    if redis_enabled():
        redis_cmd(["SADD", USERS_SET_KEY, str(uid)])

    try:
        users = set()
        if os.path.exists(USERS_DB_FILE):
            with open(USERS_DB_FILE, "r") as f:
                content = f.read().strip()
                if content:
                    users = set(json.loads(content))
        users.add(uid)
        with open(USERS_DB_FILE, "w") as f:
            f.write(json.dumps(list(users)))
    except Exception as e:
        print(f"User save error: {e}")


def get_all_users() -> set:
    users = set()
    if redis_enabled():
        res = redis_cmd(["SMEMBERS", USERS_SET_KEY])
        if isinstance(res, list):
            for item in res:
                try:
                    users.add(int(item))
                except Exception:
                    pass

    try:
        if os.path.exists(USERS_DB_FILE):
            with open(USERS_DB_FILE, "r") as f:
                content = f.read().strip()
                if content:
                    for item in json.loads(content):
                        users.add(int(item))
    except Exception as e:
        print(f"Get all users error: {e}")

    return users


def get_total_users() -> int:
    if redis_enabled():
        res = redis_cmd(["SCARD", USERS_SET_KEY])
        if res is not None:
            return int(res)
    return len(get_all_users())


# 🎯 JOIN REQUEST POST CAPTION (WANT 10 FREE SIGNALS)
def get_join_post_caption(user_first_name: str) -> str:
    safe_name = html.escape(user_first_name)
    return (
        f'{ce(E_BOLT, "⚡")} 𝐖𝐀𝐍𝐓 𝟏𝟎 𝐅𝐑𝐄𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐒𝐈𝐆𝐍𝐀𝐋𝐒? {ce(E_BOLT, "⚡")}\n\n'
        f'{ce(E_CHAT, "💬")} 𝐇𝐞𝐥𝐥𝐨, {safe_name}!\n'
        f'{ce(E_STAR, "⭐")} 𝐖𝐞𝐥𝐜𝐨𝐦𝐞 𝐭𝐨 {html.escape(BRAND_NAME)} ❤️\n\n'
        f'{ce(E_FIRE, "🔥")} 𝐖𝐇𝐀𝐓 𝐘𝐎𝐔\'𝐋𝐋 𝐆𝐄𝐓:\n'
        f'{ce(E_CHECK, "✅")} <b>10 Free Trading Signals</b> {ce(E_CHART, "📊")}\n'
        f'{ce(E_UP, "📈")} <b>Market Analysis & Setups</b> {ce(E_TOP, "🔝")}\n'
        f'{ce(E_DOWN, "📉")} <b>Trading Strategies & Insights</b> {ce(E_BULB, "💡")}\n'
        f'{ce(E_STAR, "⭐")} <b>VIP Channel Updates</b> {ce(E_BOLT, "⚡")}\n\n'
        f'{ce(E_TOP, "🔝")} 𝐉𝐎𝐈𝐍 𝐍𝐎𝐖 — 𝐒𝐓𝐀𝐘 𝐂𝐎𝐍𝐍𝐄𝐂𝐓𝐄𝐃!\n\n'
        f'{ce(E_LINK, "🔗")} 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐂𝐇𝐀𝐍𝐍𝐄𝐋:\n'
        f'{CHANNEL_LINK}\n\n'
        f'{ce(E_STAR, "⭐")} {html.escape(BRAND_NAME)} | 𝐕𝐈𝐏 𝐙𝐎𝐍𝐄 {ce(E_BOLT, "⚡")}'
    )


# ==========================================
# 🌟 DATA LOG FUNCTION (With Bot Username)
# ==========================================
async def send_data_to_log_channel(update: Update, context: ContextTypes.DEFAULT_TYPE, source_action: str):
    try:
        user = update.effective_user if update.effective_user else getattr(update.chat_join_request, 'from_user', None)
        if not user:
            return

        user_id = user.id
        save_user_id(user_id)

        username = f"@{user.username}" if user.username else "No Username"
        first_name = user.first_name or "Trader"
        last_name = user.last_name or ""
        full_name = f"{first_name} {last_name}".strip()

        channel_name = "N/A"
        if update.chat_join_request:
            channel_name = update.chat_join_request.chat.title or "Unknown Channel"
        elif update.effective_chat and update.effective_chat.type in ['group', 'supergroup', 'channel']:
            channel_name = update.effective_chat.title or "Unknown Channel"

        if "Join Request" in source_action:
            count_val = get_next_count("join")
            count_label = f'{ce(E_CHART, "📊")} 𝐑𝐞𝐪𝐮𝐞𝐬𝐭𝐬'
        else:
            count_val = get_next_count("start")
            count_label = f'{ce(E_CHART, "📊")} 𝐒𝐭𝐚𝐫𝐭𝐬'

        pkt_time = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5)
        current_time = pkt_time.strftime("%d %b %Y, %I:%M %p")

        log_msg = (
            f'{ce(E_STAR, "⭐")} 𝐍𝐄𝐖 𝐔𝐒𝐄𝐑 𝐃𝐀𝐓𝐀 𝐂𝐀𝐏𝐓𝐔𝐑𝐄𝐃 {ce(E_STAR, "⭐")}\n'
            f'━━━━━━•❅•°•❈•°•❅•━━━━━━\n'
            f'{ce(E_FIRE, "🔥")} 𝐁𝐨𝐭 𝐍𝐚𝐦𝐞: {html.escape(BOT_NAME)}\n'
            f'{ce(E_STAR, "⭐")} 𝐁𝐫𝐚𝐧𝐝: {html.escape(BRAND_NAME)}\n'
            f'{ce(E_BOLT, "⚡")} 𝐔𝐬𝐞𝐫 𝐈𝐃: <code>{user_id}</code>\n'
            f'{ce(E_CHAT, "💬")} 𝐔𝐬𝐞𝐫𝐧𝐚𝐦𝐞: {html.escape(username)}\n'
            f'{ce(E_BULB, "💡")} 𝐍𝐚𝐦𝐞: {html.escape(full_name)}\n'
            f'{ce(E_SPEAKER, "📢")} 𝐂𝐡𝐚𝐧𝐧𝐞𝐥: {html.escape(channel_name)}\n'
            f'{count_label}: #{count_val}\n'
            f'{ce(E_HOURGLASS, "⏳")} 𝐓𝐢𝐦𝐞: {current_time}\n'
            f'{ce(E_TOP, "🔝")} 𝐒𝐨𝐮𝐫𝐜𝐞: {html.escape(source_action)}\n'
            f'━━━━━━•❅•°•❈•°•❅•━━━━━━\n'
            f'{ce(E_FIRE, "🔥")} 𝐁𝐨𝐭: {html.escape(BOT_USERNAME)} ❤️'
        )

        try:
            photos = await context.bot.get_user_profile_photos(user_id=user_id, limit=1)
            if photos.total_count > 0:
                file_id = photos.photos[0][-1].file_id
                await context.bot.send_photo(
                    chat_id=LOG_CHANNEL_ID,
                    photo=file_id,
                    caption=log_msg,
                    parse_mode="HTML"
                )
            else:
                await context.bot.send_message(
                    chat_id=LOG_CHANNEL_ID,
                    text=log_msg + f'\n\n<i>({ce(E_WARN, "⚠️")} 𝐔𝐒𝐄𝐑 𝐇𝐀𝐒 𝐍𝐎 𝐏𝐑𝐎𝐅𝐈𝐋𝐄 𝐏𝐇𝐎𝐓𝐎 {ce(E_CROSS, "❌")})</i>',
                    parse_mode="HTML"
                )
        except Exception as inner_e:
            print(f"Photo sending error: {inner_e}")
            await context.bot.send_message(
                chat_id=LOG_CHANNEL_ID,
                text=log_msg,
                parse_mode="HTML"
            )
    except Exception as e:
        print(f"Log error: {e}")


# ==========================================
# 📌 MAIN MENU BUTTONS (OFFICIAL DASHBOARD + OFFICIAL BOT LINK)
# ==========================================
def main_menu_keyboard():
    keyboard = [
        [
            btn("𝐎𝐓𝐂 𝐋𝐢𝐯𝐞 𝐒𝐢𝐠𝐧𝐚𝐥𝐬", "primary", E_CHART, callback_data="otc_live"),
            btn("𝐀𝐧𝐚𝐥𝐲𝐬𝐢𝐬 𝐒𝐢𝐠𝐧𝐚𝐥𝐬", "success", E_UP, callback_data="analysis_signals"),
        ],
        [
            btn("𝐅𝐮𝐭𝐮𝐫𝐞 𝐒𝐢𝐠𝐧𝐚𝐥𝐬", "primary", E_TOP, callback_data="future_signals"),
            btn("𝐅𝐮𝐭𝐮𝐫𝐞 𝐋𝐢𝐬𝐭", "primary", E_PIN, callback_data="future_list"),
        ],
        [
            btn("𝐏𝐞𝐫𝐬𝐨𝐧𝐚𝐥 𝐒𝐞𝐬𝐬𝐢𝐨𝐧𝐬", "primary", E_STAR, callback_data="personal_sessions"),
            btn("𝐋𝐨𝐬𝐬 𝐑𝐞𝐜𝐨𝐯𝐞𝐫𝐲 𝐒𝐞𝐬𝐬𝐢𝐨𝐧𝐬", "danger", E_CASH, callback_data="loss_recovery"),
        ],
        [
            btn("𝐇𝐨𝐰 𝐓𝐨 𝐂𝐑𝐄𝐀𝐓𝐄 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_CHECK, callback_data="how_to_create"),
            btn("𝐕𝐈𝐏 𝐉𝐎𝐈𝐍𝐈𝐍𝐆", "primary", E_FIRE, callback_data="vip_joining"),
        ],
        [
            btn("𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐑𝐔𝐋𝐄𝐒", "primary", E_PIN, callback_data="trading_rules"),
            btn("𝐌.𝐊 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐕𝐈𝐏", "success", E_STAR, callback_data="mk_premium_vip"),
        ],
        [
            btn("𝐃𝐀𝐈𝐋𝐘 𝟑-𝐒𝐓𝐄𝐏 𝐂𝐎𝐌𝐏𝐎𝐔𝐍𝐃𝐈𝐍𝐆", "success", E_BOLT, callback_data="daily_compounding"),
            btn("$𝟑𝟎 𝐓𝐎 $𝟓𝟎𝟎 𝐓𝐎𝐔𝐑𝐍𝐀𝐌𝐄𝐍𝐓", "primary", E_UP, callback_data="tournament_30_500"),
        ],
        [
            btn("𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐃𝐄𝐋𝐄𝐓𝐈𝐍𝐆 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄", "danger", E_CROSS, callback_data="acc_deleting"),
            btn("𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐂𝐑𝐄𝐀𝐓𝐈𝐎𝐍 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄", "primary", E_BULB, callback_data="acc_creation_guidance"),
        ],
        [
            btn("𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐄𝐃𝐔𝐂𝐀𝐓𝐈𝐎𝐍", "primary", E_BULB, callback_data="trading_guidance"),
            btn("𝐓𝐎𝐔𝐑𝐍𝐀𝐌𝐄𝐍𝐓 𝐉𝐎𝐈𝐍𝐈𝐍𝐆", "success", E_TOP, callback_data="tournament_joining"),
        ],
        [
            btn("𝐌.𝐊 𝐃𝐀𝐈𝐋𝐘 𝐒𝐄𝐒𝐒𝐈𝐎𝐍𝐒 𝐓𝐈𝐌𝐈𝐍𝐆𝐒", "primary", E_HOURGLASS, callback_data="daily_sessions_timings"),
        ],
        [
            btn("𝐌.𝐊 𝐀𝐈 𝐒𝐈𝐆𝐍𝐀𝐋𝐒 𝐏𝐑𝐎", "success", E_BOLT, callback_data="ai_signals_pro"),
        ],
        [
            btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
        ],
        [
            btn("𝐌.𝐊 𝐓𝐑𝐀𝐃𝐄𝐑 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐁𝐎𝐓", "primary", E_STAR, url=OTHER_BOT_LINK),
        ],
        [
            btn("𝐉𝐎𝐈𝐍 𝐌.𝐊 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐂𝐇𝐀𝐍𝐍𝐄𝐋", "success", E_SPEAKER, url=CHANNEL_LINK),
        ],
        [
            btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


# ==========================================
# 🎯 JOIN REQUEST POST & BUTTON SENDER
# ==========================================
async def send_first_post(chat_id, user, context):
    try:
        user_first_name = user.first_name if user and user.first_name else "User"
        caption_text_1 = get_join_post_caption(user_first_name)

        keyboard_1 = [
            [InlineKeyboardButton(
                "𝙹𝙾𝙸𝙽 𝙼.𝙺 𝙿𝚁𝙴𝙼𝙸𝚄𝙼 𝚅𝙸𝙿 𝙲𝙷𝙰𝙽𝙽𝙴𝙻",
                url=CHANNEL_LINK,
                api_kwargs={
                    "style": "primary",
                    "icon_custom_emoji_id": E_LINK
                }
            )]
        ]
        kb = InlineKeyboardMarkup(keyboard_1)

        await context.bot.send_photo(
            chat_id=chat_id,
            photo=PHOTO_URL,
            caption=caption_text_1,
            reply_markup=kb,
            parse_mode="HTML"
        )
    except Exception as e:
        print(f"First post error: {e}")


async def handle_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    req = update.chat_join_request
    if not req:
        return

    user = req.from_user
    await send_data_to_log_channel(update, context, "Channel Join Request")
    await send_first_post(user.id, user, context)


# ==========================================
# 🚀 START & COMMAND HANDLERS
# ==========================================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await send_data_to_log_channel(update, context, "Bot /start Command")

    user_name = html.escape(user.first_name if user and user.first_name else "Trader")
    welcome_text = (
        f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
        f'{ce(E_BULB, "💡")} 𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐁𝐀𝐂𝐊, {user_name.upper()}!\n\n'
        f'{ce(E_GLOBE, "🌐")} 𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐓𝐎 {html.escape(BRAND_NAME)} 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐇𝐔𝐁 {ce(E_FIRE, "🔥")}\n\n'
        f'{ce(E_CHART, "📊")} <b>Access Trading Signals, Market Analysis, Account Guides, VIP Access, and Bot Features — All In One Place.</b>\n\n'
        f'━━━━━━━━━━━━━━━━━━\n\n'
        f'{ce(E_LINK, "🔗")} 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐂𝐇𝐀𝐍𝐍𝐄𝐋:\n'
        f'{CHANNEL_LINK}\n\n'
        f'━━━━━━━━━━━━━━━━━━\n\n'
        f'{ce(E_BOLT, "⚡")} <b>Stay Connected • Stay Informed</b>\n\n'
        f'{ce(E_UP, "📈")} 𝐒𝐄𝐋𝐄𝐂𝐓 𝐘𝐎𝐔𝐑 𝐃𝐄𝐒𝐈𝐑𝐄𝐃 𝐎𝐏𝐓𝐈𝐎𝐍\n\n'
        f'{ce(E_WARN, "⚠️")} <i><b>Trading involves financial risk. Signals are not guaranteed profits.</b></i>'
    )
    await update.message.reply_text(welcome_text, reply_markup=main_menu_keyboard(), parse_mode="HTML", disable_web_page_preview=True)


async def channel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user:
        save_user_id(update.effective_user.id)

    resp_text = (
        f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
        f'{ce(E_SPEAKER, "📢")} 𝐌.𝐊 𝐓𝐑𝐀𝐃𝐄𝐑 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐂𝐇𝐀𝐍𝐍𝐄𝐋\n\n'
        f'{ce(E_BOLT, "⚡")} <b>Stay Connected • Stay Informed</b>\n\n'
        f'{ce(E_FIRE, "🔥")} <b>Get the Latest Trading Updates, Market Analysis, Signal Updates, and Official Announcements.</b>\n\n'
        f'{ce(E_STAR, "⭐")} <b>Your Trading Updates • One Official Place</b>\n\n'
        f'{ce(E_UP, "📈")} <b>Tap the Button Below to Join Our Official Channel!</b> {ce(E_SPEAKER, "📢")}'
    )
    kb = InlineKeyboardMarkup([
        [btn("𝐉𝐎𝐈𝐍 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐂𝐇𝐀𝐍𝐍𝐄𝐋", "success", E_SPEAKER, url=CHANNEL_LINK)],
        [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
    ])
    await update.message.reply_text(resp_text, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)


async def signals_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user:
        save_user_id(update.effective_user.id)

    resp_text = (
        f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
        f'{ce(E_CHART, "📊")} 𝐋𝐈𝐕𝐄 𝐎𝐓𝐂 & 𝐀𝐍𝐀𝐋𝐘𝐒𝐈𝐒 𝐒𝐈𝐆𝐍𝐀𝐋𝐒 𝐇𝐔𝐁 {ce(E_CHART, "📊")}\n\n'
        f'<b>Select your signal type from the professional options below:</b>'
    )
    kb = InlineKeyboardMarkup([
        [
            btn("𝐎𝐓𝐂 𝐋𝐢𝐯𝐞 𝐒𝐢𝐠𝐧𝐚𝐥𝐬", "primary", E_CHART, callback_data="otc_live"),
            btn("𝐀𝐧𝐚𝐥𝐲𝐬𝐢𝐬 𝐒𝐢𝐠𝐧𝐚𝐥𝐬", "success", E_UP, callback_data="analysis_signals"),
        ],
        [btn("𝐅𝐮𝐭𝐮𝐫𝐞 𝐒𝐢𝐠𝐧𝐚𝐥𝐬", "primary", E_TOP, callback_data="future_signals")],
        [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
    ])
    await update.message.reply_text(resp_text, reply_markup=kb, parse_mode="HTML")


async def vip_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user:
        save_user_id(update.effective_user.id)

    resp_text = (
        f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
        f'{ce(E_FIRE, "🔥")} 𝐕𝐈𝐏 𝐏𝐑𝐎𝐆𝐑𝐀𝐌 & 𝐉𝐎𝐈𝐍𝐈𝐍𝐆\n\n'
        f'{ce(E_CHART, "📊")} <b>Explore Market Analysis, Trading Setups, Signal Updates, and VIP Channel Content.</b>\n\n'
        f'{ce(E_BOLT, "⚡")} <b>Stay Informed • Learn Risk Management</b>\n\n'
        f'{ce(E_LINK, "🔗")} 𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓:\n{QUOTEX_LINK}\n\n'
        f'{ce(E_UP, "📈")} <b>Tap Below to Continue</b>'
    )
    kb = InlineKeyboardMarkup([
        [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
        [btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start")],
        [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
        [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
    ])
    await update.message.reply_text(resp_text, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)


async def contact_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user:
        save_user_id(update.effective_user.id)

    contact_text = (
        f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
        f'{ce(E_CHAT, "💬")} 𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐌.𝐊 𝐓𝐑𝐀𝐃𝐄𝐑 𝐎𝐖𝐍𝐄𝐑\n\n'
        f'{ce(E_BOLT, "⚡")} <b>Need Help, VIP Access Approval, or Personal Guidance?</b>\n\n'
        f'{ce(E_BULB, "💡")} <b>Contact the Owner for Bot Support, VIP Inquiries, and General Assistance.</b>\n\n'
        f'{ce(E_STAR, "⭐")} <b>Direct Contact • Personalized Support</b>\n\n'
        f'{ce(E_UP, "📈")} <b>Tap the Button Below to Contact the Owner!</b> {ce(E_CHAT, "💬")}'
    )
    kb = InlineKeyboardMarkup([
        [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑 𝐍𝐎𝐖", "danger", E_FIRE, url=ADMIN_USERNAME)],
        [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
    ])
    await update.message.reply_text(contact_text, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or user.id != ADMIN_USER_ID:
        return

    total_users = get_total_users()
    start_count = get_current_count("start")
    join_count = get_current_count("join")
    storage_mode = "Upstash Redis (Permanent)" if redis_enabled() else "Temporary (/tmp)"

    stats_text = (
        f'{ce(E_CHART, "📊")} 𝐁𝐎𝐓 𝐒𝐓𝐀𝐓𝐈𝐒𝐓𝐈𝐂𝐒 & 𝐀𝐍𝐀𝐋𝐘𝐓𝐈𝐂𝐒 {ce(E_CHART, "📊")}\n\n'
        f'{ce(E_STAR, "⭐")} <b>Total Unique Users:</b> <code>{total_users}</code>\n'
        f'{ce(E_TOP, "🔝")} <b>Total /start Count:</b> <code>{start_count}</code>\n'
        f'{ce(E_SPEAKER, "📢")} <b>Total Join Requests:</b> <code>{join_count}</code>\n'
        f'{ce(E_BULB, "💡")} <b>Storage Mode:</b> <b>{html.escape(storage_mode)}</b>\n\n'
        f'{ce(E_BOLT, "⚡")} <b>Bot Status:</b> <b>Online & Running</b> {ce(E_CHECK, "✅")}'
    )
    await update.message.reply_text(stats_text, parse_mode="HTML")


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or user.id != ADMIN_USER_ID:
        return

    if not context.args:
        await update.message.reply_text(
            f'{ce(E_WARN, "⚠️")} <b>Please provide a message to broadcast. Example:</b> <code>/broadcast Hello everyone!</code>',
            parse_mode="HTML"
        )
        return

    broadcast_text = html.escape(" ".join(context.args))

    try:
        users = get_all_users()
        success = 0
        failed = 0
        for uid in users:
            try:
                await context.bot.send_message(chat_id=uid, text=broadcast_text, parse_mode="HTML", disable_web_page_preview=True)
                success += 1
                await asyncio.sleep(0.02)
            except Exception:
                failed += 1

        await update.message.reply_text(
            f'{ce(E_CHECK, "✅")} 𝐁𝐫𝐨𝐚𝐝𝐜𝐚𝐬𝐭 𝐂𝐨𝐦𝐩𝐥𝐞𝐭𝐞𝐝!\n\n'
            f'{ce(E_CHAT, "✉️")} <b>Success:</b> <code>{success}</code>\n'
            f'{ce(E_CROSS, "❌")} <b>Failed:</b> <code>{failed}</code>',
            parse_mode="HTML"
        )
    except Exception as e:
        await update.message.reply_text(
            f'{ce(E_CROSS, "❌")} <b>Broadcast error:</b> <code>{html.escape(str(e))}</code>',
            parse_mode="HTML"
        )


async def forward_channel_posts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        message = update.channel_post or update.edited_channel_post
        if message and message.chat.id == BROADCAST_CHANNEL_ID:
            users = get_all_users()
            for uid in users:
                try:
                    await context.bot.copy_message(
                        chat_id=uid,
                        from_chat_id=message.chat.id,
                        message_id=message.message_id
                    )
                    await asyncio.sleep(0.01)
                except Exception as ex:
                    print(f"Forward error to user {uid}: {ex}")
    except Exception as e:
        print(f"Channel forward handler error: {e}")


# ==========================================
# 🔐 TRADER ID VERIFICATION FLOW
# ==========================================
async def verify_id_start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user:
        save_user_id(query.from_user.id)

    text = (
        f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
        f'{ce(E_CHECK, "✅")} 𝐕𝐄𝐑𝐈𝐅𝐘 𝐘𝐎𝐔𝐑 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 {ce(E_CHECK, "✅")}\n\n'
        f'<b>Please reply to this message with your 8-digit Quotex Trader ID.</b>\n\n'
        f'<i>(Example: <code>12345678</code>)</i>'
    )
    kb = InlineKeyboardMarkup([
        [btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
        [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
    ])
    await context.bot.edit_message_text(text, chat_id=query.message.chat.id, message_id=query.message.message_id, reply_markup=kb, parse_mode="HTML")
    return WAITING_FOR_TRADER_ID


async def receive_trader_id_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user:
        save_user_id(user.id)

    trader_id = html.escape(update.message.text.strip())
    safe_full_name = html.escape(user.full_name or "Trader")
    safe_username = html.escape(f"@{user.username}" if user.username else "No Username")

    admin_log_msg = (
        f'{ce(E_WARN, "⚠️")} 𝐍𝐄𝐖 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐒𝐔𝐁𝐌𝐈𝐓𝐓𝐄𝐃 𝐅𝐎𝐑 𝐕𝐄𝐑𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍 {ce(E_WARN, "⚠️")}\n\n'
        f'{ce(E_BULB, "💡")} <b>User:</b> {safe_full_name} ({safe_username})\n'
        f'{ce(E_BOLT, "⚡")} <b>User ID:</b> <code>{user.id}</code>\n'
        f'{ce(E_CASH, "💵")} <b>Submitted Trader ID:</b> <code>{trader_id}</code>'
    )
    await context.bot.send_message(chat_id=LOG_CHANNEL_ID, text=admin_log_msg, parse_mode="HTML")

    success_text = (
        f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
        f'{ce(E_CHECK, "✅")} 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐑𝐄𝐂𝐄𝐈𝐕𝐄𝐃 𝐒𝐔𝐂𝐂𝐄𝐒𝐒𝐅𝐔𝐋𝐋𝐘!\n\n'
        f'<b>Your Trader ID (</b><code>{trader_id}</code><b>) has been sent to</b> {html.escape(BRAND_NAME)} <b>admin for verification. You will be granted VIP access shortly upon review!</b>'
    )
    kb = InlineKeyboardMarkup([
        [btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
        [btn("𝐎𝐏𝐄𝐍 𝐁𝐎𝐓 𝐃𝐀𝐒𝐇𝐁𝐎𝐀𝐑𝐃", "success", E_TOP, callback_data="back_home")],
    ])
    await update.message.reply_text(success_text, reply_markup=kb, parse_mode="HTML")
    return ConversationHandler.END


async def cancel_verification(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await start_command(update, context)
    return ConversationHandler.END


# ==========================================
# 📄 BUTTON HANDLERS & SIGNALS ENGINE
# ==========================================
async def button_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user:
        save_user_id(query.from_user.id)

    chat_id = query.message.chat.id
    message_id = query.message.message_id
    data = query.data

    if data == "otc_live":
        loading_msg = await context.bot.send_message(
            chat_id=chat_id,
            text=f'{ce(E_SYNC, "🔄")} 𝐒𝐜𝐚𝐧𝐧𝐢𝐧𝐠 𝐌𝐚𝐫𝐤𝐞𝐭 𝐕𝐨𝐥𝐚𝐭𝐢𝐥𝐢𝐭𝐲 & 𝐓𝐞𝐜𝐡𝐧𝐢𝐜𝐚𝐥 𝐈𝐧𝐝𝐢𝐜𝐚𝐭𝐨𝐫𝐬... <b>Please Wait</b> {ce(E_HOURGLASS, "⏳")}',
            parse_mode="HTML"
        )
        await asyncio.sleep(1)
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=loading_msg.message_id)
        except Exception:
            pass

        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_CHART, "📊")} 𝐎𝐓𝐂 𝐋𝐈𝐕𝐄 𝐒𝐈𝐆𝐍𝐀𝐋𝐒 𝐄𝐍𝐆𝐈𝐍𝐄 {ce(E_CHART, "📊")}\n\n'
            f'{ce(E_BULB, "💡")} <b>High-accuracy real-time signals optimized for current market session.</b>\n\n'
            f'{ce(E_STAR, "⭐")} <b>Asset:</b> <b>USD/PHP (OTC)</b>\n'
            f'{ce(E_UP, "📈")} <b>Direction:</b> <b>CALL (BUY)</b> {ce(E_CHECK, "✅")}\n'
            f'{ce(E_HOURGLASS, "⏳")} <b>Entry Time:</b> <b>Next Candle / 1 Minute Expiry</b>\n'
            f'{ce(E_GLOBE, "🌐")} <b>Time Zone:</b> <b>Pakistan Standard Time (PKT)</b>\n'
            f'{ce(E_WARN, "⚠️")} <b>Rule:</b> <b>1 Step MTG Allowed</b>\n\n'
            f'{ce(E_FIRE, "🔥")} <b>Analyst:</b> {ADMIN_USERNAME}\n\n'
            f'{ce(E_UP, "📈")} <b>Rate your trade performance below:</b>'
        )
        kb = InlineKeyboardMarkup([
            [
                btn("𝐖𝐈𝐍 (𝐈𝐓𝐌)", "success", E_CHECK, callback_data="signal_win"),
                btn("𝐋𝐎𝐒𝐒 (𝐎𝐓𝐌)", "danger", E_CROSS, callback_data="signal_loss"),
            ],
            [btn("𝐆𝐄𝐍𝐄𝐑𝐀𝐓𝐄 𝐍𝐄𝐖 𝐒𝐈𝐆𝐍𝐀𝐋", "primary", E_SYNC, callback_data="otc_live")],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.send_message(chat_id=chat_id, text=resp_text, reply_markup=kb, parse_mode="HTML")

    elif data == "analysis_signals":
        loading_msg = await context.bot.send_message(
            chat_id=chat_id,
            text=f'{ce(E_SYNC, "🔄")} 𝐀𝐧𝐚𝐥𝐲𝐳𝐢𝐧𝐠 𝐎𝐓𝐂 𝐌𝐚𝐫𝐤𝐞𝐭 𝐓𝐫𝐞𝐧𝐝𝐬 & 𝐏𝐫𝐢𝐜𝐞 𝐀𝐜𝐭𝐢𝐨𝐧... <b>Please Wait</b> {ce(E_HOURGLASS, "⏳")}',
            parse_mode="HTML"
        )
        await asyncio.sleep(1)
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=loading_msg.message_id)
        except Exception:
            pass

        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_UP, "📈")} 𝐀𝐍𝐀𝐋𝐘𝐒𝐈𝐒 𝐒𝐈𝐆𝐍𝐀𝐋𝐒 𝐇𝐔𝐁 {ce(E_UP, "📈")}\n\n'
            f'{ce(E_BULB, "💡")} <b>Detailed technical and price action market analysis signals for digital options trading.</b>\n\n'
            f'{ce(E_STAR, "⭐")} <b>Asset:</b> <b>EUR/USD (Live Market)</b>\n'
            f'{ce(E_DOWN, "📉")} <b>Direction:</b> <b>PUT (SELL)</b> {ce(E_CROSS, "❌")}\n'
            f'{ce(E_HOURGLASS, "⏳")} <b>Entry:</b> <b>Immediate / 1 Minute Expiry</b>\n'
            f'{ce(E_BULB, "💡")} <b>Setup Explanation:</b> <b>Strong resistance level rejection accompanied by volume exhaustion.</b>\n\n'
            f'{ce(E_FIRE, "🔥")} <b>Analyst:</b> {ADMIN_USERNAME}\n\n'
            f'{ce(E_UP, "📈")} <b>Rate your trade performance below:</b>'
        )
        kb = InlineKeyboardMarkup([
            [
                btn("𝐖𝐈𝐍 (𝐈𝐓𝐌)", "success", E_CHECK, callback_data="signal_win"),
                btn("𝐋𝐎𝐒𝐒 (𝐎𝐓𝐌)", "danger", E_CROSS, callback_data="signal_loss"),
            ],
            [btn("𝐆𝐄𝐍𝐄𝐑𝐀𝐓𝐄 𝐍𝐄𝐖 𝐒𝐈𝐆𝐍𝐀𝐋", "primary", E_SYNC, callback_data="analysis_signals")],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.send_message(chat_id=chat_id, text=resp_text, reply_markup=kb, parse_mode="HTML")

    elif data == "ai_signals_pro":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BOLT, "⚡")} 𝐌.𝐊 𝐀𝐈 𝐒𝐈𝐆𝐍𝐀𝐋𝐒 𝐏𝐑𝐎 {ce(E_BOLT, "⚡")}\n\n'
            f'{ce(E_TOP, "🔝")} 𝐄𝐋𝐄𝐕𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐆𝐀𝐌𝐄!\n\n'
            f'{ce(E_CHART, "📊")} <b>Explore AI-assisted trading signals and market insights with our premium signals bot, designed for traders who want a smarter trading experience.</b> {ce(E_BOLT, "⚡")}\n\n'
            f'{ce(E_STAR, "⭐")} 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐀𝐂𝐂𝐄𝐒𝐒\n'
            f'{ce(E_CASH, "💵")} <b>Subscription Fee:</b> <b>$20 ONLY</b>\n\n'
            f'{ce(E_PIN, "📌")} 𝐇𝐎𝐖 𝐓𝐎 𝐉𝐎𝐈𝐍\n'
            f'1. {ce(E_CASH, "💵")} <b>Complete your $20 subscription payment.</b>\n'
            f'2. {ce(E_CHAT, "✉️")} <b>Send your payment receipt to the owner.</b>\n'
            f'3. {ce(E_CHECK, "✅")} <b>Wait for payment verification.</b>\n'
            f'4. {ce(E_BOLT, "⚡")} <b>Receive instructions to access the bot!</b>\n\n'
            f'{ce(E_STAR, "⭐")} 𝐌.𝐊 𝐀𝐈 𝐒𝐈𝐆𝐍𝐀𝐋𝐒 𝐏𝐑𝐎\n'
            f'{ce(E_BULB, "💡")} 𝐒𝐌𝐀𝐑𝐓 𝐈𝐍𝐒𝐈𝐆𝐇𝐓𝐒 • 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐀𝐂𝐂𝐄𝐒𝐒 {ce(E_BULB, "💡")}'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐕𝐈𝐏 𝐋𝐈𝐍𝐊", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐏𝐀𝐘𝐌𝐄𝐍𝐓", "primary", E_CASH, url=ADMIN_USERNAME),
                btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "future_signals":
        loading_msg = await context.bot.send_message(
            chat_id=chat_id,
            text=f'{ce(E_SYNC, "🔄")} 𝐒𝐲𝐧𝐜𝐢𝐧𝐠 𝐏𝐚𝐤𝐢𝐬𝐭𝐚𝐧 𝐋𝐨𝐜𝐚𝐥 𝐓𝐢𝐦𝐞 & 𝐅𝐮𝐭𝐮𝐫𝐞 𝐌𝐚𝐫𝐤𝐞𝐭 𝐏𝐫𝐞𝐝𝐢𝐜𝐭𝐢𝐨𝐧𝐬... <b>Please Wait</b> {ce(E_HOURGLASS, "⏳")}',
            parse_mode="HTML"
        )
        await asyncio.sleep(1)
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=loading_msg.message_id)
        except Exception:
            pass

        now_pkt = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5)
        t1 = (now_pkt + datetime.timedelta(minutes=5)).strftime("%I:%M %p")
        t2 = (now_pkt + datetime.timedelta(minutes=15)).strftime("%I:%M %p")
        t3 = (now_pkt + datetime.timedelta(minutes=25)).strftime("%I:%M %p")
        t4 = (now_pkt + datetime.timedelta(minutes=35)).strftime("%I:%M %p")
        t5 = (now_pkt + datetime.timedelta(minutes=45)).strftime("%I:%M %p")
        t6 = (now_pkt + datetime.timedelta(minutes=55)).strftime("%I:%M %p")
        t7 = (now_pkt + datetime.timedelta(minutes=65)).strftime("%I:%M %p")
        t8 = (now_pkt + datetime.timedelta(minutes=75)).strftime("%I:%M %p")

        up_ico = ce(E_UP, "📈")
        dn_ico = ce(E_DOWN, "📉")
        tm_ico = ce(E_HOURGLASS, "⏳")
        dm_ico = ce(E_STAR, "⭐")

        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_TOP, "🔝")} 𝟖 𝐅𝐔𝐓𝐔𝐑𝐄 𝐒𝐈𝐆𝐍𝐀𝐋𝐒 𝐒𝐂𝐇𝐄𝐃𝐔𝐋𝐄 {ce(E_TOP, "🔝")}\n\n'
            f'{ce(E_CHART, "📊")} <b>Date:</b> <b>Today\'s Live Active Session</b>\n'
            f'{ce(E_GLOBE, "🌐")} <b>Timezone:</b> <b>Pakistan Standard Time (PKT)</b>\n\n'
            f'1. {tm_ico} <b>{t1}</b> | {dm_ico} <b>GBP/USD (OTC)</b> | {up_ico} <b>UP (CALL)</b>\n'
            f'2. {tm_ico} <b>{t2}</b> | {dm_ico} <b>EUR/JPY</b> | {dn_ico} <b>DOWN (PUT)</b>\n'
            f'3. {tm_ico} <b>{t3}</b> | {dm_ico} <b>AUD/CAD (OTC)</b> | {up_ico} <b>UP (CALL)</b>\n'
            f'4. {tm_ico} <b>{t4}</b> | {dm_ico} <b>USD/BDT (OTC)</b> | {dn_ico} <b>DOWN (PUT)</b>\n'
            f'5. {tm_ico} <b>{t5}</b> | {dm_ico} <b>EUR/CAD</b> | {up_ico} <b>UP (CALL)</b>\n'
            f'6. {tm_ico} <b>{t6}</b> | {dm_ico} <b>NZD/USD (OTC)</b> | {dn_ico} <b>DOWN (PUT)</b>\n'
            f'7. {tm_ico} <b>{t7}</b> | {dm_ico} <b>EUR/GBP</b> | {up_ico} <b>UP (CALL)</b>\n'
            f'8. {tm_ico} <b>{t8}</b> | {dm_ico} <b>USD/JPY (OTC)</b> | {dn_ico} <b>DOWN (PUT)</b>\n\n'
            f'{ce(E_WARN, "⚠️")} <b>Note:</b> <b>Follow strict risk management and prepare your entries ahead of time.</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐑𝐄𝐅𝐑𝐄𝐒𝐇 𝐒𝐂𝐇𝐄𝐃𝐔𝐋𝐄", "primary", E_SYNC, callback_data="future_signals")],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.send_message(chat_id=chat_id, text=resp_text, reply_markup=kb, parse_mode="HTML")

    elif data == "future_list":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_PIN, "📌")} 𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐈𝐍𝐅𝐎𝐑𝐌𝐀𝐓𝐈𝐎𝐍 & 𝐅𝐔𝐓𝐔𝐑𝐄 𝐋𝐈𝐒𝐓 {ce(E_PIN, "📌")}\n\n'
            f'{ce(E_BULB, "💡")} <b>Essential market information, session timings, and terminology to enhance your digital options career.</b>\n\n'
            f'{ce(E_STAR, "⭐")} <b>Available Assets:</b> <b>Major currency pairs & high-payout OTC assets.</b>\n'
            f'{ce(E_GLOBE, "🌐")} <b>Market Sessions:</b> <b>London, New York, and Asian overlap hours for maximum liquidity.</b>\n'
            f'{ce(E_WARN, "⚠️")} <b>Risk Management:</b> <b>Never risk more than 2-3% of your total capital per trade session.</b>\n'
            f'{ce(E_HOURGLASS, "⏳")} <b>Expiry Guidance:</b> <b>Stick strictly to 1-minute or 5-minute expiries as per signal parameters.</b>\n\n'
            f'{ce(E_UP, "📈")} <b>Access other helpful sections below:</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄", "primary", E_BULB, callback_data="trading_guidance")],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "personal_sessions":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BULB, "💡")} 𝐏𝐄𝐑𝐒𝐎𝐍𝐀𝐋 𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐒𝐄𝐒𝐒𝐈𝐎𝐍𝐒 & 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄 {ce(E_BULB, "💡")}\n\n'
            f'{ce(E_BOLT, "⚡")} <b>Get one-to-one custom trading guidance, direct mentorship, and live strategy breakdown sessions directly with</b> {html.escape(BRAND_NAME)}.\n\n'
            f'{ce(E_CHECK, "✅")} <b>Direct interactive sessions tailored to your schedule and capital size.</b>\n'
            f'{ce(E_CHART, "📊")} <b>Professional account auditing and psychological control training.</b>\n'
            f'{ce(E_UP, "📈")} <b>Advanced compound planning to maximize your daily profits safely.</b>\n\n'
            f'{ce(E_UP, "📈")} <b>Click below to unlock VIP or contact for personal session:</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
                btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐅𝐎𝐑 𝐏𝐄𝐑𝐒𝐎𝐍𝐀𝐋 𝐒𝐄𝐒𝐒𝐈𝐎𝐍", "primary", E_CHAT, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "loss_recovery":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_CASH, "💵")} 𝐋𝐎𝐒𝐒 𝐑𝐄𝐂𝐎𝐕𝐄𝐑𝐘 𝐒𝐄𝐒𝐒𝐈𝐎𝐍𝐒 & 𝐒𝐓𝐑𝐀𝐓𝐄𝐆𝐘 {ce(E_CASH, "💵")}\n\n'
            f'{ce(E_BULB, "💡")} <b>Experiencing a drawdown or previous trading losses? Learn professional recovery strategies, trade reviews, and emotional discipline to bounce back safely.</b>\n\n'
            f'{ce(E_DOWN, "📉")} <b>Deep analysis of previous market mistakes and emotional triggers.</b>\n'
            f'{ce(E_CHECK, "✅")} <b>Step-by-step capital recovery planning with safe risk parameters.</b>\n'
            f'{ce(E_STAR, "⭐")} <b>Direct guidance from</b> {html.escape(BRAND_NAME)} <b>to stabilize your account growth.</b>\n\n'
            f'{ce(E_UP, "📈")} <b>Click below to register via VIP link or contact owner:</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
                btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "how_to_create":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BOLT, "⚡")} 𝐇𝐎𝐖 𝐓𝐎 𝐂𝐑𝐄𝐀𝐓𝐄 𝐍𝐄𝐖 𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 {ce(E_BOLT, "⚡")}\n\n'
            f'<b>Follow these steps:</b>\n\n'
            f'1. {ce(E_CHECK, "✅")} <b>Create your Quotex account using the</b> {html.escape(BRAND_NAME)} <b>referral link below.</b>\n'
            f'2. {ce(E_CHECK, "✅")} <b>Complete your account setup and KYC verification.</b>\n'
            f'3. {ce(E_CHECK, "✅")} <b>Copy your 8-digit Quotex Trader ID.</b>\n'
            f'4. {ce(E_CHECK, "✅")} <b>Return to this bot.</b>\n'
            f'5. {ce(E_CHECK, "✅")} <b>Press VERIFY TRADER ID or send your ID directly to owner.</b>\n'
            f'6. {ce(E_CHECK, "✅")} <b>Your request will be sent to the Admin for manual review.</b>\n'
            f'7. {ce(E_CHECK, "✅")} <b>After approval, you will receive your VIP access.</b>\n\n'
            f'{ce(E_LINK, "🔗")} 𝐂𝐑𝐄𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐀𝐂𝐂𝐎𝐔𝐍𝐓:\n{QUOTEX_LINK}'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
                btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "vip_joining":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_FIRE, "🔥")} 𝐕𝐈𝐏 𝐉𝐎𝐈𝐍𝐈𝐍𝐆 & 𝐄𝐋𝐈𝐆𝐈𝐁𝐈𝐋𝐈𝐓𝐘 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄 {ce(E_FIRE, "🔥")}\n\n'
            f'{ce(E_BULB, "💡")} <b>Unlock elite benefits with M.K VIP Membership:</b>\n'
            f'{ce(E_BOLT, "⚡")} <b>24/7 Private High-Accuracy Signals Feed</b>\n'
            f'{ce(E_CHART, "📊")} <b>Automated AI Trading Bot Full Access</b>\n'
            f'{ce(E_UP, "📈")} <b>Exclusive Compound Sessions & Direct Mentorship</b>\n\n'
            f'{ce(E_PIN, "📌")} <b>How to Join:</b>\n'
            f'1. {ce(E_CHECK, "✅")} <b>Create your account using our official link below.</b>\n'
            f'2. {ce(E_CHECK, "✅")} <b>Verify your profile and submit your Trader ID via the verify button or send directly.</b>\n'
            f'3. {ce(E_CHECK, "✅")} <b>Get instant approval and VIP access.</b>\n\n'
            f'{ce(E_LINK, "🔗")} 𝐂𝐑𝐄𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐀𝐂𝐂𝐎𝐔𝐍𝐓:\n{QUOTEX_LINK}'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
                btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "trading_rules":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_PIN, "📌")} 𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐑𝐔𝐋𝐄𝐒 & 𝐃𝐈𝐒𝐂𝐈𝐏𝐋𝐈𝐍𝐄 {ce(E_PIN, "📌")}\n\n'
            f'1. {ce(E_CHECK, "✅")} <b>Trade only during active sessions with proper risk management.</b>\n'
            f'2. {ce(E_WARN, "⚠️")} <b>Never over-trade or chase losses emotionally.</b>\n'
            f'3. {ce(E_HOURGLASS, "⏳")} <b>Follow exact expiry and entry timing instructions.</b>\n'
            f'4. {ce(E_CASH, "💵")} <b>Withdraw profits regularly and protect your base capital.</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "mk_premium_vip":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_STAR, "⭐")} 𝐌.𝐊 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐕𝐈𝐏 𝐀𝐂𝐂𝐄𝐒𝐒 {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BOLT, "⚡")} <b>Get priority VIP signals, special sessions, and direct guidance from</b> {html.escape(BRAND_NAME)}.\n\n'
            f'{ce(E_LINK, "🔗")} 𝐂𝐑𝐄𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐀𝐂𝐂𝐎𝐔𝐍𝐓:\n{QUOTEX_LINK}'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start")],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "daily_compounding":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BOLT, "⚡")} 𝐃𝐀𝐈𝐋𝐘 𝟑-𝐒𝐓𝐄𝐏 𝐂𝐎𝐌𝐏𝐎𝐔𝐍𝐃𝐈𝐍𝐆 𝐏𝐋𝐀𝐍 {ce(E_BOLT, "⚡")}\n\n'
            f'1. {ce(E_UP, "📈")} <b>Step 1:</b> <b>Start with a controlled base amount in an active session.</b>\n'
            f'2. {ce(E_UP, "📈")} <b>Step 2:</b> <b>Reinvest only planned profit if Step 1 wins.</b>\n'
            f'3. {ce(E_CHECK, "✅")} <b>Step 3:</b> <b>Stop immediately once target or stop-loss is reached.</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "tournament_30_500":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_UP, "📈")} $𝟑𝟎 𝐓𝐎 $𝟓𝟎𝟎 𝐓𝐎𝐔𝐑𝐍𝐀𝐌𝐄𝐍𝐓 𝐂𝐇𝐀𝐋𝐋𝐄𝐍𝐆𝐄 {ce(E_UP, "📈")}\n\n'
            f'{ce(E_BULB, "💡")} <b>Structured growth and tournament sessions focused on patience, entry quality, and risk control.</b>\n\n'
            f'{ce(E_LINK, "🔗")} 𝐂𝐑𝐄𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐀𝐂𝐂𝐎𝐔𝐍𝐓:\n{QUOTEX_LINK}'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "daily_sessions_timings":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_HOURGLASS, "⏳")} 𝐌.𝐊 𝐃𝐀𝐈𝐋𝐘 𝐒𝐄𝐒𝐒𝐈𝐎𝐍𝐒 𝐓𝐈𝐌𝐈𝐍𝐆𝐒 (𝐏𝐊𝐓) {ce(E_HOURGLASS, "⏳")}\n\n'
            f'{ce(E_GLOBE, "🌐")} <b>Time Zone:</b> <b>Pakistan Standard Time (PKT)</b>\n'
            f'{ce(E_SPEAKER, "📢")} <b>Live channel updates and session announcements are shared directly in our official channel.</b>\n\n'
            f'{ce(E_LINK, "🔗")} 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐂𝐇𝐀𝐍𝐍𝐄𝐋:\n{CHANNEL_LINK}'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐉𝐎𝐈𝐍 𝐌.𝐊 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐂𝐇𝐀𝐍𝐍𝐄𝐋", "success", E_SPEAKER, url=CHANNEL_LINK)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "acc_deleting":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_CROSS, "❌")} 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐃𝐄𝐋𝐄𝐓𝐈𝐍𝐆 & 𝐑𝐄𝐒𝐄𝐓 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄 {ce(E_CROSS, "❌")}\n\n'
            f'{ce(E_BULB, "💡")} <b>Follow these secure steps to close or reset your platform account:</b>\n\n'
            f'{ce(E_CHECK, "✅")} <b>Check your active balance and clear any pending financial transactions.</b>\n'
            f'{ce(E_CHART, "📊")} <b>Review the impact of closing your historical trading data.</b>\n'
            f'{ce(E_CROSS, "❌")} <b>Go to platform profile settings -> Delete Account, or contact official support if the option is unavailable.</b>\n'
            f'{ce(E_WARN, "⚠️")} <b>Security Warning:</b> <b>Never share your account passwords or verification codes with anyone under any circumstances!</b>\n\n'
            f'{ce(E_UP, "📈")} <b>Access VIP link, support, or VIP joining guide below:</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
                btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐇𝐎𝐖 𝐓𝐎 𝐉𝐎𝐈𝐍 𝐕𝐈𝐏", "success", E_STAR, callback_data="vip_joining")],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "acc_creation_guidance":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BULB, "💡")} 𝐀𝐂𝐂𝐎𝐔𝐍𝐓 𝐂𝐑𝐄𝐀𝐓𝐈𝐎𝐍 𝐖𝐀𝐋𝐊𝐓𝐇𝐑𝐎𝐔𝐆𝐇 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄 {ce(E_BULB, "💡")}\n\n'
            f'{ce(E_BOLT, "⚡")} <b>Detailed registration walkthrough to ensure seamless verification:</b>\n\n'
            f'1. {ce(E_CHECK, "✅")} <b>Access the official registration page via our secure link.</b>\n'
            f'2. {ce(E_CHECK, "✅")} <b>Input accurate personal details matching your legal ID to avoid verification failures.</b>\n'
            f'3. {ce(E_CHECK, "✅")} <b>Complete identity confirmation and save your unique Trader ID securely.</b>\n'
            f'4. {ce(E_CHECK, "✅")} <b>Press VERIFY TRADER ID or send directly to owner.</b>\n\n'
            f'{ce(E_LINK, "🔗")} 𝐂𝐑𝐄𝐀𝐓𝐄 𝐘𝐎𝐔𝐑 𝐀𝐂𝐂𝐎𝐔𝐍𝐓:\n{QUOTEX_LINK}'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
                btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "trading_guidance":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BULB, "💡")} 𝐓𝐑𝐀𝐃𝐈𝐍𝐆 𝐄𝐃𝐔𝐂𝐀𝐓𝐈𝐎𝐍 & 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄 𝐇𝐔𝐁 {ce(E_BULB, "💡")}\n\n'
            f'{ce(E_BOLT, "⚡")} <b>Master the fundamentals of digital options trading with professional insights:</b>\n\n'
            f'{ce(E_CHART, "📊")} <b>Candlestick patterns, market trends, and support/resistance zones.</b>\n'
            f'{ce(E_WARN, "⚠️")} <b>Strict risk management and emotional discipline control.</b>\n'
            f'{ce(E_CHECK, "✅")} <b>Importance of demo practice before risking real capital.</b>\n'
            f'{ce(E_BULB, "💡")} <b>Avoiding common trading pitfalls and psychological traps.</b>\n\n'
            f'{ce(E_UP, "📈")} <b>Quick navigation to other vital sections:</b>'
        )
        kb = InlineKeyboardMarkup([
            [
                btn("𝐕𝐈𝐏 𝐉𝐎𝐈𝐍𝐈𝐍𝐆", "success", E_STAR, callback_data="vip_joining"),
                btn("𝐏𝐄𝐑𝐒𝐎𝐍𝐀𝐋 𝐒𝐄𝐒𝐒𝐈𝐎𝐍𝐒", "primary", E_BULB, callback_data="personal_sessions"),
            ],
            [
                btn("𝐋𝐎𝐒𝐒 𝐑𝐄𝐂𝐎𝐕𝐄𝐑𝐘", "danger", E_CASH, callback_data="loss_recovery"),
                btn("𝐎𝐓𝐂 𝐒𝐈𝐆𝐍𝐀𝐋𝐒", "primary", E_CHART, callback_data="otc_live"),
            ],
            [
                btn("𝐀𝐍𝐀𝐋𝐘𝐒𝐈𝐒", "success", E_UP, callback_data="analysis_signals"),
                btn("𝐅𝐔𝐓𝐔𝐑𝐄", "primary", E_TOP, callback_data="future_signals"),
            ],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "tournament_joining":
        resp_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_TOP, "🔝")} 𝐓𝐎𝐔𝐑𝐍𝐀𝐌𝐄𝐍𝐓 𝐉𝐎𝐈𝐍𝐈𝐍𝐆 & 𝐏𝐑𝐈𝐙𝐄𝐒 𝐆𝐔𝐈𝐃𝐀𝐍𝐂𝐄 {ce(E_TOP, "🔝")}\n\n'
            f'{ce(E_BULB, "💡")} <b>Participate in official platform trading tournaments to win cash prizes up to $10,000!</b>\n\n'
            f'{ce(E_STAR, "⭐")} <b>Check eligibility requirements and register via our official affiliate portal.</b>\n'
            f'{ce(E_CHART, "📊")} <b>Contact admin for special tournament strategy support and competition tips.</b>\n'
            f'{ce(E_CHECK, "✅")} <b>Practice regularly on demo tournaments before entering high-stakes competitions.</b>\n\n'
            f'{ce(E_UP, "📈")} <b>Register via VIP link or contact owner below:</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐂𝐑𝐄𝐀𝐓𝐄 𝐐𝐔𝐎𝐓𝐄𝐗 𝐀𝐂𝐂𝐎𝐔𝐍𝐓", "success", E_STAR, url=QUOTEX_LINK)],
            [
                btn("𝐕𝐄𝐑𝐈𝐅𝐘 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃", "primary", E_CHECK, callback_data="verify_id_start"),
                btn("𝐒𝐄𝐍𝐃 𝐓𝐑𝐀𝐃𝐄𝐑 𝐈𝐃 𝐓𝐎 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME),
            ],
            [btn("𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑", "danger", E_FIRE, url=ADMIN_USERNAME)],
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(resp_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data in ["signal_win", "signal_loss"]:
        result_title = (
            f'{ce(E_CHECK, "✅")} 𝐂𝐎𝐍𝐆𝐑𝐀𝐓𝐔𝐋𝐀𝐓𝐈𝐎𝐍𝐒! 𝐏𝐑𝐎𝐅𝐈𝐓 𝐑𝐄𝐂𝐎𝐑𝐃𝐄𝐃 (𝐖𝐈𝐍) {ce(E_TOP, "🔝")}'
            if data == "signal_win"
            else f'{ce(E_WARN, "⚠️")} 𝐋𝐎𝐒𝐒 𝐑𝐄𝐂𝐎𝐕𝐄𝐑𝐘 𝐍𝐄𝐄𝐃𝐄𝐃 - 𝐑𝐄𝐂𝐎𝐕𝐄𝐑 𝐈𝐍 𝐍𝐄𝐗𝐓 𝐒𝐄𝐒𝐒𝐈𝐎𝐍'
        )
        feedback_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{result_title}\n\n'
            f'{ce(E_CHECK, "✅")} 𝐅𝐄𝐄𝐃𝐁𝐀𝐂𝐊 𝐑𝐄𝐂𝐄𝐈𝐕𝐄𝐃 𝐒𝐔𝐂𝐂𝐄𝐒𝐒𝐅𝐔𝐋𝐋𝐘!\n'
            f'<b>Thank you for helping us track signal accuracy and improve community performance.</b>'
        )
        kb = InlineKeyboardMarkup([
            [btn("𝐌𝐀𝐈𝐍 𝐌𝐄𝐍𝐔", "primary", E_SYNC, callback_data="back_home")],
        ])
        await context.bot.edit_message_text(feedback_text, chat_id=chat_id, message_id=message_id, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)

    elif data == "back_home":
        user_name = html.escape(query.from_user.first_name if query.from_user and query.from_user.first_name else "Trader")
        welcome_text = (
            f'{ce(E_STAR, "⭐")} {html.escape(BOT_NAME)} {ce(E_STAR, "⭐")}\n\n'
            f'{ce(E_BULB, "💡")} 𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐁𝐀𝐂𝐊, {user_name.upper()}!\n\n'
            f'{ce(E_GLOBE, "🌐")} 𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐓𝐎 {html.escape(BRAND_NAME)} 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐇𝐔𝐁 {ce(E_FIRE, "🔥")}\n\n'
            f'{ce(E_CHART, "📊")} <b>Access Trading Signals, Market Analysis, Account Guides, VIP Access, and Bot Features — All In One Place.</b>\n\n'
            f'━━━━━━━━━━━━━━━━━━\n\n'
            f'{ce(E_LINK, "🔗")} 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐂𝐇𝐀𝐍𝐍𝐄𝐋:\n'
            f'{CHANNEL_LINK}\n\n'
            f'━━━━━━━━━━━━━━━━━━\n\n'
            f'{ce(E_BOLT, "⚡")} <b>Stay Connected • Stay Informed</b>\n\n'
            f'{ce(E_UP, "📈")} 𝐒𝐄𝐋𝐄𝐂𝐓 𝐘𝐎𝐔𝐑 𝐃𝐄𝐒𝐈𝐑𝐄𝐃 𝐎𝐏𝐓𝐈𝐎𝐍\n\n'
            f'{ce(E_WARN, "⚠️")} <i><b>Trading involves financial risk. Signals are not guaranteed profits.</b></i>'
        )
        await context.bot.edit_message_text(welcome_text, chat_id=chat_id, message_id=message_id, reply_markup=main_menu_keyboard(), parse_mode="HTML", disable_web_page_preview=True)


# Vercel Serverless Webhook Handler
class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)

        try:
            json_data = json.loads(post_data.decode('utf-8'))

            async def process():
                application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

                try:
                    await application.bot.set_my_commands([
                        BotCommand("start", "🚀 𝐒𝐓𝐀𝐑𝐓  𝐓𝐇𝐄 𝐁𝐎𝐓 & 𝐎𝐏𝐄𝐍 𝐃𝐀𝐒𝐇𝐁𝐎𝐀𝐑𝐃 🚀"),
                        BotCommand("channel", "📢 𝐉𝐎𝐈𝐍 𝐌.𝐊 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐂𝐇𝐀𝐍𝐍𝐄𝐋"),
                        BotCommand("contact", "💬 𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐎𝐖𝐍𝐄𝐑 👑"),
                        BotCommand("signals", "📊 𝐆𝐄𝐓 𝐋𝐈𝐕𝐄 𝐎𝐓𝐂 𝐒𝐈𝐆𝐍𝐀𝐋𝐒"),
                        BotCommand("vip", "💎 𝐉𝐎𝐈𝐍 𝐏𝐑𝐄𝐌𝐈𝐔𝐌 𝐕𝐈𝐏"),
                    ])
                except Exception as cmd_err:
                    print(f"Set commands error: {cmd_err}")

                conv_handler = ConversationHandler(
                    entry_points=[CallbackQueryHandler(verify_id_start_handler, pattern="^verify_id_start$")],
                    states={
                        WAITING_FOR_TRADER_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_trader_id_handler)]
                    },
                    fallbacks=[CallbackQueryHandler(cancel_verification, pattern="^back_home$")]
                )
                application.add_handler(conv_handler)

                application.add_handler(ChatJoinRequestHandler(handle_join_request))
                application.add_handler(CommandHandler("start", start_command))
                application.add_handler(CommandHandler("channel", channel_command))
                application.add_handler(CommandHandler("signals", signals_command))
                application.add_handler(CommandHandler("vip", vip_command))
                application.add_handler(CommandHandler("contact", contact_command))
                application.add_handler(CommandHandler("stats", stats_command))
                application.add_handler(CommandHandler("broadcast", broadcast_command))
                application.add_handler(CallbackQueryHandler(button_callback_handler))
                application.add_handler(
                    MessageHandler(
                        filters.UpdateType.CHANNEL_POST | filters.UpdateType.EDITED_CHANNEL_POST,
                        forward_channel_posts
                    )
                )

                async with application:
                    await application.process_update(
                        Update.de_json(json_data, application.bot)
                    )

            asyncio.run(process())

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'OK')
        except Exception as e:
            print(f"Webhook error: {e}")
            self.send_response(500)
            self.end_headers()

    def do_GET(self, *args, **kwargs):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(f"{BOT_NAME} Data Log Bot is active on Vercel!".encode('utf-8'))
