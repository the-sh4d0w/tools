"""Check if mods in a Modrinth collection is available for a version of Minecraft."""

import importlib.metadata
import json
import pathlib
import sys
import typing
import urllib.parse

import bs4
import click
import requests
import rich.console
import rich.progress


PROJECT_NAME = "modcheck"


def project_version(project_name: str) -> str | None:
    """Get the project version."""
    try:
        return importlib.metadata.version(project_name)
    except importlib.metadata.PackageNotFoundError:
        return None


@click.command()
@click.version_option(version=project_version(PROJECT_NAME), prog_name=PROJECT_NAME)
@click.option("--loader", "-l", type=str, help="Mod loader to check for.")
@click.option("--download", "-d", is_flag=True,
              help="Download mods into current directory if available.")
@click.argument("collection", type=str, help="ID of the Modrinth collection.")
@click.argument("mc-version", type=str, help="The Minecraft version ro check for.")
def main(collection: str, mc_version: str, loader: typing.Optional[str],
         download: typing.Optional[bool]) -> None:
    """Check if mods in a Modrinth collection is available for a version of Minecraft."""
    console: rich.console.Console = rich.console.Console(highlight=False)
    available_count: int = 0
    download_count: int = 0
    download_dir: pathlib.Path = pathlib.Path.cwd()

    # download check workdir
    if download and not loader:
        console.print("[red]Error: Download option needs loader "
                      "to be specified.[/]")
        sys.exit(1)

    # get collection website and parse
    content: str = requests.get(f"https://modrinth.com/collection/{collection}",
                                timeout=10).text
    soup: bs4.BeautifulSoup = bs4.BeautifulSoup(content,
                                                features="html.parser")
    collection_title: str = typing.cast(bs4.Tag, soup.select_one("h1")).text
    mod_amount: int = int(typing.cast(bs4.Tag,
                                      soup.select_one("span > span > span")).text)
    console.print(f"Collection [green]{collection_title}[/] contains "
                  f"[yellow]{mod_amount}[/] mods.")

    # iterate through mods and get API info
    colours: list[str] = ["white", "bright_white"]
    for num, mod_link in enumerate(rich.progress.track(soup.select(
            "div > a.rounded-xl.no-outline.no-click-animation.custom-focus-indicator"),
            description=f"Checking if mods are available for [yellow]{mc_version}[/]...",
            transient=True, console=console)):
        mod_slug: str = typing.cast(str, mod_link.get("href")).split("/")[-1]
        title: str = requests.get(f"https://api.modrinth.com/v2/project/{mod_slug}",
                                  timeout=10).json()["title"]
        data = requests.get(f"https://api.modrinth.com/v2/project/{mod_slug}/version",
                            params={"game_versions": json.dumps([mc_version])}
                            | {"loaders": json.dumps([loader])} if loader else {},
                            timeout=10).json()
        available: bool = len(data) != 0
        status: str = "✔" if available else "❌"
        available_count += available
        console.print(f"[{colours[num % 2]}]{title}[/]"
                      f"{status:>{(console.width-len(title)-1)}}")
        if available and download:
            download_link: str = urllib.parse.unquote(
                data[0]["files"][0]["url"])
            pathlib.Path(download_dir, pathlib.Path(download_link).name).write_bytes(
                requests.get(download_link, timeout=60).content)
            download_count += 1

    loader_text: str = "" if loader is None else f" and loader [bright_cyan]{loader}[/]"
    console.print(f"[yellow]{available_count}[/] of [yellow]{mod_amount}[/] mods "
                  f"([green]{available_count/mod_amount:.0%}[/]) are available for "
                  f"Minecraft version [green]{mc_version}[/]"
                  f"{loader_text}.")
    if download_count != 0:
        console.print(f"[yellow]{download_count}[/] mods have been downloaded "
                      f"to {download_dir}.")
