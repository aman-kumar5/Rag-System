# LawLens Backend

This is the backend for LawLens, an explainable AI legal-intelligence platform.

## Setup Instructions

1.  **Create a Virtual Environment:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows: venv\Scripts\activate
    ```

2.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Environment Variables:**
    Copy `.env.example` to `.env` and fill in your Gemini API keys.
    ```bash
    cp .env.example .env
    ```

4.  **Run the Server:**
    Start the FastAPI server with auto-reload:
    ```bash
    uvicorn app.main:app --reload
    ```
    The API will be available at `http://127.0.0.1:8000`. You can view the interactive documentation at `http://127.0.0.1:8000/docs`.

5.  **Run Tests:**
    Execute the test suite using pytest:
    ```bash
    pytest
    ```
