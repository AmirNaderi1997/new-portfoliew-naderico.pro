"""Jarvis transcription with optional Arvan OpenAI-compatible voice synthesis.
Arvan gateway, model and voice IDs must come from the account; none are guessed.
"""
from .speech import JarvisSpeechClient, VOICES
from .upstream import UpstreamError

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

    async def synthesize(self, request, *, instructions=None):
        if self.arvan is not None:
            return await self.arvan.synthesize(request, instructions=instructions)
        return await super().synthesize(request, instructions=instructions)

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
