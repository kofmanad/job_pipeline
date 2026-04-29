from dataclasses import dataclass, field


@dataclass
class Result:
    status: str          # 'sent' | 'needs_human' | 'failed' | 'skipped'
    channel: str
    message: str = ''
    submitted_at: str = ''
    artifact_url: str = ''


class Responder:
    name: str = 'base'

    def can_handle(self, job: dict) -> bool:
        raise NotImplementedError

    def submit(self, job: dict, profile: dict, dry_run: bool = False) -> Result:
        raise NotImplementedError
