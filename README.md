# Health Connect

A student project prototype for helping users understand selected medical-report readings and track BP and blood-sugar values.

## Features
- Upload PDF, JPG and PNG reports.
- Extract text from text-based PDFs and, when Tesseract is installed, images.
- Detect a limited set of BP and glucose formats.
- Produce a plain-language, rule-based overview.
- Translate the generated summary into English, Kannada, Hindi, Telugu, Tamil or Malayalam.
- Manually record BP and blood sugar.
- View saved history and line charts.
- SQLite database; responsive layout.

## Requirements
- Python 3.10+
- Internet connection for CDN chart library and online translation.
- For image OCR: install the Tesseract OCR application separately and make sure `tesseract` is on PATH.

## Run on Windows (VS Code terminal)
1. Extract the ZIP.
2. Open the `health_connect` folder in VS Code.
3. Create a virtual environment:
   ```bash
   python -m venv venv
   ```
4. Activate it:
   ```bash
   venv\\Scripts\\activate
   ```
5. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
6. Start the website:
   ```bash
   python app.py
   ```
7. Open `http://127.0.0.1:5000` in your browser.

## Important limitations
This is a working educational prototype, not a clinically validated AI medical system. Its extraction rules only recognize a few common BP and glucose text patterns. Scanned PDFs are not OCR-processed in this starter version. Lab reference ranges vary by lab, age, test type and clinical context. The app must not diagnose, recommend medication changes, or replace a healthcare professional.

The included summary engine is transparent rule-based logic, not a generative AI model. Translation uses an online translation service and requires internet access. Do not upload real patient information to a public deployment without consent, secure authentication, encryption, access controls, retention policies and appropriate privacy/legal review.

Before public deployment:
- Set a strong `SECRET_KEY` environment variable.
- Turn off Flask debug mode.
- Add login and per-user data isolation.
- Configure HTTPS, secure file storage, backups and file scanning.
- Validate extraction and clinical content with qualified healthcare professionals.


## Deploy to GitHub + Render (persistent SQLite and uploads)

1. Push this entire project folder to a GitHub repository. Do not commit medical reports, database files, `.env` files, or patient information.
2. In Render, choose **New + → Blueprint** and connect the GitHub repository containing `render.yaml`.
3. Review the Blueprint and deploy. It configures a persistent disk mounted at `/var/data`, with SQLite and uploaded reports stored there.
4. Render generates a `SECRET_KEY` automatically. Keep it private.
5. Open the Render URL after deployment.

**Hosting cost note:** this Blueprint uses Render's `starter` web service plan because persistent disks are not available on the free web-service plan. Check current Render pricing before deploying. The persistent disk is required for this SQLite-based setup; without it, database and uploaded-file changes can disappear on redeploy/restart.

**Important limitations before real-world use:** This prototype has no login or per-user data separation. All users share one dashboard and report history. Do not use real patient data or present it as a production medical service. Add authentication, authorization, encryption, secure file handling, audit logging, backups, consent, and clinical validation before real patient deployment.
