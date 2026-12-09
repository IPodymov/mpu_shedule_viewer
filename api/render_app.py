from pathlib import Path

from fastapi.staticfiles import StaticFiles
from import_schedule import DEFAULT_OUTPUT
from server import create_app

app = create_app(DEFAULT_OUTPUT)
app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))
