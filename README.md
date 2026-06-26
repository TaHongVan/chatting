# Chat Video Studio

Website Python/Flask de tao video hieu ung chat tu prompt, anh chup man hinh chat, nen tuy chinh va giong doc theo tung nhan vat.

## Chay du an

```powershell
pip install -r requirements.txt
python app.py
```

Mo `http://127.0.0.1:5000`.

## Cau hinh Gemini / OmniVoice / TTS

Tao file `.env` hoac set bien moi truong:

```powershell
$env:GEMINI_API_KEY="YOUR_API_KEY"
$env:GEMINI_MODEL="gemini-omni"
$env:GEMINI_TTS_MODEL="gemini-3.1-flash-tts-preview"
python app.py
```

Neu `gemini-omni` chua duoc key/provider cua ban ho tro qua endpoint public, app se fallback sang `gemini-3.5-flash` khi doc anh chat. Rieng giong doc dung model TTS vi Gemini TTS la endpoint rieng cho audio.

## Dung OmniVoice de doc hoi thoai nhan vat

Repo OmniVoice da duoc clone vao:

```text
OmniVoice/
```

De cai OmniVoice trong moi truong Python hien tai:

```powershell
cd OmniVoice
pip install torch==2.8.0+cu128 torchaudio==2.8.0+cu128 --extra-index-url https://download.pytorch.org/whl/cu128
pip install -e .
cd ..
```

Neu may khong co NVIDIA/CUDA, xem README trong `OmniVoice/` de chon ban PyTorch phu hop. Lan chay dau tien OmniVoice se tai model `k2-fsa/OmniVoice` tu HuggingFace, nen can mang va dung luong dia con trong.

Bat OmniVoice cho giong doc bang `.env`:

```powershell
$env:TTS_PROVIDER="omnivoice"
$env:OMNIVOICE_MODEL="k2-fsa/OmniVoice"
$env:OMNIVOICE_DEVICE="cuda:0"
$env:OMNIVOICE_LANGUAGE="vi"
$env:OMNIVOICE_NUM_STEP="16"
$env:OMNIVOICE_SPEED="1.0"
python app.py
```

Neu chay CPU, co the dat `OMNIVOICE_DEVICE="cpu"`, nhung toc do se cham. Neu de trong `OMNIVOICE_DEVICE`, OmniVoice se tu chon thiet bi tot nhat.

Voi voice cloning theo tung nhan vat, dat file mau 3-10 giay va transcript qua bien moi truong. Ten bien duoc tao tu ten nhan vat viet hoa, ky tu la thay bang `_`.

```powershell
$env:OMNIVOICE_REF_AUDIO_CO_BA="D:\voices\co_ba.wav"
$env:OMNIVOICE_REF_TEXT_CO_BA="Em chao cac ban, hom nay minh se tu van cho ban."
```

Khi khong co `ref_audio`, app dung voice design cua OmniVoice dua tren cot `Ngu dieu` va `Ghi chu phong cach`.

## Doc anh chat bang Gemini

Trong giao dien, chon `Doc anh bang Gemini`, upload anh chup man hinh doan chat. App se trich xuat tin nhan, chia trai/phai, gan ten nguoi noi va do vao timeline de ban sua tiep hoac xuat video.

## Giong doc theo hoi thoai

Bat checkbox `Giong doc` khi xuat MP4. App se:

- Lay cac dong `Tin nhan` trong timeline.
- Bo qua `Dang go` va `Da xem` vi day la hieu ung hinh anh.
- Gan moi `Ten` nguoi noi mot voice/style rieng.
- Tao audio tu hoi thoai chat roi ghep vao video.

## Dinh dang prompt

Moi dong co the viet theo dang:

```text
0.0 | Khach | Em chao Co Ba!
1.1 | Co Ba | Chao em. Em can gi ha?
2.5 | Khach | Ben Co Ba co lop Xay Kenh Ban Hang cho nguoi moi khong a?
4.2 | Co Ba | (Dang go... 5 giay)
9.2 | Co Ba | Co em, de chi noi tro ly gui tin cho em.
```

Nguoi noi dau tien se nam ben trai, nguoi noi thu hai se nam ben phai. Ban co the sua cot `Ben` va cot `Ten` truc tiep trong bang.

## Cau truc thu muc

```text
chatting/
|-- app.py
|-- requirements.txt
|-- OmniVoice/
|-- chat_video_app/
|   |-- config.py
|   |-- routes.py
|   |-- services/
|   |   |-- audio_renderer.py
|   |   |-- gemini_reader.py
|   |   `-- video_renderer.py
|   |-- static/
|   |   |-- css/app.css
|   |   `-- js/app.js
|   `-- templates/index.html
|-- uploads/
`-- outputs/
```
