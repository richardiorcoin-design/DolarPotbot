import telegram
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler
import datetime
import pytz
import asyncio 

# --- 1. CONFIGURATION AND CONSTANTS ---
# 🚨 USER-PROVIDED TELEGRAM BOT TOKEN 🚨
BOT_TOKEN = "8567419812:AAEA06CZ1VJyqFuMgbh9hM2qPYWxsZEXoUY"

# 🚨 USER-PROVIDED TON WALLET ADDRESS 🚨
TON_WALLET_ADDRESS = "UQDo1VlU9TsqUNdp7TR82NtnZHGBBSvrlVFcVqX7RGCgl94b"

# Reward Pool Settings
ENTRY_FEE_USD = 1.0  # $1

# EVENT SCHEDULING (Monday 12:00 PM to Saturday 12:00 PM, PT)
EVENT_START_DAY = 0 # Monday
EVENT_START_TIME = datetime.time(12, 0, 0)
EVENT_END_DAY = 5 # Saturday
EVENT_END_TIME = datetime.time(12, 0, 0)

# Timezone (America/Los_Angeles - California Time)
TARGET_TIMEZONE = pytz.timezone('America/Los_Angeles') 

# Global variables (Simplified, as detection is manual now)
# Not: Bu değerler (ödül havuzu ve katılımcı sayısı) bot yeniden başlatıldığında sıfırlanır.
# Sürekli bir kayıt için bir veritabanı (DB) kullanman ŞİDDETLE önerilir.
reward_pool_usd = 0.0
participant_count = 0
event_in_progress = False # True only between Monday 12:00 and Saturday 12:00

# --- 2. KEYBOARD SETUP ---

main_keyboard = [
    [
        InlineKeyboardButton("🚀 Deposit $1 & Join Draw 💸", callback_data='join_pool_cmd'),
    ],
    [
        InlineKeyboardButton("💰 Current Pool Status", callback_data='pool_status_cmd'),
        InlineKeyboardButton("📜 Rules & Guide", callback_data='rules_guide_cmd'),
    ]
]
main_reply_markup = InlineKeyboardMarkup(main_keyboard)

# --- 3. HELPER FUNCTIONS ---

def get_day_name(day_index):
    """Translates the weekday number (0-6) into English names."""
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return days[day_index]

def get_next_event_datetime(start=True):
    """Calculates the next start or end time."""
    target_day = EVENT_START_DAY if start else EVENT_END_DAY
    target_time = EVENT_START_TIME if start else EVENT_END_TIME
    
    now_utc = datetime.datetime.now(pytz.utc)
    now_target = now_utc.astimezone(TARGET_TIMEZONE)
    
    days_until_event = (target_day - now_target.weekday() + 7) % 7
    next_event_date = now_target.date() + datetime.timedelta(days=days_until_event)
    
    next_event_datetime = TARGET_TIMEZONE.localize(
        datetime.datetime.combine(next_event_date, target_time)
    )

    if next_event_datetime < now_target:
        next_event_datetime += datetime.timedelta(days=7)
    
    return next_event_datetime

def format_countdown():
    """Formats the time remaining until the draw ends."""
    now_target = datetime.datetime.now(TARGET_TIMEZONE)
    end_datetime = get_next_event_datetime(start=False)
    time_difference = end_datetime - now_target
    
    # Check if we are past the end time, if so, calculate countdown to the next START time
    if time_difference.total_seconds() < 0:
        next_start_datetime = get_next_event_datetime(start=True)
        time_to_start = next_start_datetime - now_target
        
        hours, remainder = divmod(time_to_start.seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        
        return f"⌛ **Draw is currently closed.** Next round starts in:\n**{time_to_start.days} days, {hours:02}:{minutes:02}:{seconds:02}**"

    hours, remainder = divmod(time_difference.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    # Return the formatted countdown string
    return f"⏳ **Draw Ends In:**\n**{time_difference.days} days, {hours:02}:{minutes:02}:{seconds:02}**"


# --- 4. BOT COMMAND HANDLERS ---

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Greets the user and shows the main keyboard and countdown."""
    
    guide_text = (
        "👑 **Welcome to DollarPot: The $1 Community Reward Engine!** 🚀\n\n"
        "The purpose of this bot is to create a weekly, thrilling **Community-Driven Jackpot**. "
        "It's a decentralized draw where **the community rewards itself** with a massive pool built "
        "from small, $1 contributions. Don't miss out on the chance to win it all!\n\n"
        f"{format_countdown()}\n\n"
        "👇 **Choose an action below to join the excitement!**"
    )
    
    target = update.message if update.message else update.callback_query.message
    await target.reply_text(guide_text, reply_markup=main_reply_markup, parse_mode=telegram.constants.ParseMode.MARKDOWN)


async def show_rules_and_guide(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Shows rules and the legal disclaimer."""
    query = update.callback_query
    await query.answer()

    rules_text = (
        "📜 **RULES & LEGAL DISCLAIMER** ⚠️\n\n"
        "**1. The Weekly Cycle 🔄 (Pacific Time):**\n"
        f"   - **Start:** Every **{get_day_name(EVENT_START_DAY)} at {EVENT_START_TIME.strftime('%H:%M')} PT**.\n"
        f"   - **End/Draw:** Every **{get_day_name(EVENT_END_DAY)} at {EVENT_END_TIME.strftime('%H:%M')} PT**.\n"
        f"   - The pool resets weekly. The administrator performs the draw and prize distribution manually.\n\n"
        "**2. Entry Requirements 💸 (CRITICAL):**\n"
        f"   - Entry Fee: **${ENTRY_FEE_USD}** equivalent in TON.\n"
        f"   - **ATTENTION:** You **MUST** transfer *EXACTLY* **$1 TON equivalent**. Transfers slightly less or significantly more **WILL NOT BE ACCEPTED** and may not count towards the draw.\n"
        f"   - Use only a **TON Keeper** or a non-exchange TON wallet.\n\n"
        "⚠️ **LEGAL DISCLAIMER (CRITICAL)** ⚠️\n"
        "This bot is for entertainment purposes only. **The bot and its developers accept no legal or financial responsibility for the collected funds or their distribution.** All participation is at the **user's own risk**. By joining, you fully accept these terms."
    )
    await query.message.reply_text(rules_text, reply_markup=main_reply_markup, parse_mode=telegram.constants.ParseMode.MARKDOWN)


async def show_pool_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Shows the current reward pool and countdown."""
    query = update.callback_query
    await query.answer()
    
    now_target = datetime.datetime.now(TARGET_TIMEZONE)
    
    await query.message.reply_text(
        f"💰 **THE POOL IS GROWING!** 🚀\n\n"
        f"💵 Total Estimated Pool: **${reward_pool_usd:.2f} USD**\n"
        f"👤 Total Participants: **{participant_count} wallets**\n\n"
        f"{format_countdown()}",
        reply_markup=main_reply_markup,
        parse_mode=telegram.constants.ParseMode.MARKDOWN
    )

async def show_join_details(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Shows entry details and the wallet address."""
    query = update.callback_query
    await query.answer()
    
    try:
        # 🚨 ATTENTION: Fetch the actual current TON price here
        ton_current_price_usd = 2.50 # Example: 1 TON = $2.50
        ton_required = ENTRY_FEE_USD / ton_current_price_usd
    except ZeroDivisionError:
        await query.message.reply_text("❌ Error: Could not determine TON price. Please try again later.")
        return

    await query.message.reply_text(
        f"💸 **DEPOSIT & JOIN THE DRAW** 💸\n\n"
        f"1. **REQUIRED AMOUNT (CRITICAL):** Send **EXACTLY {ton_required:.4f} TON** ($1 equivalent). (Rate: 1 TON = ${ton_current_price_usd:.2f})\n"
        f"2. **DESTINATION WALLET (TON Keeper):**\n"
        f"   `{TON_WALLET_ADDRESS}`\n\n"
        f"🚨 **WARNING:** Send from a **TON Keeper** or personal wallet only. If the amount is not exactly $1 equivalent, it **may be rejected**!",
        reply_markup=main_reply_markup,
        parse_mode=telegram.constants.ParseMode.MARKDOWN
    )

# --- 5. EVENT LOOP (THE BOT'S CLOCK) ---

async def event_loop(context: ContextTypes.DEFAULT_TYPE):
    """Monitors time and controls the event status for announcements."""
    global event_in_progress
    
    now_target = datetime.datetime.now(TARGET_TIMEZONE)
    
    # Check 1: Should the event START? (Monday 12:00 PT)
    if now_target.weekday() == EVENT_START_DAY and now_target.time().hour == EVENT_START_TIME.hour and now_target.time().minute == EVENT_START_TIME.minute and not event_in_progress:
        
        event_in_progress = True
        
        await context.bot.send_message(
            chat_id="YOUR_ANNOUNCEMENT_CHANNEL_ID_HERE", 
            text=f"📢 **THE WEEKLY DRAW IS NOW OPEN!** 🚀\n\n"
                 f"The time is now {EVENT_START_TIME.strftime('%H:%M')} PT. Start depositing your $1 TON entries! "
                 f"The draw closes on {get_day_name(EVENT_END_DAY)} at {EVENT_END_TIME.strftime('%H:%M')} PT.",
            parse_mode=telegram.constants.ParseMode.MARKDOWN
        )

    # Check 2: Should the event END/Announce Manual Draw? (Saturday 12:00 PT)
    if now_target.weekday() == EVENT_END_DAY and now_target.time().hour == EVENT_END_TIME.hour and now_target.time().minute == EVENT_END_TIME.minute and event_in_progress:
        
        event_in_progress = False # Stop the participation window

        # Announce that the manual draw will take place
        await context.bot.send_message(
            chat_id="YOUR_ANNOUNCEMENT_CHANNEL_ID_HERE", 
            text=f"🛑 **DRAW CLOSED!** 🛑\n\n"
                 f"The entry window is over. Total Pool: **${reward_pool_usd:.2f} USD**\n"
                 f"The administrator will manually perform the draw and announce the winning TON wallet shortly!",
            parse_mode=telegram.constants.ParseMode.MARKDOWN
        )

        # Havuz sıfırlama (DB kullanmıyorsan bu satırları kullanabilirsin)
        # global reward_pool_usd, participant_count
        # reward_pool_usd = 0.0
        # participant_count = 0


# --- 6. MAIN FUNCTION ---

def main() -> None:
    """Runs the bot."""
    application = Application.builder().token(BOT_TOKEN).build()

    # Command Handlers
    application.add_handler(CommandHandler("start", start_command))
    
    # Callback Handlers for Inline Buttons
    application.add_handler(CallbackQueryHandler(show_join_details, pattern='^join_pool_cmd$'))
    application.add_handler(CallbackQueryHandler(show_pool_status, pattern='^pool_status_cmd$'))
    application.add_handler(CallbackQueryHandler(show_rules_and_guide, pattern='^rules_guide_cmd$'))
    
    # Run the event loop every 1 second
    application.job_queue.run_repeating(event_loop, interval=1, first=0)

    # Start the bot
    print("DollarPot Bot is now online and ready for deployment...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()