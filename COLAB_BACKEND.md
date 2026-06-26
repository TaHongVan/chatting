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

Neu dung OmniVoice, can cai them OmniVoice vao dung Python runtime cua Colab. Tren Colab GPU, nen bat `Runtime > Change runtime type > T4 GPU` truoc.

Neu folder `OmniVoice/` chua co sau khi clone project, clone no:

```python
![ -d OmniVoice/omnivoice ] || git clone https://github.com/k2-fsa/OmniVoice.git OmniVoice
```

Sau do cai OmniVoice:

```python
!pip install -e OmniVoice
```

Kiem tra module da import duoc:

```python
!python -c "import omnivoice; print('OmniVoice OK:', omnivoice.__file__)"
```

Neu lenh tren bao `No module named 'omnivoice'`, nghia la Flask dang chay bang Python runtime chua cai OmniVoice, hoac folder `OmniVoice/` bi thieu khi clone/upload.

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

Truoc khi chay server, phai chac chan dang dung trong folder co file `app.py`:

```python
!pwd
!ls
```

Neu khong thay `app.py`, tim va `cd` vao dung folder:

```python
!find /content -name app.py
```

Vi du neu project nam o `/content/chatting`:

```python
%cd /content/chatting
```

Neu project nam trong Google Drive:

```python
%cd /content/drive/MyDrive/chatting
```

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

Chi mo URL `https://...trycloudflare.com`. Khong mo URL noi bo dang `172.28.x.x` vi day la IP ben trong runtime Colab va trinh duyet cua ban khong truy cap duoc truc tiep.

Neu cell dung lai thi server cung dung. De xem log Flask:

```python
for _ in range(20):
    print(flask.stdout.readline(), end="")
```

## Loi `172.28.0.12 took too long to respond`

Loi nay thuong xay ra khi ban bam vao link local/internal cua Colab thay vi tunnel URL.

Chay lai server bang cell nay va chi mo dong `Public backend URL`:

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

time.sleep(3)
print("Flask log dau tien:")
for _ in range(5):
    line = flask.stdout.readline()
    if not line:
        break
    print(line, end="")

!wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared
!chmod +x cloudflared

tunnel = subprocess.Popen(
    ["./cloudflared", "tunnel", "--url", "http://127.0.0.1:5000"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

for _ in range(180):
    line = tunnel.stdout.readline()
    print(line, end="")
    match = re.search(r"https://[-a-zA-Z0-9.]+trycloudflare.com", line)
    if match:
        print("\nPublic backend URL:", match.group(0))
        break
    time.sleep(0.2)
```

Neu khong thay public URL, kiem tra Flask co dang chay khong:

```python
!curl -I http://127.0.0.1:5000
```

Neu `curl` cung treo/loi, server Flask chua start thanh cong. Xem log:

```python
for _ in range(30):
    print(flask.stdout.readline(), end="")
```

## Cloudflare tunnel co link nhung khong len giao dien

Kiem tra theo thu tu nay.

### 1. Dung dung folder backend

```python
!pwd
!ls app.py chat_video_app
```

Neu lenh tren loi, ban chua o dung folder. Tim lai:

```python
!find /content -name app.py
```

### 2. Kiem tra Flask co tra HTML noi bo khong

Chay Flask nen:

```python
import subprocess, time

flask = subprocess.Popen(
    ["python", "app.py"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

time.sleep(5)
```

Kiem tra local:

```python
!curl -I http://127.0.0.1:5000/
```

Neu khong thay `HTTP/1.1 200 OK` hoac `HTTP/1.0 200 OK`, xem log:

```python
for _ in range(50):
    print(flask.stdout.readline(), end="")
```

### 3. Mo tunnel bang cloudflared

Chi chay buoc nay sau khi `curl` local da OK.

```python
import subprocess, time, re

!wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared
!chmod +x cloudflared

tunnel = subprocess.Popen(
    ["./cloudflared", "tunnel", "--url", "http://127.0.0.1:5000"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

for _ in range(180):
    line = tunnel.stdout.readline()
    print(line, end="")
    match = re.search(r"https://[-a-zA-Z0-9.]+trycloudflare.com", line)
    if match:
        print("\nPublic backend URL:", match.group(0))
        break
    time.sleep(0.2)
```

Neu link Cloudflare hien `502 Bad Gateway`, gan nhu chac chan Flask da bi dung hoac sai port. Chay lai `curl -I http://127.0.0.1:5000/` va doc log Flask.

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
