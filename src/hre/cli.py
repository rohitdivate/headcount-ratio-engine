"""Command line interface."""

import json
from pathlib import Path

import pandas as pd
import typer

from hre import io
from hre.drift import drift as reconcile
from hre.export import html
from hre.run import demo as demo_run
from hre.run import run as execute

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False)
drivers = typer.Typer(no_args_is_help=True)
app.add_typer(drivers, name="drivers")


@app.command()
def demo(out: Path = Path("hre_demo_output")):
    """Generate and plan the synthetic portfolio, offline."""
    demo_run(out)
    typer.echo((out / "summary.md").read_text())


@app.command()
def run(
    inputs: Path = typer.Option(...),
    config: Path = typer.Option(...),
    out: Path = typer.Option(...),
    scenario: str = "all",
):
    """Run the planning engine and export the board pack."""
    execute(inputs, io.config(config), out, scenario)
    typer.echo((out / "summary.md").read_text())


@app.command()
def validate(inputs: Path = typer.Option(...)):
    """Check schemas, required values and FX coverage."""
    try:
        tables = io.inputs(inputs)
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e
    typer.echo("Valid. " + ", ".join(f"{len(v)} {k}" for k, v in tables.items()))


@app.command()
def scrub(
    source: Path = typer.Option(..., "--in"),
    out: Path = typer.Option(...),
    salt: str = typer.Option(None, envvar="HRE_SALT"),
    mapping: Path = typer.Option(None),
):
    """Remove personal fields and generate linkable IDs."""
    io.scrub(source, out, salt, mapping)


@app.command()
def report(run: Path = typer.Option(...)):
    """Regenerate an offline board report from an existing run."""
    if not (run / "exhibits.json").exists():
        raise typer.BadParameter(
            "Select a full run. For a quick estimate, repeat hre plan without --quick in a new folder."
        )
    html(json.loads((run / "exhibits.json").read_text()), run)


@app.command()
def drift(
    plan: Path = typer.Option(...),
    actuals: Path = typer.Option(...),
    closed_through: str = typer.Option(...),
    out: Path = typer.Option(...),
):
    """Attribute a closed period variance and re-plan remaining months."""
    try:
        reconcile(plan, actuals, closed_through, out)
    except (ValueError, OSError) as e:
        raise typer.BadParameter(str(e)) from e
    typer.echo((out / "summary.md").read_text())


@drivers.command()
def generate(
    driver: str = typer.Option(...),
    start: str = typer.Option(...),
    value: float = typer.Option(...),
    out: Path = typer.Option(...),
    months: int = 12,
    annual: float = 0,
    monthly: float = typer.Option(None),
    seasonality: str = "",
    scope: str = "",
):
    """Build a monthly driver series. Seasonality is twelve comma-separated factors."""
    seasons = list(map(float, seasonality.split(","))) if seasonality else None
    io.write(
        pd.DataFrame(
            io.generate(driver, start, value, months, annual, monthly, seasons, scope)
        ),
        out,
    )


@app.command()
def refresh(
    run: Path = typer.Option(..., help="Original folder containing run.json"),
    out: Path = typer.Option(..., help="New, empty destination"),
    workbook: Path = typer.Option(
        None, help="Edited workbook. Defaults to workforce.xlsx in the run."
    ),
):
    """Rebuild after changing Inputs columns F to I. Keep the prior run."""
    from hre.run import refresh as rebuild

    try:
        rebuild(run, workbook, out)
    except (OSError, ValueError) as e:
        raise typer.BadParameter(str(e)) from e
    typer.echo((out / "summary.md").read_text())


@app.command()
def template(out: Path = Path("starter.xlsx"), example: bool = False):
    """Create a blank guided intake, or a labelled synthetic example."""
    from hre.intake import template as create

    try:
        create(out, example)
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e
    typer.echo(f"Open {out} and follow Start here.")


@app.command()
def plan(
    workbook: Path = typer.Option(...),
    out: Path = typer.Option(...),
    quick: bool = False,
):
    """Plan the base case from the starter workbook. --quick skips the board pack."""
    from hre.intake import load
    from hre.run import build

    try:
        if out.exists() and any(out.iterdir()):
            raise ValueError(
                "Choose an empty destination to preserve earlier estimates."
            )
        build(*load(workbook), out, "base", quick=quick)
    except (OSError, ValueError) as e:
        raise typer.BadParameter(str(e)) from e
    typer.echo((out / "summary.md").read_text())
