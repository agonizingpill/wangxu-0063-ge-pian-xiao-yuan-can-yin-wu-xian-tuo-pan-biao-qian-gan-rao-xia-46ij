"""Worker entry point for benign offline sensor receipt analysis."""
from core.errors import DomainError
from domain.assessments import run as evaluate


def run(conn,kind,payload):
    if kind=="classify_scan":
        return evaluate(conn,payload["scan"])
    raise DomainError(422,"Unknown isolated inspection job")
