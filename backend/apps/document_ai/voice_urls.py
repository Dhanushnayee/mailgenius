"""URL patterns mounted under /api/v1/voice/."""

from django.urls import path

from apps.document_ai.views import (
    VoiceEmailGenerateView,
    VoiceLanguagesView,
    VoiceTranscribeView,
)

app_name = "voice_ai"

urlpatterns = [
    path("languages/", VoiceLanguagesView.as_view(), name="voice-languages"),
    path("transcribe/", VoiceTranscribeView.as_view(), name="voice-transcribe"),
    path("email/generate/", VoiceEmailGenerateView.as_view(), name="voice-email-generate"),
]
