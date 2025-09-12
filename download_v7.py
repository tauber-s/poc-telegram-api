import os
import re
import csv
from dotenv import load_dotenv
from telethon.sync import TelegramClient

load_dotenv()

api_id = os.getenv("TELEGRAM_API_ID")
api_hash = os.getenv("TELEGRAM_API_HASH")
session_name = os.getenv("SESSION_NAME")
target_group = os.getenv("TARGET_GROUP")
download_path = os.getenv("TEMP_DOWNLOAD_PATH")

log_zips = os.path.join(download_path, "zip_logs.csv")
log_images = os.path.join(download_path, "images_log.csv")

os.makedirs(download_path, exist_ok=True)

if not os.path.exists(log_images):
    with open(log_images, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image_id", "zip_id", "zip_filename", "image_saved_as"])

if not os.path.exists(log_zips):
    with open(log_zips, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["zip_id", "zip_filename"])

downloaded_zips = set()
with open(log_zips, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        downloaded_zips.add(int(row["zip_id"]))

def safe_filename(name: str) -> str:
    if not name:
        return "file"
    
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'[\x00-\x1f]', '', name)
    name = name.strip().rstrip('.')

    if len(name) > 200:
        base, ext = os.path.splitext(name)
        name = base[:200] + ext
    return name.replace(" ", "-")

client = TelegramClient(session_name, api_id, api_hash)

async def main():
    await client.start()

    group = await client.get_entity(target_group)
    print(f"Getting files from: {group.title}")

    pending_images = []
    async for message in client.iter_messages(group, limit=None):  
        try:
            if message.photo:
                pending_images.append(message)

            elif message.document:
                filename = safe_filename(message.file.name) or "without_name"
                
                if filename.lower().endswith((".zip", ".rar")):
                    if message.id in downloaded_zips:
                        print(f"Skip already downloaded: {filename} (id={message.id})")
                        pending_images.clear()
                        continue

                    zip_path = os.path.join(download_path, filename)
                    print(f"Downloading: {filename}")
                    await message.download_media(file=zip_path)

                    with open(log_zips, "a", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerow([message.id, filename])

                    for idx, img_msg in enumerate(reversed(pending_images), start=1):
                        img_name = f"{os.path.splitext(filename)[0]}_{idx}.jpg"
                        img_path = os.path.join(download_path, img_name)
                        print(f"Downloaded img: {img_name}")
                        await img_msg.download_media(file=img_path)

                        with open(log_images, "a", newline="", encoding="utf-8") as f:
                            writer = csv.writer(f)
                            writer.writerow([img_msg.id, message.id, filename, img_name])
                    
                    pending_images.clear()

        except Exception as e:
            print(f"Error processing message {message.id}: {e}")

    await client.disconnect()

with client:
    client.loop.run_until_complete(main())