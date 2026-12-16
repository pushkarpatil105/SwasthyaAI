"""Management command to expire stale RINGING and CONNECTED WebRTC call sessions."""

from django.core.management.base import BaseCommand

from consultations.call_service import expire_stale_ringing_sessions


class Command(BaseCommand):
    help = "Expire stale RINGING (to MISSED) and stale CONNECTED (to ENDED) CallSession records."

    def handle(self, *args, **options):
        counts = expire_stale_ringing_sessions()
        self.stdout.write(
            self.style.SUCCESS(
                f"Stale call cleanup complete: {counts['missed']} marked MISSED, {counts['ended']} marked ENDED."
            )
        )
