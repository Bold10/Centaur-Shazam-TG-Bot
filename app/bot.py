import html
import re
import time
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import (BufferedInputFile, CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, InputMediaPhoto, LinkPreviewOptions, Message)
from . import cache, card, centaur, chart, db, history, logos
from .chart import fmt_price
from .config import AUTO_COOLDOWN_SECONDS, BOT_TOKEN, CACHE_SECONDS
from .verdict import decide


bot = Bot(BOT_TOKEN or "0:placeholder", default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
router = Router()
dp.include_router(router)

CASHTAG = re.compile(r"\$([A-Za-z][A-Za-z0-9]{1,9})\b")
WORD = re.compile(r"\b[A-Z]{2,6}\b")
GROUPS = {ChatType.GROUP, ChatType.SUPERGROUP}
NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
SHOW = 12

_last_auto = {}
_last_user = {}


def candidates(text):
    out = []
    for t in CASHTAG.findall(text or ""):
        t = t.upper()
        if t not in out:
            out.append(t)
    for w in WORD.findall(text or ""):
        if w not in out:
            out.append(w)
    return out[:4]


def keyboard(symbol):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📈 Chart", callback_data=f"c:{symbol}:4h:n"),
         InlineKeyboardButton(text="👥 Traders", callback_data=f"t:{symbol}"),
         InlineKeyboardButton(text="🔗 Posts", callback_data=f"p:{symbol}")],
        [InlineKeyboardButton(text="📜 History", callback_data=f"h:{symbol}"),
         InlineKeyboardButton(text="🔄 Refresh", callback_data=f"r:{symbol}")],
    ])


def chart_keyboard(symbol, tf):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"• {t}" if t == tf else t, callback_data=f"c:{symbol}:{t}:e")
        for t in chart.TF
    ]])


def caption(view, verdict):
    lines = [f"<b>${html.escape(view.asset.symbol)} · {verdict.label}</b>", html.escape(verdict.reason), ""]
    lines.append(f"<b>Tracked traders:</b> {view.longs} long / {view.shorts} short")
    if view.smart_net is not None:
        lines.append("<i>Smart money = best 30D performers on this asset (calculated).</i>")
    if view.theses:
        t = view.theses[0]
        lines.append(f"<b>Top thesis:</b> {html.escape(t.claim)} ({t.backers} backers)")
    if len(view.theses) > 1:
        t = view.theses[1]
        lines.append(f"<b>Also argued:</b> {html.escape(t.claim)} ({t.backers} backers)")
    lines += ["", "<i>Not financial advice. Data: Centaur</i>"]
    return "\n".join(lines)[:1000]


def traders_text(view):
    longs = [p for p in view.positions if p.side == "long"]
    shorts = [p for p in view.positions if p.side == "short"]
    if not view.positions:
        return f"<b>${view.asset.symbol}</b>: no open positions listed right now."

    def rows(ps):
        out = []
        for p in ps[:SHOW]:
            line = f"• {html.escape(p.trader)}"
            if p.entry:
                line += f" · entry {fmt_price(p.entry)}"
            out.append(line)
        if len(ps) > SHOW:
            out.append(f"…and {len(ps) - SHOW} more")
        return out

    parts = [f"<b>${html.escape(view.asset.symbol)} · who holds it</b>", "", f"🟢 <b>Long ({len(longs)})</b>"]
    parts += rows(longs) or ["none"]
    parts += ["", f"🔴 <b>Short ({len(shorts)})</b>"]
    parts += rows(shorts) or ["none"]
    return "\n".join(parts)


def posts_text(view):
    linked = [p for p in view.positions if p.source_url]
    if not linked:
        return f"<b>${view.asset.symbol}</b>: no source posts linked right now."
    parts = [f"<b>${html.escape(view.asset.symbol)} · the posts behind the calls</b>", ""]
    for p in linked[:15]:
        icon = "🟢" if p.side == "long" else "🔴"
        parts.append(f'{icon} <a href="{html.escape(p.source_url)}">{html.escape(p.trader)}</a> · {p.side.upper()}')
    if len(linked) > 15:
        parts.append(f"…and {len(linked) - 15} more")
    return "\n".join(parts)


async def build_report(symbol, fresh=False):
    if not fresh:
        hit = cache.get(symbol)
        if hit:
            return hit
    asset = await centaur.resolve(symbol)
    if not asset:
        return None
    view = await centaur.fetch_view(asset)
    verdict = decide(view)
    await logos.ensure(asset.symbol, asset.logo_url)
    report = (card.render(view, verdict), caption(view, verdict), view, verdict)
    cache.put(symbol, report, CACHE_SECONDS)
    return report


async def first_report(text):
    for sym in candidates(text)[:3]:
        try:
            report = await build_report(sym)
        except Exception:
            import traceback; traceback.print_exc()
            report = None
        if report:
            return report
    return None


async def build_chart(symbol, tf):
    report = await build_report(symbol)
    if not report:
        return None
    view = report[2]
    pts = await chart.candles(symbol, tf)
    if not pts:
        return None
    marks = [(p.opened_at, p.side) for p in view.positions if p.opened_at]
    nl = sum(1 for _, s in marks if s == "long")
    png = chart.render(symbol, tf, pts, marks)
    cap = (f"<b>${symbol} · {tf.upper()}</b>\n"
           f"Triangles mark where tracked traders entered: {nl} long, {len(marks) - nl} short.")
    return png, cap


async def asset_history(symbol):
    key = f"h:{symbol}"
    hit = cache.get(key)
    if hit:
        return hit
    asset = await centaur.resolve(symbol)
    if not asset:
        return None
    text = history.asset_history_text(symbol, await centaur.fetch_history(asset))
    cache.put(key, text, CACHE_SECONDS)
    return text


async def send_report(m: Message, report, reply_to=None):
    png, cap, view, verdict = report
    db.log_check(m.chat.id, view.asset.symbol, verdict.label)
    await bot.send_photo(
        m.chat.id,
        BufferedInputFile(png, filename=f"{view.asset.symbol}.png"),
        caption=cap,
        reply_markup=keyboard(view.asset.symbol),
        reply_to_message_id=reply_to or m.message_id,
    )


def throttled(user_id):
    now = time.time()
    if now - _last_user.get(user_id, 0) < 3:
        return True
    _last_user[user_id] = now
    return False


@router.message(Command("start", "help"))
async def start(m: Message):
    await m.answer(
        "<b>Centaur Shazam</b>\n"
        "Reality check any ticker against what Centaur's tracked traders hold.\n\n"
        "/cshazam SOL  or reply /cshazam to a hype message\n"
        "/chart SOL 4h  price chart with trader entries (15m, 1h, 4h, 1d, 1w)\n"
        "/history SOL  position history with 1D, 7D and 30D returns\n"
        "/trader name  one trader's position history and returns\n"
        "/auto on|off  (group admins) check every $TICKER posted\n"
        "/stats  most checked tickers\n\n"
        "Under each answer: chart, who is long and short, and the posts behind the calls.\n"
        "In a private chat, just send a ticker."
    )


@router.message(Command("cshazam", "check"))
async def cshazam(m: Message, command: CommandObject):
    if not m.from_user or throttled(m.from_user.id):
        return
    text = command.args or ""
    reply_to = None
    if m.reply_to_message:
        reply_to = m.reply_to_message.message_id
        if not text:
            text = m.reply_to_message.text or m.reply_to_message.caption or ""
    if not text:
        return await m.answer("Usage: /cshazam SOL, or reply /cshazam to a message with a $TICKER.")
    report = await first_report(text)
    if not report:
        return await m.answer("No tracked traders on that one yet.")
    await send_report(m, report, reply_to)


@router.message(Command("chart"))
async def chart_cmd(m: Message, command: CommandObject):
    if not m.from_user or throttled(m.from_user.id):
        return
    parts = (command.args or "").replace("$", "").split()
    if not parts:
        return await m.answer("Usage: /chart SOL 4h  (timeframes: 15m, 1h, 4h, 1d, 1w)")
    symbol = parts[0].upper()
    tf = parts[1].lower() if len(parts) > 1 and parts[1].lower() in chart.TF else "4h"
    out = await build_chart(symbol, tf)
    if not out:
        return await m.answer("No chart available for that ticker right now.")
    png, cap = out
    await m.answer_photo(BufferedInputFile(png, filename=f"{symbol}.png"), caption=cap,
                         reply_markup=chart_keyboard(symbol, tf))


@router.message(Command("history"))
async def history_cmd(m: Message, command: CommandObject):
    if not m.from_user or throttled(m.from_user.id):
        return
    parts = (command.args or "").replace("$", "").split()
    if not parts:
        return await m.answer("Usage: /history SOL")
    try:
        text = await asset_history(parts[0].upper())
    except Exception:
        text = None
    if not text:
        return await m.answer("No history for that ticker right now.")
    await m.answer(text, link_preview_options=NO_PREVIEW)


@router.message(Command("trader"))
async def trader_cmd(m: Message, command: CommandObject):
    if not m.from_user or throttled(m.from_user.id):
        return
    ref = (command.args or "").strip().lstrip("@")
    if not ref:
        return await m.answer("Usage: /trader <name or handle>")
    try:
        trader = await centaur.resolve_trader(ref)
        if not trader:
            return await m.answer("Could not find that trader.")
        positions = await centaur.fetch_trader_history(trader)
    except Exception:
        return await m.answer("Could not load that trader right now.")
    await m.answer(history.trader_history_text(trader["name"], positions), link_preview_options=NO_PREVIEW)


@router.message(Command("auto"))
async def auto(m: Message, command: CommandObject):
    if m.chat.type not in GROUPS:
        return await m.answer("Auto mode is for groups.")
    member = await bot.get_chat_member(m.chat.id, m.from_user.id)
    if member.status not in ("administrator", "creator"):
        return await m.answer("Only group admins can change this.")
    arg = (command.args or "").strip().lower()
    if arg not in ("on", "off"):
        return await m.answer(f"Auto mode is {'on' if db.auto_on(m.chat.id) else 'off'}. Use /auto on or /auto off.")
    db.set_auto(m.chat.id, arg == "on")
    await m.answer(f"Auto mode {arg}.")


@router.message(Command("stats"))
async def stats(m: Message):
    total, top = db.stats()
    lines = [f"<b>{total}</b> checks so far"]
    lines += [f"${s}: {c}" for s, c in top]
    await m.answer("\n".join(lines))


async def ack(cb, text=None, alert=False):
    try:
        await cb.answer(text, show_alert=alert)
    except Exception:
        pass


@router.callback_query(F.data.startswith("r:"))
async def refresh(cb: CallbackQuery):
    await ack(cb)
    symbol = cb.data[2:]
    report = await build_report(symbol, fresh=True)
    if not report:
        return await cb.message.reply("No data right now.")
    png, cap, view, verdict = report
    try:
        await cb.message.edit_media(
            InputMediaPhoto(media=BufferedInputFile(png, filename=f"{symbol}.png"),
                            caption=cap, parse_mode=ParseMode.HTML),
            reply_markup=keyboard(symbol),
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("t:"))
async def traders_cb(cb: CallbackQuery):
    await ack(cb)
    report = await build_report(cb.data[2:])
    if not report:
        return await cb.message.reply("No data right now.")
    await cb.message.reply(traders_text(report[2]), link_preview_options=NO_PREVIEW)


@router.callback_query(F.data.startswith("p:"))
async def posts_cb(cb: CallbackQuery):
    await ack(cb)
    report = await build_report(cb.data[2:])
    if not report:
        return await cb.message.reply("No data right now.")
    await cb.message.reply(posts_text(report[2]), link_preview_options=NO_PREVIEW)


@router.callback_query(F.data.startswith("h:"))
async def history_cb(cb: CallbackQuery):
    await ack(cb)
    try:
        text = await asset_history(cb.data[2:])
    except Exception:
        text = None
    if not text:
        return await cb.message.reply("No history right now.")
    await cb.message.reply(text, link_preview_options=NO_PREVIEW)


@router.callback_query(F.data.startswith("c:"))
async def chart_cb(cb: CallbackQuery):
    await ack(cb)
    _, symbol, tf, mode = cb.data.split(":")
    out = await build_chart(symbol, tf)
    if not out:
        return await cb.message.reply("Price feed unavailable right now.")
    png, cap = out
    media = BufferedInputFile(png, filename=f"{symbol}.png")
    if mode == "e":
        try:
            await cb.message.edit_media(
                InputMediaPhoto(media=media, caption=cap, parse_mode=ParseMode.HTML),
                reply_markup=chart_keyboard(symbol, tf),
            )
        except Exception:
            pass
    else:
        await cb.message.reply_photo(media, caption=cap, reply_markup=chart_keyboard(symbol, tf))


@router.message(F.chat.type == ChatType.PRIVATE, F.text, ~F.text.startswith("/"))
async def private_text(m: Message):
    if throttled(m.from_user.id):
        return
    text = m.text.strip()
    if re.fullmatch(r"[A-Za-z]{2,10}", text):
        text = text.upper()
    report = await first_report(text)
    if not report:
        return await m.answer("Send a ticker like SOL or $BTC.")
    await send_report(m, report)


@router.message(F.chat.type.in_(GROUPS), F.text, ~F.text.startswith("/"))
async def group_text(m: Message):
    if not db.auto_on(m.chat.id):
        return
    tags = CASHTAG.findall(m.text)
    if not tags:
        return
    symbol = tags[0].upper()
    key = (m.chat.id, symbol)
    now = time.time()
    if now - _last_auto.get(key, 0) < AUTO_COOLDOWN_SECONDS:
        return
    report = await first_report(f"${symbol}")
    if report:
        _last_auto[key] = now
        await send_report(m, report)
