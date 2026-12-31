# SearchRadar

Checks saved marketplace searches every hour and sends a Telegram message only for listings that really meet your criteria. It covers AutoScout24, Kleinanzeigen and eBay.de and runs on GitHub Actions, so no computer has to stay on. A web page lists all matches that are still online, with their price history.

![SearchRadar: web overview with matches and price history](assets/overview.png)

*Picture with invented listings.*

## Key points

- Filters for price, mileage, year, required and unwanted words
- One Telegram topic per search file, no duplicate messages
- Message when a price drops, sold listings disappear
- Works for cars, bikes, clothing, electronics and anything else

## Set up

1. Create a Telegram bot and a group with topics.
2. Store `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` as repository secrets.
3. Describe your searches in `searches/<topic>.json` and start the action once.

Step by step, all options and adding portals: [manual](docs/manual.md). mobile.de is prepared but blocks GitHub's servers.
