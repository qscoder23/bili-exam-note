import typer

from app.cli.commands import app as cli_app

app = typer.Typer(name="bili-note", help="B站课程合集自动考研笔记生成系统")
app.add_typer(cli_app)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
