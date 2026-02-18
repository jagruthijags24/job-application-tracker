# Put Your Job Tracker Online – Simple Steps

You don’t need to know how it works. Just follow these steps in order.

---

## Step 1: Put your project on GitHub

1. Go to **https://github.com** and sign in (or create an account).
2. Click the **+** at the top right → **New repository**.
3. Name it something like **job-tracker**. Click **Create repository**.
4. On your computer, open a terminal in your project folder:  
   `c:\Users\hp\Downloads\job application tracker`
5. Run these one by one (replace YOUR_USERNAME and YOUR_REPO with your GitHub username and repo name):

   ```
   git init
   git add .
   git commit -m "First commit"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
   git push -u origin main
   ```

   If it asks for login, use your GitHub username and a **Personal Access Token** (not your normal password). You can create a token at: GitHub → Settings → Developer settings → Personal access tokens.

---

## Step 2: Put the app on Render

1. Go to **https://render.com** and sign up. Choose **Sign up with GitHub**.
2. Click **New +** → **Web Service**.
3. Find your **job-tracker** repo and click **Connect**.
4. Leave most things as they are. Only set:
   - **Build Command:** type: `pip install -r requirements.txt`
   - **Start Command:** type: `gunicorn app:app`
5. Click **Advanced**.
6. Under **Environment Variables**, click **Add Environment Variable**:
   - **Key:** `GMAIL_CREDENTIALS_JSON`  
   - **Value:** Open your `credentials.json` file (in the job tracker folder) in Notepad, select all (Ctrl+A), copy, and paste here.
7. Click **Create Web Service**.
8. Wait a few minutes. When it says “Live”, copy the link (like `https://job-application-tracker-xxxx.onrender.com`). That is your app online.

---

## Step 3: Tell Google where to send people after login

1. Go to **https://console.cloud.google.com**.
2. Open your project (the one you used for Gmail).
3. Go to **APIs & Services** → **Credentials**.
4. Click your **OAuth 2.0 Client** (the one you use for this app).
5. Under **Authorized redirect URIs**, click **+ ADD URI**.
6. Paste your Render link, and at the end add: `/auth/gmail/callback`  
   Example: `https://job-application-tracker-xxxx.onrender.com/auth/gmail/callback`
7. Click **Save**.

---

## Done

Open your Render link in the browser. Click **Sync from Gmail**. It will send you to Google to sign in; after you allow, you’ll come back to the app and it will work.

---

**If you get stuck:** say which step you’re on (1, 2, or 3) and what you see on the screen (or the error message), and we can fix it step by step.
