# MediGuard

MediGuard is a powerful, AI-driven application for checking drug interactions. Upload a photo of your medicine or type its name to get instant analysis on potential interactions with your current medications.

## Features

-   **AI-Powered Analysis**: Uses advanced GNN models to predict interactions.
-   **Photo Recognition**: Upload images of medicine packaging for automatic identification (OCR).
-   **Interaction Checking**: Checks against a comprehensive database of drug interactions.
-   **Personalized Dashboard**: Manage your current medications and see potential conflicts.
-   **Responsive Design**: Works seamlessly on desktop and mobile devices.

## Setup & Installation

### Prerequisites

-   Python 3.8+
-   Node.js (optional, for frontend dev)
-   MongoDB (running locally or remote URI)

### Backend Setup

1.  Navigate to the backend directory:
    ```bash
    cd backend
    ```
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Copy `.env.example` to `.env` and fill in your own values (MongoDB URI, Secret Key, OpenRouter API key, etc.). **Never commit `.env`.**
4.  Start the server:
    ```bash
    uvicorn app.main:app --reload
    ```
    The backend will run on `http://localhost:8000`.

### Frontend Setup

The frontend is served statically by the backend in this configuration.
-   Access the application at `http://localhost:8000`.

## Usage

1.  **Register/Login**: Create an account or log in to access your dashboard.
    > ⚠️ **Security warning — Demo Mode is active.** The login endpoint
    > (`backend/app/routes/auth.py`, `login()`) currently accepts **any
    > password** for an existing email; the password check is intentionally
    > bypassed for demonstration purposes. This is **insecure and must not be
    > used in production**. Re-enable the commented-out `verify_password` check
    > before deploying with real users.
2.  **Add Medications**:
    -   **Upload Photo**: Click "Upload Photo" and select an image of your medicine.
    -   **Type Name**: Click "Type Name" and enter the medicine name (e.g., "Aspirin").
3.  **Check Interactions**: The app will analyze the new medicine against your existing list and report any interactions (High, Medium, Low risk).
4.  **Manage List**: Add safe medicines to your list for future checks.

## Tech Stack

-   **Backend**: FastAPI, Python, PyTorch (GNN), MongoDB
-   **Frontend**: HTML5, CSS3 (Custom), JavaScript (Vanilla)
-   **AI/ML**: Graph Neural Networks for interaction prediction, OCR for image recognition.

## Security Notes

-   **Demo login bypass**: The `/api/auth/login` endpoint currently ignores the
    password for existing users (see the warning under [Usage](#usage)).
    Re-enable the password verification before any real deployment.
-   **Secrets**: All credentials live in `backend/.env`, which is git-ignored.
    Use `backend/.env.example` as a template. If a key is ever committed by
    accident, rotate it immediately.
-   **Model & data files**: The GNN model (`.pt`) and the Indian Medicine
    Dataset are expected under a `Resources/` folder (see `backend/app/config.py`).
    These large binaries are git-ignored and must be obtained separately.

## License

[MIT License](LICENSE)
