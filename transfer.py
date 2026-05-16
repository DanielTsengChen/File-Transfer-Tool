#!/usr/bin/env python3
"""
Local Network File Transfer Tool
---------------------------------
Run this script on one machine, then open the printed URL on any other device
on the same local network to upload and download files at full LAN speed.

Usage:
    pip install flask
    python transfer.py

Dependencies: Flask (only)
"""

import os
import re
import json
import socket
import signal
import sys
import time
from pathlib import Path
from datetime import datetime

from flask import (
    Flask,
    request,
    jsonify,
    send_from_directory,
    make_response,
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "received_files")
PORT = 8080
MAX_CONTENT_LENGTH = 10 * 1024 * 1024 * 1024  # 10 GB

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_local_ip():
    """Auto-detect the machine's local IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_hostname():
    """Get the machine's hostname."""
    return socket.gethostname()


def human_readable_size(size_bytes):
    """Convert bytes to a human-readable string."""
    if size_bytes == 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size_bytes)
    while size >= 1024 and i < len(units) - 1:
        size /= 1024
        i += 1
    return f"{size:.1f} {units[i]}" if i > 0 else f"{int(size)} B"


def safe_filename(filename):
    """Sanitise a filename, keeping the original name as intact as possible."""
    # Strip path separators and null bytes
    filename = filename.replace("\x00", "")
    filename = os.path.basename(filename)
    # Remove any characters that are problematic on Windows/Mac
    filename = re.sub(r'[<>:"/\\|?*]', "_", filename)
    filename = filename.strip(". ")
    if not filename:
        filename = "unnamed_file"
    return filename


def unique_filepath(directory, filename):
    """Return a path that doesn't collide with existing files."""
    filepath = os.path.join(directory, filename)
    if not os.path.exists(filepath):
        return filepath

    name, ext = os.path.splitext(filename)
    counter = 1
    while True:
        new_name = f"{name}({counter}){ext}"
        new_path = os.path.join(directory, new_name)
        if not os.path.exists(new_path):
            return new_path
        counter += 1


# ---------------------------------------------------------------------------
# CORS — allow any device on the network
# ---------------------------------------------------------------------------

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


# ---------------------------------------------------------------------------
# API Routes
# ---------------------------------------------------------------------------

@app.route("/upload", methods=["POST", "OPTIONS"])
def upload():
    if request.method == "OPTIONS":
        return make_response("", 204)

    if "files" not in request.files:
        return jsonify({"error": "No files provided"}), 400

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    saved = []

    files = request.files.getlist("files")
    for f in files:
        if f.filename == "":
            continue
        filename = safe_filename(f.filename)
        filepath = unique_filepath(UPLOAD_DIR, filename)
        f.save(filepath)
        saved.append(os.path.basename(filepath))

    if not saved:
        return jsonify({"error": "No valid files received"}), 400

    return jsonify({"message": f"{len(saved)} file(s) uploaded", "files": saved}), 200


@app.route("/files", methods=["GET"])
def list_files():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    file_list = []
    for name in sorted(os.listdir(UPLOAD_DIR)):
        filepath = os.path.join(UPLOAD_DIR, name)
        if os.path.isfile(filepath):
            stat = os.stat(filepath)
            file_list.append({
                "name": name,
                "size": human_readable_size(stat.st_size),
                "size_bytes": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
            })
    return jsonify(file_list)


@app.route("/download/<path:filename>", methods=["GET"])
def download(filename):
    return send_from_directory(
        UPLOAD_DIR, filename, as_attachment=True
    )


@app.route("/delete/<path:filename>", methods=["DELETE", "OPTIONS"])
def delete(filename):
    if request.method == "OPTIONS":
        return make_response("", 204)

    filepath = os.path.join(UPLOAD_DIR, filename)
    # Prevent directory traversal
    if not os.path.abspath(filepath).startswith(os.path.abspath(UPLOAD_DIR)):
        return jsonify({"error": "Invalid path"}), 403

    if not os.path.isfile(filepath):
        return jsonify({"error": "File not found"}), 404

    os.remove(filepath)
    return jsonify({"message": f"Deleted {filename}"}), 200


# ---------------------------------------------------------------------------
# Frontend — single page served at /
# ---------------------------------------------------------------------------

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>File Transfer — {{ hostname }}</title>
<meta name="description" content="Local network file transfer tool. Drop files here from any device on your network.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<style>
  *,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
  :root{
    --bg:#0c0c0f;
    --surface:#16161a;
    --surface2:#1e1e24;
    --border:#2a2a32;
    --border-hover:#3a3a45;
    --text:#e8e8ed;
    --text-dim:#8888a0;
    --accent:#6c63ff;
    --accent-glow:rgba(108,99,255,.25);
    --accent-soft:rgba(108,99,255,.12);
    --green:#34d399;
    --green-glow:rgba(52,211,153,.2);
    --red:#f87171;
    --red-glow:rgba(248,113,113,.2);
    --orange:#fb923c;
    --radius:12px;
    --radius-sm:8px;
    --font:'Inter',system-ui,-apple-system,sans-serif;
  }
  html{font-size:15px}
  body{
    font-family:var(--font);
    background:var(--bg);
    color:var(--text);
    min-height:100vh;
    display:flex;
    flex-direction:column;
    align-items:center;
    padding:2rem 1rem 4rem;
    line-height:1.6;
  }

  /* --- Layout --- */
  .container{width:100%;max-width:720px}

  /* --- Header --- */
  header{text-align:center;margin-bottom:2.5rem}
  header h1{
    font-size:1.75rem;font-weight:700;letter-spacing:-.02em;
    background:linear-gradient(135deg,#e8e8ed 30%,#6c63ff);
    -webkit-background-clip:text;-webkit-text-fill-color:transparent;
  }
  header .subtitle{color:var(--text-dim);font-size:.9rem;margin-top:.4rem;font-weight:400}
  .host-badge{
    display:inline-flex;align-items:center;gap:.45rem;
    background:var(--surface2);border:1px solid var(--border);
    padding:.3rem .75rem;border-radius:999px;font-size:.78rem;
    color:var(--text-dim);margin-top:.75rem;
  }
  .host-badge .dot{width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 6px var(--green-glow);animation:pulse 2s ease-in-out infinite}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}

  /* --- Drop zone --- */
  .dropzone{
    border:2px dashed var(--border);
    border-radius:var(--radius);
    padding:3rem 1.5rem;
    text-align:center;
    cursor:pointer;
    transition:all .25s ease;
    background:var(--surface);
    position:relative;
    overflow:hidden;
  }
  .dropzone::before{
    content:'';position:absolute;inset:0;
    background:radial-gradient(circle at 50% 40%,var(--accent-soft),transparent 70%);
    opacity:0;transition:opacity .3s;
  }
  .dropzone:hover,.dropzone.drag-over{
    border-color:var(--accent);background:var(--surface2);
  }
  .dropzone:hover::before,.dropzone.drag-over::before{opacity:1}
  .dropzone .icon{font-size:2.5rem;margin-bottom:.75rem;filter:grayscale(.3)}
  .dropzone p{color:var(--text-dim);font-size:.88rem}
  .dropzone .browse{
    color:var(--accent);font-weight:600;text-decoration:underline;
    text-underline-offset:2px;cursor:pointer;
  }
  .dropzone input[type=file]{display:none}

  /* --- Upload queue --- */
  .upload-queue{margin-top:1.25rem;display:flex;flex-direction:column;gap:.65rem}
  .upload-item{
    background:var(--surface2);border:1px solid var(--border);
    border-radius:var(--radius-sm);padding:.85rem 1rem;
    display:flex;flex-direction:column;gap:.45rem;
  }
  .upload-item .meta{display:flex;justify-content:space-between;align-items:center;font-size:.82rem}
  .upload-item .filename{font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:60%}
  .upload-item .speed{color:var(--text-dim);font-variant-numeric:tabular-nums}
  .progress-track{
    width:100%;height:6px;background:var(--bg);border-radius:99px;overflow:hidden;
  }
  .progress-bar{
    height:100%;width:0%;border-radius:99px;
    background:linear-gradient(90deg,var(--accent),#a78bfa);
    transition:width .15s linear;
  }
  .progress-bar.done{background:var(--green)}
  .progress-bar.error{background:var(--red)}
  .upload-item .pct{font-size:.78rem;color:var(--text-dim);font-variant-numeric:tabular-nums}

  /* --- File list --- */
  .section-title{
    font-size:1rem;font-weight:600;margin:2.5rem 0 1rem;
    display:flex;align-items:center;gap:.5rem;
  }
  .section-title .count{
    background:var(--accent-soft);color:var(--accent);
    font-size:.72rem;padding:.15rem .55rem;border-radius:99px;font-weight:600;
  }
  .file-list{display:flex;flex-direction:column;gap:.5rem}
  .file-card{
    display:flex;align-items:center;justify-content:space-between;
    background:var(--surface);border:1px solid var(--border);
    border-radius:var(--radius-sm);padding:.75rem 1rem;
    transition:border-color .2s,background .2s;
  }
  .file-card:hover{border-color:var(--border-hover);background:var(--surface2)}
  .file-info{display:flex;flex-direction:column;gap:.15rem;min-width:0;flex:1}
  .file-info .name{font-weight:500;font-size:.88rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .file-info .details{font-size:.76rem;color:var(--text-dim)}
  .file-actions{display:flex;gap:.4rem;flex-shrink:0;margin-left:.75rem}
  .btn{
    border:none;border-radius:var(--radius-sm);padding:.45rem .75rem;
    font-size:.78rem;font-weight:600;cursor:pointer;
    display:inline-flex;align-items:center;gap:.3rem;
    transition:all .2s;font-family:var(--font);
  }
  .btn-dl{background:var(--accent-soft);color:var(--accent)}
  .btn-dl:hover{background:var(--accent);color:#fff}
  .btn-del{background:var(--red-glow);color:var(--red)}
  .btn-del:hover{background:var(--red);color:#fff}
  .empty-state{
    text-align:center;color:var(--text-dim);padding:2.5rem 1rem;
    font-size:.88rem;border:1px dashed var(--border);
    border-radius:var(--radius-sm);background:var(--surface);
  }

  /* --- Toasts --- */
  .toast-container{
    position:fixed;top:1.25rem;right:1.25rem;z-index:9999;
    display:flex;flex-direction:column;gap:.5rem;pointer-events:none;
  }
  .toast{
    pointer-events:auto;
    background:var(--surface2);border:1px solid var(--border);
    color:var(--text);padding:.7rem 1.1rem;border-radius:var(--radius-sm);
    font-size:.82rem;font-weight:500;
    box-shadow:0 8px 30px rgba(0,0,0,.35);
    display:flex;align-items:center;gap:.5rem;
    animation:toastIn .3s ease forwards;
    max-width:340px;
  }
  .toast.success{border-left:3px solid var(--green)}
  .toast.error{border-left:3px solid var(--red)}
  .toast.removing{animation:toastOut .25s ease forwards}
  @keyframes toastIn{from{opacity:0;transform:translateY(-12px) scale(.95)}to{opacity:1;transform:translateY(0) scale(1)}}
  @keyframes toastOut{from{opacity:1;transform:translateY(0) scale(1)}to{opacity:0;transform:translateY(-12px) scale(.95)}}

  /* --- Responsive --- */
  @media(max-width:520px){
    html{font-size:14px}
    body{padding:1.25rem .75rem 3rem}
    .dropzone{padding:2rem 1rem}
    .file-card{flex-wrap:wrap;gap:.5rem}
    .file-actions{margin-left:0;width:100%;justify-content:flex-end}
  }
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>📁 File Transfer</h1>
    <p class="subtitle">Drop files here from any device on your network.</p>
    <div class="host-badge"><span class="dot"></span> {{ hostname }}</div>
  </header>

  <div class="dropzone" id="dropzone">
    <div class="icon">☁️</div>
    <p>Drag &amp; drop files here, or <span class="browse" id="browseBtn">browse</span></p>
    <input type="file" id="fileInput" multiple>
  </div>

  <div class="upload-queue" id="uploadQueue"></div>

  <h2 class="section-title">Received Files <span class="count" id="fileCount">0</span></h2>
  <div class="file-list" id="fileList">
    <div class="empty-state">No files yet — upload something!</div>
  </div>
</div>

<div class="toast-container" id="toastContainer"></div>

<script>
(function(){
  const dropzone = document.getElementById('dropzone');
  const fileInput = document.getElementById('fileInput');
  const browseBtn = document.getElementById('browseBtn');
  const uploadQueue = document.getElementById('uploadQueue');
  const fileList = document.getElementById('fileList');
  const fileCount = document.getElementById('fileCount');
  const toastContainer = document.getElementById('toastContainer');

  // ---- Toast ----
  function toast(msg, type='success'){
    const el = document.createElement('div');
    el.className = 'toast ' + type;
    el.textContent = (type === 'success' ? '✅ ' : '⚠️ ') + msg;
    toastContainer.appendChild(el);
    setTimeout(()=>{
      el.classList.add('removing');
      setTimeout(()=>el.remove(), 300);
    }, 3500);
  }

  // ---- Drag & drop ----
  ;['dragenter','dragover'].forEach(ev=>{
    dropzone.addEventListener(ev,e=>{e.preventDefault();e.stopPropagation();dropzone.classList.add('drag-over')});
  });
  ;['dragleave','drop'].forEach(ev=>{
    dropzone.addEventListener(ev,e=>{e.preventDefault();e.stopPropagation();dropzone.classList.remove('drag-over')});
  });
  dropzone.addEventListener('drop', e=>{
    const files = e.dataTransfer.files;
    if(files.length) uploadFiles(files);
  });
  browseBtn.addEventListener('click',()=>fileInput.click());
  dropzone.addEventListener('click', e=>{
    if(e.target === browseBtn) return;
    fileInput.click();
  });
  fileInput.addEventListener('change',()=>{
    if(fileInput.files.length) uploadFiles(fileInput.files);
    fileInput.value = '';
  });

  // ---- Upload with progress ----
  function uploadFiles(files){
    for(const file of files){
      uploadSingleFile(file);
    }
  }

  function uploadSingleFile(file){
    const item = document.createElement('div');
    item.className = 'upload-item';
    item.innerHTML = `
      <div class="meta">
        <span class="filename" title="${escHtml(file.name)}">${escHtml(file.name)}</span>
        <span class="speed">—</span>
      </div>
      <div class="progress-track"><div class="progress-bar"></div></div>
      <div class="pct">0%</div>
    `;
    uploadQueue.prepend(item);

    const bar = item.querySelector('.progress-bar');
    const pctEl = item.querySelector('.pct');
    const speedEl = item.querySelector('.speed');

    const fd = new FormData();
    fd.append('files', file);

    const xhr = new XMLHttpRequest();
    let startTime = Date.now();
    let lastLoaded = 0;
    let lastTime = startTime;

    xhr.upload.addEventListener('progress', e=>{
      if(!e.lengthComputable) return;
      const pct = Math.round((e.loaded / e.total) * 100);
      bar.style.width = pct + '%';
      pctEl.textContent = pct + '%';

      const now = Date.now();
      const dt = (now - lastTime) / 1000;
      if(dt > 0.3){
        const speed = (e.loaded - lastLoaded) / dt;
        speedEl.textContent = formatSpeed(speed);
        lastLoaded = e.loaded;
        lastTime = now;
      }
    });

    xhr.addEventListener('load', ()=>{
      if(xhr.status >= 200 && xhr.status < 300){
        bar.style.width = '100%';
        bar.classList.add('done');
        pctEl.textContent = '100% — Done';
        speedEl.textContent = '';
        toast(file.name + ' uploaded');
        refreshFiles();
        setTimeout(()=>{item.style.opacity='0';item.style.transition='opacity .4s';setTimeout(()=>item.remove(),400)},2500);
      } else {
        bar.classList.add('error');
        pctEl.textContent = 'Upload failed';
        toast('Failed to upload ' + file.name, 'error');
      }
    });

    xhr.addEventListener('error', ()=>{
      bar.classList.add('error');
      pctEl.textContent = 'Network error';
      toast('Network error uploading ' + file.name, 'error');
    });

    xhr.open('POST', '/upload');
    xhr.send(fd);
  }

  function formatSpeed(bytesPerSec){
    if(bytesPerSec >= 1048576) return (bytesPerSec/1048576).toFixed(1) + ' MB/s';
    if(bytesPerSec >= 1024) return (bytesPerSec/1024).toFixed(0) + ' KB/s';
    return bytesPerSec.toFixed(0) + ' B/s';
  }

  // ---- File list ----
  function refreshFiles(){
    fetch('/files')
      .then(r=>r.json())
      .then(files=>{
        fileCount.textContent = files.length;
        if(!files.length){
          fileList.innerHTML = '<div class="empty-state">No files yet — upload something!</div>';
          return;
        }
        fileList.innerHTML = files.map(f=>`
          <div class="file-card">
            <div class="file-info">
              <div class="name" title="${escHtml(f.name)}">${escHtml(f.name)}</div>
              <div class="details">${escHtml(f.size)} · ${escHtml(f.modified)}</div>
            </div>
            <div class="file-actions">
              <a class="btn btn-dl" href="/download/${encodeURIComponent(f.name)}" download>⬇ Download</a>
              <button class="btn btn-del" onclick="deleteFile('${escJs(f.name)}')">✕ Delete</button>
            </div>
          </div>
        `).join('');
      })
      .catch(()=>toast('Could not load file list','error'));
  }

  window.deleteFile = function(name){
    if(!confirm('Delete "'+name+'"?')) return;
    fetch('/delete/'+encodeURIComponent(name),{method:'DELETE'})
      .then(r=>{
        if(r.ok){ toast(name+' deleted'); refreshFiles(); }
        else toast('Failed to delete '+name,'error');
      })
      .catch(()=>toast('Network error','error'));
  };

  function escHtml(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
  function escJs(s){return s.replace(/\\/g,'\\\\').replace(/'/g,"\\'")}

  // Initial load
  refreshFiles();
})();
</script>
</body>
</html>"""


@app.route("/")
def index():
    return HTML_PAGE.replace("{{ hostname }}", get_hostname())


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

def graceful_shutdown(sig, frame):
    print("\n\n🛑 Shutting down gracefully…")
    sys.exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, graceful_shutdown)
    signal.signal(signal.SIGTERM, graceful_shutdown)

    os.makedirs(UPLOAD_DIR, exist_ok=True)

    local_ip = get_local_ip()
    hostname = get_hostname()

    url = f"http://{local_ip}:{PORT}"

    print()
    print("  ┌────────────────────────────────────────────┐")
    print("  │      File Transfer Server Running          │")
    print("  ├────────────────────────────────────────────┤")
    print("  │                                            │")
    print("  │  Open this URL on your other device:       │")
    print(f"  │    {url:<40s}│")
    print("  │                                            │")
    print(f"  │  Host: {hostname:<36s}│")
    print("  │  Files saved to: ./received_files/         │")
    print("  │                                            │")
    print("  └────────────────────────────────────────────┘")
    print()

    app.run(
        host="0.0.0.0",
        port=PORT,
        threaded=True,
        debug=False,
    )
