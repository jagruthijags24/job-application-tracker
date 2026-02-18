# Deploying Job Application Tracker

## Netlify vs this app

**Netlify** hosts **static sites** (HTML/CSS/JS) and **serverless functions**. It does **not** run a long‑running server.

This app is a **Flask server** that:
- Runs all the time
- Uses Gmail OAuth, SQLite, and a 2‑hour sync

So **you cannot deploy this app to Netlify**. Use **Render** (or another host that runs servers) instead.

---

## Deploy to Render (correct steps)

### 1. Push code to GitHub

- Create a new repo on GitHub.
- In your project folder:
  ```bash
  git init
  git add .
  git commit -m "Initial commit"
  git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
  git push -u origin main
  ```
- Do **not** commit `token.json`, `.env`, or `credentials.json` (they are in `.gitignore`).

### 2. Create the Web Service on Render

1. Go to **https://dashboard.render.com** and sign up (e.g. with GitHub).
2. Click **New** → **Web Service**.
3. Connect your GitHub account if needed, then select the repo for this project.
4. Use these settings:
   - **Name:** `job-application-tracker` (or any name).
   - **Region:** choose one close to you.
   - **Branch:** `main` (or the branch you use).
   - **Runtime:** **Python 3**.
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
5. Click **Advanced** and add **Environment Variables**:
   - `OPENAI_API_KEY` = your OpenAI API key (optional; leave blank if you don’t use it).
   - `GMAIL_CREDENTIALS_JSON` = the **entire contents** of your local `credentials.json` (one line; copy the full JSON from the file).
   - (Optional) `RENDER` = `true` — Render may set this automatically; if Gmail auth doesn’t redirect, set it manually.
6. Click **Create Web Service**.

Render will build and deploy. Your app URL will look like:  
`https://job-application-tracker-xxxx.onrender.com`

### 3. Set the Gmail OAuth redirect URI in Google Cloud

1. Open **Google Cloud Console** → your project → **APIs & Services** → **Credentials**.
2. Open your **OAuth 2.0 Client ID** (Desktop or Web application).
3. Under **Authorized redirect URIs** click **Add URI** and add:
   - `https://YOUR-RENDER-URL.onrender.com/auth/gmail/callback`  
   Replace `YOUR-RENDER-URL` with your actual Render service URL (e.g. `job-application-tracker-xxxx`).
4. Save.

### 4. Link Gmail on the deployed app

1. Open your Render app URL in the browser.
2. Click **Sync from Gmail**.
3. You will be redirected to Google to sign in and allow access.
4. After you allow, you are sent back to the app. Gmail is then linked for that instance.
5. Click **Sync from Gmail** again to sync your emails.

**Note:** On Render’s free tier, the app **spins down after ~15 minutes** of no use. The first request after that may take 30–60 seconds to wake up. The **token is stored on the server’s disk** and is **lost on every new deploy**; after a redeploy you must click **Sync from Gmail** again and go through the Google login once more.

### 5. Python version (optional)

The project includes a `.python-version` file set to `3.11.0`. Render will use it. To use another version, change that file or set the **PYTHON_VERSION** environment variable on Render (e.g. `3.12.0`).

---

## Summary

| If you want…              | Do this |
|---------------------------|--------|
| Put this app on the web   | Deploy to **Render** (steps above). |
| Use Netlify               | Use Netlify for **other** (static) sites. This app must run on a server (e.g. Render). |

---

## If something goes wrong

- **Build fails:** Check the Render build logs. Ensure `requirements.txt` and `app.py` are in the repo root.
- **“credentials.json not found”:** Add the full contents of `credentials.json` as the `GMAIL_CREDENTIALS_JSON` env var on Render.
- **Gmail redirect doesn’t work:** Confirm the redirect URI in Google Cloud is exactly  
  `https://YOUR-RENDER-URL.onrender.com/auth/gmail/callback` (no trailing slash).
- **App sleeps:** On the free tier, the service spins down when idle; the first load after that will be slow.
