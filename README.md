# 📖 Lingua — PDF Book Translator

> Translate entire PDF books from any language to English — free, online, no install needed.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy)

---

## 🚀 How to get it live in ~5 minutes

You need two free accounts: **GitHub** (to store the code) and **Render** (to host it).

---

### Step 1 — Get a free DeepL API key

1. Go to **https://www.deepl.com/pro-api**
2. Click **"Get started free"** (no credit card needed)
3. Sign up and go to your account page → **API Keys**
4. Copy your key — it ends with `:fx`  
   Example: `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx:fx`

> Keep this key handy — you'll need it in Step 4.

---

### Step 2 — Put the code on GitHub

1. Go to **https://github.com** and sign up for a free account (skip if you have one)
2. Click the **+** button (top right) → **New repository**
3. Name it `lingua-translator`, set it to **Public**, click **Create repository**
4. On the next page, click **"uploading an existing file"**
5. **Drag and drop ALL the files** from the zip you downloaded into the upload area:
   - `app.py`
   - `Dockerfile`
   - `render.yaml`
   - `requirements.txt`
   - `start.sh`
   - The `templates/` folder (drag the whole folder)
6. Click **Commit changes**

---

### Step 3 — Deploy to Render

1. Go to **https://render.com** and sign up for a free account
2. Click **"New +"** → **"Web Service"**
3. Click **"Connect a repository"** → select your `lingua-translator` repo
4. Render will auto-detect the Dockerfile. Confirm these settings:
   - **Name:** `lingua-translator` (or anything you like)
   - **Region:** Choose closest to you
   - **Branch:** `main`
   - **Runtime:** Docker ✅ (auto-detected)
   - **Plan:** Free ✅
5. Click **"Create Web Service"**

---

### Step 4 — Add your DeepL key

1. In your Render dashboard, go to your service → **"Environment"** tab
2. Click **"Add Environment Variable"**
3. Set:
   - **Key:** `DEEPL_API_KEY`
   - **Value:** paste your DeepL key (the one ending in `:fx`)
4. Click **Save Changes** — Render will redeploy automatically

---

### Step 5 — Get your link ✅

1. Wait ~2–3 minutes for the first deploy to finish (you'll see "Live" in green)
2. Your app URL is shown at the top of the Render dashboard  
   Example: `https://lingua-translator.onrender.com`
3. **Share that link with anyone** — no install, no Python, works in any browser!

---

## ⚠️ Free tier limitations

| Limitation | Details |
|---|---|
| **Sleeps after 15 min idle** | First visit after sleep takes ~30 seconds to wake up |
| **Max file size** | 100MB |
| **Disk is temporary** | Downloaded files are deleted when the server restarts — download immediately |
| **DeepL free quota** | 500,000 characters/month (~1–2 full books) |

---

## 🔄 How to update the app later

If you ever want to update the code:
1. Go to your GitHub repo
2. Click on the file you want to update → click the pencil icon to edit
3. Save the changes — Render will **automatically redeploy** within ~2 minutes

---

## 🖥️ Running locally (optional)

If you want to run it on your own computer instead:

```bash
bash start.sh
# then open http://localhost:5000
```
