from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Depends, status
from fastapi.security import OAuth2PasswordBearer
from fastapi.middleware.cors import CORSMiddleware
from database import (
    get_games,
    get_game_by_id,
    get_game_by_rawg_id,
    get_game_stats,
    add_game,
    update_game_status,
    update_game_notes,
    update_game_details,
    delete_game,
    initialize_db,
    get_user_by_email,
    get_user_by_id
)
from security import register_user, verify_password
from auth import create_access_token, verify_access_token
from pydantic import BaseModel, Field, EmailStr
from typing import Literal
from datetime import date
import sqlite3
import psycopg
import os
import requests
from dotenv import load_dotenv

load_dotenv()

RAWG_API_KEY = os.getenv("RAWG_API_KEY")
RAWG_API_URL = "https://api.rawg.io/api/games"


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_db()
    yield


app = FastAPI(
    title="Game Backlog Tracker API",
    description="An API for managing your personal video game backlog.",
    version="1.0.0",
    lifespan=lifespan,
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "https://game-backlog-tracker-five.vercel.app",
]

frontend_url = os.getenv("FRONTEND_URL")

if frontend_url:
    allowed_origins.append(frontend_url.rstrip("/"))


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GameCreate(BaseModel):
    rawg_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=200)
    released: date | None = None
    rating: float | None = Field(default=None, ge=0, le=5)
    image_url: str | None = None


class GameStatusUpdate(BaseModel):
    status: Literal[
        "Want to Play",
        "Playing",
        "Completed",
        "Dropped",
    ]


class GameNotesUpdate(BaseModel):
    notes: str = Field(max_length=2000)


class GameDetailsUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    released: date | None = None
    rating: float | None = Field(default=None, ge=0, le=5)


class UserRegister(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = verify_access_token(token)
    if payload is None:
        raise credentials_exception

    sub = payload.get("sub")
    if sub is None:
        raise credentials_exception

    try:
        user_id = int(sub)
    except (TypeError, ValueError):
        raise credentials_exception

    if user_id <= 0:
        raise credentials_exception

    user = get_user_by_id(user_id)
    if user is None:
        raise credentials_exception

    return user


@app.get("/")
def home():
    return {"message": "Welcome to Game Backlog Tracker API!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/games")
def list_games(
    current_user=Depends(get_current_user),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="name"),
    sort_order: str = Query(default="asc"),
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    games = get_games(current_user["id"])

    if search is not None:
        search_term = search.strip().lower()

        if search_term:
            games = [
                game
                for game in games
                if search_term in game["name"].lower()
            ]

    valid_sort_fields = ["id", "name", "rating", "released"]
    valid_sort_orders = ["asc", "desc"]

    if sort_by not in valid_sort_fields:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid sort field: {sort_by}",
        )

    if sort_order.lower() not in valid_sort_orders:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid sort order: {sort_order}",
        )

    if status is not None:
        valid_statuses = [
            "Want to Play",
            "Playing",
            "Completed",
            "Dropped",
        ]

        matching_status = next(
            (
                valid_status
                for valid_status in valid_statuses
                if valid_status.lower() == status.lower()
            ),
            None,
        )

        if matching_status is None:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid status: {status}",
            )

        games = [
            game
            for game in games
            if game["status"] == matching_status
        ]

    total = len(games)

    if sort_order.lower() == "desc":
        games = sorted(
            games,
            key=lambda game: (
                game[sort_by] is None,
                game[sort_by] if game[sort_by] is not None else 0
            ),
        )

        games = sorted(
            games,
            key=lambda game: (
                game[sort_by] is not None,
                game[sort_by] if game[sort_by] is not None else 0
            ),
            reverse=True,
        )

    else:
        games = sorted(
            games,
            key=lambda game: (
                game[sort_by] is None,
                game[sort_by] if game[sort_by] is not None else 0
            ),
        )

    paginated_games = games[offset:offset + limit]

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "games": paginated_games,
    }


@app.get("/games/search")
def search_games_api(query: str):
    if not query.strip():
        raise HTTPException(
            status_code=422,
            detail="Search query cannot be empty.",
        )

    if not RAWG_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="RAWG API key is not configured.",
        )

    params = {
        "key": RAWG_API_KEY,
        "search": query.strip(),
        "page_size": 5,
    }

    try:
        response = requests.get(
            RAWG_API_URL,
            params=params,
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()

    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=504,
            detail="RAWG request timed out.",
        )

    except requests.exceptions.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to RAWG.",
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="RAWG returned invalid data.",
        )

    return [
        {
            "rawg_id": game["id"],
            "name": game.get("name", "Unknown title"),
            "released": game.get("released"),
            "rating": game.get("rating"),
            "image_url": game.get("background_image"),
        }
        for game in data.get("results", [])
    ]


@app.get("/games/stats")
def game_stats(current_user=Depends(get_current_user)):
    return get_game_stats(current_user["id"])


@app.get("/games/{game_id}")
def get_game(game_id: int, current_user=Depends(get_current_user)):
    game = get_game_by_id(game_id, current_user["id"])

    if not game:
        raise HTTPException(
            status_code=404,
            detail=f"Game with ID {game_id} not found.",
        )

    return game


@app.post("/games", status_code=201)
def create_game(game: GameCreate, current_user=Depends(get_current_user)):
    existing_game = get_game_by_rawg_id(game.rawg_id, current_user["id"])

    if existing_game:
        raise HTTPException(
            status_code=409,
            detail="This game is already in your backlog.",
        )

    try:
        game_id = add_game(
            rawg_id=game.rawg_id,
            name=game.name.strip(),
            released=(
                game.released.isoformat()
                if game.released
                else None
            ),
            rating=game.rating,
            image_url=game.image_url,
            user_id=current_user["id"],
        )
    except (sqlite3.IntegrityError, psycopg.IntegrityError):
        raise HTTPException(
            status_code=409,
            detail="This game is already in your backlog.",
        )

    return {
        "id": game_id,
        "rawg_id": game.rawg_id,
        "name": game.name.strip(),
        "released": game.released.isoformat() if game.released else None,
        "rating": game.rating,
        "status": "Want to Play",
        "notes": "",
        "image_url": game.image_url,
    }


@app.patch("/games/{game_id}")
def update_status(game_id: int, update: GameStatusUpdate, current_user=Depends(get_current_user)):
    updated = update_game_status(game_id, update.status, current_user["id"])

    if not updated:
        raise HTTPException(
            status_code=404,
            detail=f"Game with ID {game_id} not found.",
        )

    return {
        "id": game_id,
        "status": update.status,
        "message": "Game status updated successfully.",
    }


@app.patch("/games/{game_id}/notes")
def update_notes(game_id: int, update: GameNotesUpdate, current_user=Depends(get_current_user)):
    updated = update_game_notes(game_id, update.notes, current_user["id"])

    if not updated:
        raise HTTPException(
            status_code=404,
            detail=f"Game with ID {game_id} not found.",
        )

    return {
        "id": game_id,
        "notes": update.notes,
        "message": "Game notes updated successfully.",
    }


@app.patch("/games/{game_id}/details")
def update_game_details_endpoint(
    game_id: int,
    details: GameDetailsUpdate,
    current_user=Depends(get_current_user),
):
    updates = details.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=422,
            detail="At least one field must be provided",
        )

    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()

        if not updates["name"]:
            raise HTTPException(
                status_code=422,
                detail="Game name cannot be empty",
            )

    updated = update_game_details(game_id, updates, current_user["id"])

    if not updated:
        raise HTTPException(
            status_code=404,
            detail="Game not found",
        )

    return {
        "message": "Game details updated successfully",
        "game": get_game_by_id(game_id, current_user["id"]),
    }


@app.delete("/games/{game_id}")
def remove_game(game_id: int, current_user=Depends(get_current_user)):
    deleted = delete_game(game_id, current_user["id"])

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"Game with ID {game_id} not found.",
        )

    return {"message": f"Game {game_id} deleted successfully."}


@app.post("/register", status_code=201)
def register(user: UserRegister):
    try:
        user_id = register_user(
            username=user.username,
            email=user.email,
            password=user.password,
        )
    except (sqlite3.IntegrityError, psycopg.errors.UniqueViolation):
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists.",
        )

    return {
        "id": user_id,
        "username": user.username,
        "email": str(user.email),
    }


@app.post("/login")
def login(user: UserLogin):
    db_user = get_user_by_email(user.email)

    if db_user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    if not verify_password(user.password, db_user["hashed_password"]):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    access_token = create_access_token(db_user["id"])
    # Bearer-token authentication and will be useful when we connect the React frontend.
    return {"access_token": access_token,
            "token_type": "bearer",
            }


@app.get("/auth/me")
def get_me(current_user=Depends(get_current_user)):
    return {
        "id": current_user["id"],
        "username": current_user["username"],
        "email": current_user["email"],
    }
