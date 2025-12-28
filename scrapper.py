import asyncio
import os
import re

from telethon import TelegramClient
from telethon.errors import FloodWaitError
from telethon.tl.types import (
    MessageMediaDocument,
    DocumentAttributeFilename
)
from telethon.tl.functions.messages import ImportChatInviteRequest
from telethon.utils import get_display_name

# ==================================================
# CONFIG (EDIT THESE)
# ==================================================

API_ID = 9285198                  # <-- YOUR API ID (int)
API_HASH = "33e4caa483022ef6b23d3a7ead6cb88b"        # <-- YOUR API HASH (str)

SESSION_NAME = "pdf_downloader"

CHANNEL_INPUT = "https://t.me/+Gadoe2qmoppjODll"      
# Examples:
# "@publicchannel"
# "https://t.me/publicchannel"
# "https://t.me/+xxxx"
# "-1001234567890"

DOWNLOAD_DIR = "downloads"

# ==================================================


def clean_filename(name: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", name).strip()


def extract_filename(document):
    for attr in document.attributes:
        if isinstance(attr, DocumentAttributeFilename):
            return attr.file_name
    return None


async def safe_download(client, message, path):
    while True:
        try:
            await client.download_media(message, file=path)
            return
        except FloodWaitError as e:
            print(f"⏳ FloodWait {e.seconds}s — waiting...")
            await asyncio.sleep(e.seconds)


async def resolve_channel(client, value: str):
    value = value.strip()

    # Invite link (private channel)
    if "t.me/+" in value or "joinchat" in value:
        invite_hash = value.split("/")[-1].replace("+", "")
        print("🔐 Joining private channel via invite link...")
        result = await client(ImportChatInviteRequest(invite_hash))
        return result.chats[0]

    # Full public URL
    if value.startswith("https://t.me/"):
        value = value.replace("https://t.me/", "")

    # Numeric ID
    if value.lstrip("-").isdigit():
        return await client.get_entity(int(value))

    # Username
    return await client.get_entity(value)


async def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start()
    print("✅ Logged in")

    try:
        entity = await resolve_channel(client, CHANNEL_INPUT)
    except Exception as e:
        print("❌ Cannot access channel:", e)
        await client.disconnect()
        return

    channel_name = clean_filename(get_display_name(entity) or "unknown_channel")
    channel_dir = os.path.join(DOWNLOAD_DIR, channel_name)
    os.makedirs(channel_dir, exist_ok=True)

    print(f"📥 Scanning channel: {channel_name}")

    downloaded = 0

    try:
        async for message in client.iter_messages(entity):
            if not message or not message.media:
                continue

            if not isinstance(message.media, MessageMediaDocument):
                continue

            document = message.document
            if not document:
                continue

            mime = document.mime_type or ""
            filename = extract_filename(document)

            is_pdf = (
                (filename and filename.lower().endswith(".pdf")) or
                mime == "application/pdf"
            )

            if not is_pdf:
                continue

            if not filename:
                filename = f"file_{message.id}.pdf"

            filename = clean_filename(filename)
            filepath = os.path.join(channel_dir, filename)

            # Prevent overwrite
            if os.path.exists(filepath):
                filename = f"{message.id}_{filename}"
                filepath = os.path.join(channel_dir, filename)

            print(f"⬇️ Downloading: {filename}")
            await safe_download(client, message, filepath)
            downloaded += 1

    except KeyboardInterrupt:
        print("\n🛑 Interrupted by user")

    finally:
        await client.disconnect()
        print(f"\n✅ Finished. PDFs downloaded: {downloaded}")


if __name__ == "__main__":
    asyncio.run(main())
