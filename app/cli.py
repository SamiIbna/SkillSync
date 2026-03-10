import click

from .services.admin_automation import run_admin_automations


@click.command("admin:run")
def admin_run():
    """Run admin automation checks and write AdminAlert records."""
    summary = run_admin_automations()
    click.echo(f"OK admin automations: {summary}")

