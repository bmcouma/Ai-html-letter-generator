"""
Pipeline State Machine — Manages letter generation workflow with comprehensive audit logging.

Defines the event-driven states for each letter generation run.

Every letter transitions through a fixed state graph:
  PENDING → GENERATING → GENERATED → VALIDATING → VALIDATED
                                   ↓                       ↓
                               REJECTED              FINGERPRINTING
                                                          ↓
                                              DUPLICATE / INJECTING
                                                          ↓
                                              REVALIDATING → FINALIZED
                                                          ↓
                                                      REJECTED

States are immutable once set. Transitions are logged with timestamps.
The audit log for each letter is a complete, inspectable record
of every decision the system made — including why it rejected a design.
"""

from enum import Enum
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional


class PipelineState(Enum):
    PENDING        = "PENDING"         # Letter queued, not started
    GENERATING     = "GENERATING"      # Claude API call in progress
    GENERATED      = "GENERATED"       # Raw HTML received from Claude
    VALIDATING     = "VALIDATING"      # Pre-injection structure check running
    VALIDATED      = "VALIDATED"       # Structure confirmed valid
    FINGERPRINTING = "FINGERPRINTING"  # Uniqueness check running
    DUPLICATE      = "DUPLICATE"       # Design too similar to a previous output
    INJECTING      = "INJECTING"       # Content injection in progress
    REVALIDATING   = "REVALIDATING"    # Post-injection integrity check running
    FINALIZED      = "FINALIZED"       # Letter written to disk successfully
    REJECTED       = "REJECTED"        # Failed at any stage — reason logged
    FAILED         = "FAILED"          # System-level error (API down, disk error, etc.)


@dataclass
class AuditEntry:
    """A single transition record in the letter audit log."""
    timestamp: str
    from_state: str
    to_state: str
    message: str
    attempt: int = 1


@dataclass
class LetterContext:
    """
    Complete context object for one letter generation run.
    Passed through the pipeline. Mutated only by the state machine.
    Never shared across concurrent runs.
    """
    letter_id: str
    letter_index: int

    # Pipeline state
    state: PipelineState = PipelineState.PENDING
    attempt: int = 0
    max_attempts: int = 4

    # Artifacts produced during the run
    design_config: Optional[dict] = None
    raw_html: Optional[str] = None
    injected_html: Optional[str] = None
    output_path: Optional[str] = None
    fingerprint: Optional[str] = None
    config_summary: Optional[str] = None

    # Outcome tracking
    rejection_reason: Optional[str] = None
    error: Optional[str] = None

    # Full audit trail
    audit_log: list = field(default_factory=list)

    def transition(self, new_state: PipelineState, message: str = ""):
        """Records a state transition and updates the current state."""
        entry = AuditEntry(
            timestamp=datetime.now().strftime("%H:%M:%S.%f")[:-3],
            from_state=self.state.value,
            to_state=new_state.value,
            message=message,
            attempt=self.attempt,
        )
        self.audit_log.append(entry)
        self.state = new_state

    def reject(self, reason: str):
        """Transitions to REJECTED with a logged reason."""
        self.rejection_reason = reason
        self.transition(PipelineState.REJECTED, reason)

    def fail(self, error: str):
        """Transitions to FAILED with a system error."""
        self.error = error
        self.transition(PipelineState.FAILED, error)

    @property
    def succeeded(self) -> bool:
        return self.state == PipelineState.FINALIZED

    @property
    def is_terminal(self) -> bool:
        return self.state in (
            PipelineState.FINALIZED,
            PipelineState.FAILED,
        )

    @property
    def can_retry(self) -> bool:
        """True if the letter can be retried with a new design attempt."""
        return (
            self.state in (PipelineState.REJECTED, PipelineState.DUPLICATE)
            and self.attempt < self.max_attempts
        )

    def print_audit(self):
        """Prints a formatted audit trail to stdout."""
        print(f"\n  Audit trail — {self.letter_id}")
        for entry in self.audit_log:
            indicator = "✓" if "FINAL" in entry.to_state or "VALID" in entry.to_state else \
                        "✗" if "REJECT" in entry.to_state or "FAIL" in entry.to_state else \
                        "→"
            msg = f" ({entry.message})" if entry.message else ""
            print(f"  [{entry.timestamp}] {indicator} {entry.from_state} → {entry.to_state}{msg}")

    def audit_dict(self) -> dict:
        """Returns the audit log as a serializable dictionary for export."""
        return {
            "letter_id": self.letter_id,
            "final_state": self.state.value,
            "attempts": self.attempt,
            "config_summary": self.config_summary,
            "output_path": self.output_path,
            "rejection_reason": self.rejection_reason,
            "error": self.error,
            "log": [
                {
                    "timestamp": e.timestamp,
                    "from": e.from_state,
                    "to": e.to_state,
                    "message": e.message,
                    "attempt": e.attempt,
                }
                for e in self.audit_log
            ],
        }
