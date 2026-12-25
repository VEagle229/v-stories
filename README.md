# V Stories — AI Hindi Story-to-Video App (Phone APK, Tablet & Laptop)

Zero-clutter AI studio jo tumhari Hindi kahani ko **1080p animated MP4** (V Stories Village HD & Dream Toon Royal style) mein convert karta hai — poori rendering free cloud server par hoti hai taaki phone 100% cool aur safe rahe.

## Step-by-Step Deployment (Sirf 10 Minute — Zero Coding)

### Part A: Free Cloud Backend (Hugging Face Spaces)
1. [huggingface.co/new-space](https://huggingface.co/new-space) kholo aur login karo.
2. **Space name:** `v-stories-backend` likho.
3. **Select Space SDK:** **Docker** chuno → Template: **Blank** → Hardware: **CPU basic (Free)**.
4. **Create Space** dabao.
5. Space khulne par **Files** tab par jao → **Add file → Upload files** dabao.
6. Is ZIP ke andar **`backend/`** folder ke andar ki saari files (`Dockerfile`, `requirements.txt`, `main.py`, aur poora `services/` folder) upload karke **Commit changes to main** dabao.
7. 3–4 minute mein Space **Running** ho jayega. Top-right `...` menu → **Embed this Space** se direct URL copy karo (format: `https://<tumhara-username>-v-stories-backend.hf.space`).

### Part B: Auto-Build `V-Stories.apk` (GitHub)
1. [github.com/new](https://github.com/new) par jao → Repository name: `v-stories` → **Create repository**.
2. Is ZIP ko unzip karke iske andar ki saari files (`app/`, `backend/`, `.github/`, `README.md`) apne GitHub repo mein upload/push kar do.
3. Repo ke upar **Actions** tab par click karo → **Build V Stories APK & Web** workflow khud chal jayega (~4 minute lagenge).
4. Green tick ✅ aane par workflow par click karo → neeche **Artifacts** mein **`V-Stories-APK`** par click karke **`V-Stories.apk`** download karo aur apne phone/tablet mein install kar lo!

### Part C: 1-Time App Setup
1. Phone mein **V Stories** app kholo → top-right **⚙️ Settings** dabao.
2. Apna **Hugging Face Backend URL** aur apni save ki hui **8 API Keys + Cloudflare Account ID** paste karke **Save Keys** dabao.
3. Done! Ab bas apni Hindi kahani paste karo, style chuno aur **Generate 1080p Video** dabao.
