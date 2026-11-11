"""CLI commands (typer)."""

import getpass

import typer
from sqlalchemy.orm import Session

from app.core.database import get_session_local
from app.core.security import hash_password
from app.models.user import User
from app.repositories.user_repository import UserRepository

app = typer.Typer()


@app.command("create-user")
def create_user(
    username: str = typer.Option(..., "--username", help="Operator username"),
) -> None:
    """Seed one operator user; refuses to overwrite an existing username (S1)."""
    password = getpass.getpass("Password: ")

    db: Session = get_session_local()()
    try:
        repo = UserRepository(db)
        if repo.get_by_username(username) is not None:
            typer.echo(f"User '{username}' already exists; refusing to overwrite.")
            raise typer.Exit(code=1)

        user = User(username=username, hashed_password=hash_password(password))
        db.add(user)
        db.commit()
        typer.echo(f"Created user '{username}'.")
    finally:
        db.close()


if __name__ == "__main__":
    app()
