import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # отладку включать только у себя на компьютере
    app.run(debug=os.environ.get("DEBUG") == "1")
