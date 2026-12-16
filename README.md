# Centaur Shazam

## The Ultimate Centaur Trader Research Tool

A Telegram bot that gives a reality check on any ticker, using what Centaur's tracked traders actually hold.

Someone hypes a coin in your group. Reply `/cshazam` or paste `$SOL`. The bot answers with a card: how many tracked traders are long or short, whether smart money agrees with the crowd, whether the trade is crowded, and the strongest thesis behind it.

## Commands

- `/cshazam <ticker>` or reply `/cshazam` to any message in a public or private group with the bot added into containing a `$TICKER`
- `/chart <ticker> [15m|1h|4h|1d|1w]` price chart with a triangle wherever a tracked trader entered
- `/auto on|off` (group admins) auto-check every `$TICKER` posted in the group
- `/stats` most checked tickers

Buttons under every `/cshazam` answer: Chart, Traders (who is long and short), X posts (the source posts behind the calls), Refresh.

In a private chat, just send a ticker.

## Verdicts

- **SMART MONEY DISAGREES** smart money and the crowd lean opposite ways
- **CROWDED LONG / SHORT** one side is packed, so fade risk is high
- **CONFIRMED LONG / SHORT** smart money and the crowd agree
- **SPLIT** traders are divided
- **LEANING LONG / SHORT** a mild lean with no extra signal
- **THIN COVERAGE** too few tracked traders to say anything

## Run in 10 minutes

1. Create a bot with BotFather and copy the token.
2. Set up the project:

       python -m venv .venv && source .venv/bin/activate
       pip install -r requirements.txt
       cp .env.example .env

3. Fill in `.env` with `BOT_TOKEN`, and `CENTAUR_API_KEY` from your Centaur account.
4. Try it with built-in sample data first: set `CENTAUR_MODE=sample` and send `/cshazam SOL`, `/cshazam BTC`, `/cshazam PEPE` or `/cshazam ETH`.
5. Switch to `CENTAUR_MODE=live` for real data.
6. Start the bot:

       python -m app.main

7. Add the bot to a group, make it admin if you want `/auto`, and reply `/cshazam` to any hype message.

## Deploy

    docker build -t second-opinion .
    docker run -d --env-file .env --restart unless-stopped second-opinion

## Layout

- `app/centaur.py` every Centaur read, turned into one `AssetView`
- `app/verdict.py` the rules that turn an `AssetView` into a verdict
- `app/card.py` draws live data on your card design
- `app/template.py` recolours the pill and rebuilds the long/short bar from your design
- `app/chart.py` price chart with trader entry markers
- `app/fonts.py` font loading
- `assets/template.jpg` the card design (replace it with your own 1024x1024 image)
- `assets/fonts/` optional `ticker.ttf`, `bold.ttf`, `body.ttf`
- `assets/logos/` optional coin logos named by ticker, such as `SOL.png`
- `app/bot.py` Telegram commands and group behaviour
- `app/sample.py` built-in sample data
- `tests/` verdict rule tests

## Tests

    pytest
