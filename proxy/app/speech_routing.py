"""Speech routing: Arvan speech-to-text first, Jarvis voice synthesis, AvalAI Persian TTS.

Arvan's OpenAI-compatible gateway serves Whisper-1 and GPT-4o-Transcribe but no
text-to-speech endpoint, so synthesis stays on Jarvis unless SPEECH_PROVIDER=arvan
is set together with a verified ARVAN_TTS_MODEL. Model IDs come from configuration.
"""
import base64
import logging

from .speech import JarvisSpeechClient, NoSpeechError, UpstreamHTTPError, VOICES
from .upstream import UpstreamError

log = logging.getLogger("art-proxy.speech")
NO_SPEECH_PROBABILITY = 0.8
AUDIO_EXTENSIONS = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav", "audio/x-wav": "wav",
                    "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/flac": "flac", "audio/aac": "aac"}


class RoutedSpeechClient(JarvisSpeechClient):
    def __init__(self, settings, *, transport=None):
        super().__init__(api_key=settings.jarvis_api_key, base_url=settings.jarvis_base_url,
                         tts_model=settings.jarvis_tts_model, stt_model=settings.jarvis_stt_model,
                         persian_tts_model=settings.jarvis_persian_tts_model,
                         voice_map=settings.jarvis_voice_map, extra_instructions=settings.jarvis_tts_instructions,
                         proxy=settings.jarvis_proxy_url, transport=transport)
        self.arvan = None
        if settings.speech_provider == "arvan":
            self.arvan = ArvanSpeechClient(settings, transport=transport)
        elif settings.speech_provider != "jarvis":
            raise ValueError("SPEECH_PROVIDER must be jarvis or arvan")
        # Persian synthesis can run on AvalAI's Gemini TTS; every other locale stays put.
        self.persian = None
        if settings.persian_speech_provider == "avalai":
            if settings.avalai_api_key:
                self.persian = AvalaiSpeechClient(settings, transport=transport)
            else:
                log.warning("PERSIAN_SPEECH_PROVIDER=avalai but AVALAI_API_KEY is unset; "
                            "Persian synthesis stays on %s", settings.speech_provider)
        elif settings.persian_speech_provider != "jarvis":
            raise ValueError("PERSIAN_SPEECH_PROVIDER must be jarvis or avalai")
        if settings.stt_provider not in {"arvan", "jarvis"}:
            raise ValueError("STT_PROVIDER must be arvan or jarvis")
        # Ordered transcription chain; Jarvis is the last resort when configured.
        self.transcribers = []
        if settings.stt_provider == "arvan" and settings.arvan_api_key:
            for model in (settings.arvan_stt_model, settings.arvan_stt_fallback_model):
                if model and model not in {t.stt_model for t in self.transcribers}:
                    self.transcribers.append(ArvanTranscriber(settings, model, transport=transport))
        self.jarvis_stt = bool(settings.jarvis_api_key and settings.jarvis_stt_model)

    @property
    def stt_configured(self) -> bool:
        return bool(self.transcribers) or self.jarvis_stt

    async def synthesize(self, request, *, instructions=None):
        if self.persian is not None and VOICES[request.voice][0] == "fa":
            try:
                return await self.persian.synthesize(request, instructions=instructions)
            except UpstreamError as exc:
                # A new provider must never cost us the voice feature: keep the old route.
                log.warning("Persian TTS falling back after AvalAI failure: %s", exc)
        if self.arvan is not None:
            return await self.arvan.synthesize(request, instructions=instructions)
        return await super().synthesize(request, instructions=instructions)

    async def transcribe(self, request):
        last_error: UpstreamError | None = None
        for transcriber in self.transcribers:
            try:
                return await transcriber.transcribe(request)
            except NoSpeechError:
                raise
            except UpstreamHTTPError as exc:
                # A rejected upload will be rejected by every model; do not burn the chain.
                if exc.status in (400, 413, 415):
                    raise
                last_error = exc
            except UpstreamError as exc:
                last_error = exc
            log.warning("transcription fallback after model=%s", transcriber.stt_model)
        if self.jarvis_stt:
            return await super().transcribe(request)
        raise last_error or UpstreamError("speech-to-text is not configured")


class ArvanTranscriber(JarvisSpeechClient):
    """One Arvan transcription model behind the OpenAI multipart contract."""

    def __init__(self, settings, model, *, transport=None):
        super().__init__(api_key=settings.arvan_api_key, base_url=settings.arvan_base_url,
                         tts_model="", persian_tts_model="", stt_model=model, voice_map={},
                         transport=transport)

    async def transcribe(self, request):
        if not self.stt_model.lower().startswith("whisper"):
            try:
                return await super().transcribe(request)
            except UpstreamError as exc:
                if str(exc) == "speech upstream returned no text":
                    raise NoSpeechError() from exc
                raise
        # Whisper hallucinates short words ("you", "Thanks for watching") on silence;
        # verbose_json carries per-segment no_speech_prob so silence can be rejected.
        fields = {"model": self.stt_model, "response_format": "verbose_json"}
        if request.language != "auto":
            fields["language"] = request.language
        response = await self._request("audio/transcriptions", timeout=180, data=fields, files={
            "file": (f"recording.{AUDIO_EXTENSIONS[request.mediaType]}",
                     base64.b64decode(request.audioBase64, validate=True), request.mediaType),
        })
        try:
            result = response.json()
        except ValueError as exc:
            raise UpstreamError("speech upstream returned non-JSON") from exc
        text = result.get("text") if isinstance(result, dict) else None
        if not isinstance(text, str):
            raise UpstreamError("speech upstream returned no text")
        segments = result.get("segments") if isinstance(result, dict) else None
        probs = [seg.get("no_speech_prob") for seg in segments or [] if isinstance(seg, dict)]
        silent = bool(probs) and all(isinstance(p, (int, float)) and p >= NO_SPEECH_PROBABILITY for p in probs)
        if not text.strip() or silent:
            raise NoSpeechError()
        return {"text": text.strip()}


class ArvanSpeechClient(JarvisSpeechClient):
    def __init__(self, settings, *, transport=None):
        super().__init__(api_key=settings.arvan_api_key, base_url=settings.arvan_base_url,
                         tts_model=settings.arvan_tts_model, persian_tts_model=settings.arvan_tts_model,
                         stt_model="", voice_map=settings.arvan_voice_map, transport=transport)

    async def _request(self, route, *, timeout, **kwargs):
        if not self.base_url.startswith("https://") or not self.tts_model:
            raise UpstreamError("Arvan speech gateway and model must be configured")
        # Use the portable OpenAI speech fields. Provider-specific instructions are
        # deliberately omitted until the selected Arvan model is verified.
        payload = kwargs.get("json")
        if payload is not None:
            kwargs["json"] = {k: payload[k] for k in ("model", "input", "voice", "response_format")}
        return await super()._request(route, timeout=timeout, **kwargs)


class AvalaiSpeechClient(JarvisSpeechClient):
    """AvalAI's OpenAI-compatible /audio/speech, serving the Persian voices.

    Gemini TTS owns the site's Persian voice names, so the voice map is an identity map
    by default and the four voices stay distinct. Only the portable OpenAI fields are
    sent; `instructions` is opt-in because one unsupported field fails the whole call.
    """

    def __init__(self, settings, *, transport=None):
        super().__init__(api_key=settings.avalai_api_key, base_url=settings.avalai_base_url,
                         tts_model=settings.avalai_tts_model,
                         persian_tts_model=settings.avalai_tts_model,
                         stt_model="", voice_map=settings.avalai_voice_map,
                         extra_instructions=settings.jarvis_tts_instructions, transport=transport)
        self.send_instructions = settings.avalai_tts_send_instructions

    async def _request(self, route, *, timeout, **kwargs):
        if not self.base_url.startswith("https://") or not self.tts_model:
            raise UpstreamError("AvalAI speech gateway and model must be configured")
        payload = kwargs.get("json")
        if payload is not None:
            trimmed = {k: payload[k] for k in ("model", "input", "voice", "response_format")
                       if k in payload}
            if self.send_instructions and payload.get("instructions"):
                trimmed["instructions"] = payload["instructions"]
            kwargs["json"] = trimmed
        return await super()._request(route, timeout=timeout, **kwargs)


__all__ = ["RoutedSpeechClient", "ArvanTranscriber", "ArvanSpeechClient", "AvalaiSpeechClient", "VOICES"]
