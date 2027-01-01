import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import requests
import yt_dlp
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()

def download_youtube(url: str) -> str:
    ydl_opts = {
        'format': 'bestvideo[height<=2160]+bestaudio/best',
        'merge_output_format': 'mkv',
        'outtmpl': '%(title)s.%(ext)s',
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        return os.path.splitext(filename)[0] + '.mkv'

def upload_to_gofile(file_path: str) -> str:
    endpoint = "https://upload.gofile.io/uploadfile"
    with open(file_path, 'rb') as f:
        response = requests.post(endpoint, files={'file': f})
    data = response.json()
    if data.get("status") == "ok":
        return data["data"]["downloadPage"]
    raise Exception(f"GoFile upload failed: {data}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if "youtube.com" not in url and "youtu.be" not in url:
        await update.message.reply_text("Please send a valid YouTube link.")
        return

    status_msg = await update.message.reply_text("Downloading 4K video and best audio...")
    file_path = None
    try:
        file_path = download_youtube(url)
        await status_msg.edit_text("Uploading to GoFile as a guest...")
        link = upload_to_gofile(file_path)
        await status_msg.edit_text(f"Done! Here is your GoFile link:\n{link}")
    except Exception as e:
        await status_msg.edit_text(f"Error: {e}")
    finally:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)

if __name__ == '__main__':
    threading.Thread(target=run_health_server, daemon=True).start()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling(drop_pending_updates=True)
