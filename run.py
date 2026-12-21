import os

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    # отладку включать только у себя на компьютере
    app.run(debug=os.environ.get("DEBUG") == "1")
