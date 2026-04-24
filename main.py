from flask import Flask, render_template, request, send_file, redirect, url_for
import glob
import os
import shutil
from uuid import uuid4
from yt_dlp import YoutubeDL

app = Flask(__name__)
app.secret_key = 'replace-with-your-own-secret'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_ROOT = os.path.join(BASE_DIR, 'downloads')
os.makedirs(DOWNLOAD_ROOT, exist_ok=True)

SUPPORTED_DOMAINS = ['youtube.com', 'youtu.be', 'tiktok.com', 'instagram.com', 'spotify.com']

DEFAULT_OPTIONS = {
    'quiet': True,
    'no_warnings': True,
    'ignoreerrors': True,
    'noplaylist': True,
}


def clean_downloads(limit=20):
    entries = sorted(
        glob.glob(os.path.join(DOWNLOAD_ROOT, '*')),
        key=os.path.getmtime,
        reverse=True,
    )
    for extra in entries[limit:]:
        if os.path.isdir(extra):
            shutil.rmtree(extra, ignore_errors=True)
        else:
            try:
                os.remove(extra)
            except OSError:
                pass


def download_url(url, media_type):
    if not any(domain in url for domain in SUPPORTED_DOMAINS):
        raise ValueError('URL មិនគាំទ្រនៅឡើយទេ។ សូមប្រើ YouTube, TikTok, Instagram ឬ Spotify។')

    session_id = uuid4().hex
    session_dir = os.path.join(DOWNLOAD_ROOT, session_id)
    os.makedirs(session_dir, exist_ok=True)

    ydl_opts = DEFAULT_OPTIONS.copy()
    ydl_opts['outtmpl'] = os.path.join(session_dir, '%(title)s.%(ext)s')

    if media_type == 'video':
        ydl_opts['format'] = 'bestvideo+bestaudio/best'
    elif media_type == 'audio':
        ydl_opts['format'] = 'bestaudio/best'
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]
        ydl_opts['prefer_ffmpeg'] = True
    elif media_type == 'image':
        ydl_opts['format'] = 'best'
    else:
        raise ValueError('ប្រភេទ media មិនត្រឹមត្រូវ។')

    with YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(url, download=True)

    results = sorted(
        glob.glob(os.path.join(session_dir, '*')),
        key=os.path.getmtime,
        reverse=True,
    )
    if not results:
        raise RuntimeError('មិនមានឯកសារទាញយកបាន។')

    clean_downloads()
    return results[0]


@app.route('/', methods=['GET'])
def index():
    return render_template('index.html', error=None, file_url=None, file_name=None)


@app.route('/download', methods=['POST'])
def download():
    url = request.form.get('url', '').strip()
    media_type = request.form.get('media_type', 'video')

    if not url:
        return render_template('index.html', error='សូមបញ្ចូល URL first.', file_url=None, file_name=None)

    try:
        downloaded_path = download_url(url, media_type)
        file_name = os.path.basename(downloaded_path)
        download_route = url_for('serve_file', filename=file_name, session=os.path.basename(os.path.dirname(downloaded_path)))
        return render_template('index.html', error=None, file_url=download_route, file_name=file_name)
    except Exception as exc:
        return render_template('index.html', error=str(exc), file_url=None, file_name=None)


@app.route('/files/<session>/<filename>')
def serve_file(session, filename):
    file_path = os.path.join(DOWNLOAD_ROOT, session, filename)
    if not os.path.exists(file_path):
        return redirect(url_for('index'))
    return send_file(file_path, as_attachment=True)


if __name__ == '__main__':
    app.run(debug=True, port=5000)
