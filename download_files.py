import os
import csv
import asyncio
import zipfile
import shutil
from telethon.tl.types import MessageMediaDocument
from telethon.sync import TelegramClient
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

api_id = os.getenv("TELEGRAM_API_ID")
api_hash = os.getenv("TELEGRAM_API_HASH")
session_name = os.getenv("SESSION_NAME")
target_group = os.getenv("TARGET_GROUP")

download_path = os.getenv("TEMP_DOWNLOAD_PATH")
log_csv = os.path.join(download_path, 'log_downloads.csv')
zip_path = os.getenv("ZIP_PATH")
zip_limit_bytes = os.getenv("ZIP_LIMIT")

os.makedirs(download_path, exist_ok=True)
os.makedirs(zip_path, exist_ok=True)

# calculate total folder size
def get_folder_size(path):
    total_size = 0
    for dirpath, _, file_names in os.walk(path):
        for f in file_names:
            fp = os.path.join(dirpath, f)
            if os.path.isfile(fp):
                total_size += os.path.getsize(fp)
    return total_size


# compress and clean folder
def compress_and_clear(counter):
    zip_file_name = os.path.join(zip_path, f"files_{counter:03}.zip")
    with zipfile.ZipFile(zip_file_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for folder_name, _, file_names in os.walk(download_path):
            for file_name in file_names:
                file_path = os.path.join(folder_name, file_name)
                arcname = os.path.relpath(file_path, download_path)
                zipf.write(file_path, arcname)
    print(f"[zip] Created: {zip_file_name}")
    shutil.rmtree(download_path)
    os.makedirs(download_path)


# Load messages already logged
downloaded_ids = set()
if os.path.exists(log_csv):
    with open(log_csv, mode='r', encoding='utf-8') as f:
        reader = csv.reader(f)
        next(reader, None)  # Skip header
        downloaded_ids = {int(row[0]) for row in reader}

client = TelegramClient(session_name, api_id, api_hash)

async def main():
    await client.start()

    group = await client.get_entity(target_group)
    print(f'Connected to the group: {group.title}')

    # Get estimated number of messages
    total_msgs = await client.get_messages(group, limit=1)
    max_id = total_msgs[0].id if total_msgs else 0
    pbar = tqdm(total=max_id, desc="Processing messages", unit="msg")

    with open(log_csv, mode='a', newline='', encoding='utf-8') as f_log:
        writer = csv.writer(f_log)
        if os.stat(log_csv).st_size == 0:
            writer.writerow(['message_id', 'file_name', 'date', 'file_size_bytes'])

        count = 0
        zip_count = 1

        async for message in client.iter_messages(group, reverse=True):
            pbar.update(1)

            if message.id in downloaded_ids:
                continue

            if message.media and isinstance(message.media, MessageMediaDocument):
                try:
                    file_name = message.file.name or f"file_{message.id}"
                    file_path = os.path.join(download_path, file_name)

                    if os.path.exists(file_path):
                        tqdm.write(f"Already exists locally: {file_name}")
                        writer.writerow([message.id, file_name, message.date.isoformat(), message.file.size])
                        continue

                    tqdm.write(f"Downloading: {file_name}")
                    await message.download_media(file=file_path)

                    writer.writerow([message.id, file_name, message.date.isoformat(), message.file.size])
                    f_log.flush()

                    current_size = get_folder_size(download_path)
                    if current_size >= zip_limit_bytes:
                        print(f"Zipping...")
                        compress_and_clear(zip_count)
                        print(f"Zip finished")
                        zip_count += 1

                    count += 1
                    await asyncio.sleep(1.0)

                except Exception as e:
                    tqdm.write(f"Error downloading message {message.id}: {e}")

    pbar.close()
    print(f"\nDownload completed: {count} new files downloaded.")
    await client.disconnect()

with client:
    client.loop.run_until_complete(main())
