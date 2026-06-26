# Chay backend Flask tren Google Colab

Project nay la backend Flask. Colab khong mo port truc tiep ra internet, nen can dung tunnel nhu `cloudflared` hoac `ngrok`.

## Cach 1: Upload project len Google Drive

Nen copy cac muc sau len Google Drive:

```text
chatting/
|-- app.py
|-- requirements.txt
|-- .env
|-- chat_video_app/
|-- uploads/
|-- outputs/
`-- OmniVoice/          # chi can neu dung TTS_PROVIDER=omnivoice
```

Khong can upload:

```text
.venv/
__pycache__/
outputs/*.mp4
uploads/* file cu
```

Trong Colab, chay cac cell sau.

### 1. Mount Google Drive

```python
from google.colab import drive
drive.mount("/content/drive")
```

### 2. Di vao folder project

Sua duong dan cho dung vi tri ban dat project trong Drive.

```python
%cd /content/drive/MyDrive/chatting
```

### 3. Cai dependencies

```python
!pip install -r requirements.txt
```

Neu dung OmniVoice, can cai them OmniVoice theo README cua project. Tren Colab GPU, thuong can bat runtime GPU truoc:

```python
%cd /content/drive/MyDrive/chatting/OmniVoice
!pip install -e .
%cd /content/drive/MyDrive/chatting
```

### 4. Kiem tra file .env

Moi bien nen nam tren mot dong rieng:

```text
GEMINI_API_KEY=YOUR_API_KEY
TTS_PROVIDER=omnivoice
OMNIVOICE_LANGUAGE=vi
OMNIVOICE_NUM_STEP=16
```

Khong nen dua `.env` len GitHub public.

### 5. Chay Flask bang cloudflared

Cell nay se in ra mot public URL dang `https://...trycloudflare.com`.

```python
import subprocess
import time
import re

flask = subprocess.Popen(
    ["python", "app.py"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

!wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared
!chmod +x cloudflared

tunnel = subprocess.Popen(
    ["./cloudflared", "tunnel", "--url", "http://127.0.0.1:5000"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

for _ in range(120):
    line = tunnel.stdout.readline()
    print(line, end="")
    match = re.search(r"https://[-a-zA-Z0-9.]+trycloudflare.com", line)
    if match:
        print("\nPublic backend URL:", match.group(0))
        break
    time.sleep(0.2)
```

Neu cell dung lai thi server cung dung. De xem log Flask:

```python
for _ in range(20):
    print(flask.stdout.readline(), end="")
```

## Cach 2: Clone tu GitHub vao Colab

Neu ban dua project len GitHub private/public, trong Colab co the chay:

```python
!git clone YOUR_REPO_URL
%cd chatting
!pip install -r requirements.txt
```

Sau do chay lai buoc cloudflared o tren.

## Luu y quan trong

- Colab khong phu hop lam server chay 24/7. Session co the bi ngat.
- File trong `/content` mat khi runtime reset. De giu `uploads/outputs`, dat project trong Google Drive.
- Neu `.env` dang chua API key that, hay set bien moi truong truc tiep trong Colab thay vi upload `.env`.
- URL tunnel thay doi moi lan chay.
