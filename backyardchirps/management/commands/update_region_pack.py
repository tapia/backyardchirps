from typing import Any

from django.core.management.base import BaseCommand

from backyardchirps.features.region_packs import logic as region_packs_logic


class Command(BaseCommand):
    help = "Install the published build of the region pack this station has, when it is a different one"

    def handle(self, *args: Any, **options: Any) -> None:
        region_packs_logic.update_installed_pack()
