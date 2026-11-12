#!/usr/bin/env python3
import json
import os
import subprocess
import sys

STATE = '/var/lib/shortmax/drama-state.json'
ROOT = '/var/www/shortmax/uploads'

def transcode(path):
    probe = subprocess.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
         '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', path],
        capture_output=True, text=True, check=False
    )
    if probe.stdout.strip() == 'h264' and path.lower().endswith('.mp4'):
        return 'ok'
    temp = path + '.h264.mp4'
    result = subprocess.run(
        ['ffmpeg', '-y', '-i', path, '-map', '0:v:0', '-map', '0:a?',
         '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '25', '-threads', '0',
         '-c:a', 'aac', '-movflags', '+faststart', temp],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False
    )
    if result.returncode or not os.path.isfile(temp) or os.path.getsize(temp) == 0:
        try:
            os.remove(temp)
        except FileNotFoundError:
            pass
        return 'failed'
    os.replace(temp, path)
    return 'converted'

title = sys.argv[1] if len(sys.argv) > 1 else '555'
with open(STATE, encoding='utf-8') as source:
    state = json.load(source)
drama = next(item for item in state.get('dramas', []) if item.get('title') == title)
for episode in drama.get('episodes', []):
    url = str(episode.get('url', ''))
    if not url.startswith('/uploads/videos/'):
        continue
    path = os.path.join(ROOT, 'videos', os.path.basename(url))
    if os.path.isfile(path):
        print(episode.get('id'), os.path.basename(path), transcode(path), flush=True)
