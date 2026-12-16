"""Actionable domain exceptions for KakaoTalk automation."""

from __future__ import annotations


class KakaoTalkError(RuntimeError):
    """Base error with user- and agent-actionable guidance."""


class NotRunningError(KakaoTalkError):
    """Raised when KakaoTalk.exe is not running."""


class LockedError(KakaoTalkError):
    """Raised when KakaoTalk PC is in lock mode."""


class IsolatedDesktopError(KakaoTalkError):
    """Raised when running in a non-Default isolated desktop (e.g. exebox-...)."""


class UserInputActiveError(KakaoTalkError):
    """Raised when the user keeps typing/moving input beyond the idle wait budget."""


class RoomNotFoundError(KakaoTalkError):
    """Raised when no matching chat room or friend can be found."""


class AmbiguousRoomError(KakaoTalkError):
    """Raised when multiple chat rooms match a query ambiguously."""


class TokenInvalidError(KakaoTalkError):
    """Raised when a 2-step send confirmation token is missing, expired, or already used."""


class AttachmentError(KakaoTalkError):
    """Raised when a photo/image attachment cannot be located or captured."""


class SendVerificationError(KakaoTalkError):
    """Raised when live window verification fails before or after sending."""
