"""Validated Jarvis speech requests; text and recordings are never stored locally."""
from __future__ import annotations

import base64
import binascii
import logging
import re
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .upstream import UpstreamError


class UpstreamHTTPError(UpstreamError):
    """The provider answered with an HTTP error. `status` and `code` say whether a retry can help."""

    def __init__(self, status: int, code: str, retry_after: float | None = None) -> None:
        super().__init__("speech upstream failed")
        self.status = status
        self.code = code
        self.retry_after = retry_after

    @property
    def transient(self) -> bool:
        """Rate limited, or a server-side failure (e.g. a music model's INVALID_OUTPUT)."""
        return self.status == 429 or self.status >= 500


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return max(0.0, float(response.headers.get("retry-after", "")))
    except ValueError:
        return None

log = logging.getLogger("art-proxy.speech")

VOICES = {
    "Sulafat": ("fa", "female"),
    "Vindemiatrix": ("fa", "female"),
    "Charon": ("fa", "male"),
    "Orus": ("fa", "male"),
    "Achernar": ("en", "female"),
    "Rasalgethi": ("en", "male"),
}
MEDIA_TYPES = {"audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp4", "audio/flac", "audio/aac"}
OUTPUT_TYPES = {"audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp3"}
MAX_AUDIO_BYTES = 25_000_000
PERSIAN_SCRIPT = re.compile(r"[\u0600-\u06ff]")
ENGLISH_WORDS = frozenset("""
    a about after again all am an and are as at be because been but by can could
    day did do does done for from get go good had has have he hello her here him
    his how i if in is it its just know like me my no not of on one or our out
    please said say see she so some speak speaking test thank thanks that the
    their them there these they this those time to today us was we were what when
    where who why will with would yes you your
""".split())


def clearly_english(text: str) -> bool:
    """Accept a forced English retry only when it contains ordinary English words."""
    if PERSIAN_SCRIPT.search(text):
        return False
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())
    if not words:
        return False
    matches = sum(word in ENGLISH_WORDS for word in words)
    return matches == len(words) if len(words) <= 2 else matches >= 2


class SynthesizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=24000)
    voice: str

    @field_validator("text")
    @classmethod
    def nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Text is required")
        return value

    @field_validator("voice")
    @classmethod
    def known_voice(cls, value: str) -> str:
        if value not in VOICES:
            raise ValueError("Unsupported voice")
        return value


class TranscribeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    audioBase64: str = Field(min_length=1, max_length=33_333_336)
    mediaType: str
    language: Literal["auto", "fa", "en"] = "auto"

    @field_validator("mediaType")
    @classmethod
    def supported_media(cls, value: str) -> str:
        if value not in MEDIA_TYPES:
            raise ValueError("Unsupported audio type")
        return value

    @field_validator("audioBase64")
    @classmethod
    def valid_audio(cls, value: str) -> str:
        try:
            decoded = base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("Invalid audio data") from exc
        if not decoded or len(decoded) > MAX_AUDIO_BYTES:
            raise ValueError("Audio must be smaller than 14 MB")
        return value


class JarvisSpeechClient:
    def __init__(self, *, api_key: str, base_url: str, tts_model: str, stt_model: str,
                 voice_map: dict[str, str], persian_tts_model: str = "TTS_AVEVOICE", extra_instructions: str = "", proxy: str = "",
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.tts_model = tts_model
        self.persian_tts_model = persian_tts_model
        self.stt_model = stt_model
        self.voice_map = dict(voice_map)
        self.extra_instructions = extra_instructions
        self.transport = transport
        self.proxy = proxy or None

    async def _request(self, route: str, *, timeout: float, **kwargs) -> httpx.Response:
        if not self.api_key:
            raise UpstreamError("speech key missing")
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=self.transport,
                                         proxy=self.proxy, trust_env=False) as client:
                response = await client.post(
                    f"{self.base_url}/{route}",
                    headers={"Authorization": f"Bearer {self.api_key}"}, **kwargs,
                )
        except httpx.HTTPError as exc:
            log.warning("speech upstream unreachable: %s", type(exc).__name__)
            raise UpstreamError("speech upstream unreachable") from exc
        if response.status_code != 200:
            code = "UNKNOWN"
            parameter = "unknown"
            try:
                result = response.json()
                error = result.get("error", {}) if isinstance(result, dict) else {}
                code = str(error.get("code", "UNKNOWN")) if isinstance(error, dict) else "UNKNOWN"
                candidate = error.get("param") if isinstance(error, dict) else None
                if candidate in {"model", "input", "voice", "language", "response_format", "instructions", "file", "speed", "settings"}:
                    parameter = candidate
            except ValueError:
                pass
            # Log only known metadata, never provider messages or user content.
            safe_code = code if code in {"Gateway.InvalidRequest", "NO_SPEECH", "INVALID_OUTPUT", "INSUFFICIENT_CREDITS", "INSUFFICIENT_SCOPE"} else "UNKNOWN"
            log.warning("speech upstream route=%s HTTP %s code=%s param=%s",
                        route, response.status_code, safe_code, parameter)
            if code == "NO_SPEECH":
                raise NoSpeechError()
            raise UpstreamHTTPError(response.status_code, code, _retry_after(response))
        return response

    async def synthesize(self, request: SynthesizeRequest, *, instructions: str | None = None) -> dict[str, str]:
        """Keep the site's voice choices while sending Jarvis's OpenAI audio contract."""
        voice = self.voice_map.get(request.voice)
        if not voice:
            raise UpstreamError("Jarvis voice is not configured")
        if instructions is None:
            instructions = self._default_instructions(request.voice)
        response = await self._request("audio/speech", timeout=300, json={
            "model": self.persian_tts_model if VOICES[request.voice][0] == "fa" else self.tts_model,
            "input": request.text, "voice": voice,
            "language": VOICES[request.voice][0], "response_format": "mp3",
            "instructions": instructions,
        })
        media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
        audio = response.content
        if media_type not in OUTPUT_TYPES or not audio or len(audio) > MAX_AUDIO_BYTES:
            raise UpstreamError("speech upstream returned invalid audio")
        # Avoid returning a gateway JSON/HTML body mislabeled as audio.
        if not (audio.startswith((b"ID3", b"RIFF")) or
                (len(audio) >= 2 and audio[0] == 0xff and audio[1] & 0xe0 == 0xe0)):
            raise UpstreamError("speech upstream returned invalid audio")
        return {"audioBase64": base64.b64encode(audio).decode(), "mediaType": media_type}

    def _default_instructions(self, voice: str) -> str:
        locale, gender = VOICES[voice]
        if locale == "fa":
            instructions = (
                "Read the exact Persian text in natural Iranian Persian. "
                + (
                    "Use a very intimate, gentle, affectionate and conversational tone, "
                    "as if speaking warmly and privately to one person. Avoid a formal or foreign accent."
                    if gender == "female" else
                    "Use a very formal, polished and respectful professional tone, "
                    "with clear pronunciation. Avoid a casual or foreign accent."
                )
            )
        else:
            instructions = (
                "Read the exact English text in a very intimate, gentle, affectionate and "
                "conversational tone, as if speaking warmly and privately to one person. "
                "Avoid an announcer or formal tone."
                if gender == "female" else
                "Read the exact English text in a very formal, polished and respectful "
                "professional tone with clear pronunciation. Avoid a casual tone."
            )
        if locale == "fa" and gender == "female" and self.extra_instructions:
            instructions += f" {self.extra_instructions}"
        return instructions

    async def transcribe(self, request: TranscribeRequest) -> dict[str, str]:
        extensions = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav",
                      "audio/x-wav": "wav", "audio/mpeg": "mp3", "audio/mp4": "m4a",
                      "audio/flac": "flac", "audio/aac": "aac"}
        fields = {"model": self.stt_model, "response_format": "json"}
        if request.language != "auto":
            fields["language"] = request.language
        response = await self._request("audio/transcriptions", timeout=180, data=fields, files={
            "file": (f"recording.{extensions[request.mediaType]}",
                     base64.b64decode(request.audioBase64, validate=True), request.mediaType),
        })
        try:
            result = response.json()
        except ValueError as exc:
            raise UpstreamError("speech upstream returned non-JSON") from exc
        text = result.get("text") if isinstance(result, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise UpstreamError("speech upstream returned no text")
        return {"text": text}


class NoSpeechError(Exception):
    pass


class SaroviSpeechClient(JarvisSpeechClient):
    def __init__(self, *, api_key: str, base_url: str, tts_model: str, stt_model: str,
                 extra_instructions: str = "", transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.tts_model = tts_model
        self.stt_model = stt_model
        self.extra_instructions = extra_instructions
        self.transport = transport

    async def _post(self, route: str, payload: dict, timeout: float) -> dict:
        if not self.api_key:
            raise UpstreamError("speech key missing")
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=self.transport, trust_env=False) as client:
                response = await client.post(
                    f"{self.base_url}/{route}", json=payload,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
        except httpx.HTTPError as exc:
            log.warning("speech upstream unreachable: %s", type(exc).__name__)
            raise UpstreamError("speech upstream unreachable") from exc
        if response.status_code != 200:
            code = "UNKNOWN"
            try:
                result = response.json()
                error = result.get("error", {}) if isinstance(result, dict) else {}
                code = str(error.get("code", "UNKNOWN")) if isinstance(error, dict) else "UNKNOWN"
            except ValueError:
                pass
            log.warning("sarovi speech route=%s HTTP %s", route, response.status_code)
            if code == "NO_SPEECH":
                raise NoSpeechError()
            raise UpstreamHTTPError(response.status_code, code, _retry_after(response))
        try:
            result = response.json()
        except ValueError as exc:
            raise UpstreamError("speech upstream returned non-JSON") from exc
        if not isinstance(result, dict):
            raise UpstreamError("speech upstream returned invalid data")
        return result

    async def synthesize(self, request: SynthesizeRequest, *, instructions: str | None = None) -> dict[str, str]:
        """Read text with one of VOICES. `instructions` replaces the default delivery notes."""
        if instructions is None:
            instructions = self._default_instructions(request.voice)
        result = await self._post("studio/audio", {
            "model": self.tts_model, "text": request.text, "voice": request.voice,
            "format": "wav", "instructions": instructions,
        }, 300)
        return self._audio_output(result)

    async def compose(self, prompt: str, *, model: str) -> dict[str, str]:
        """Generate music (a sung clip when the prompt carries lyrics) with a Studio music model."""
        result = await self._post("studio/audio", {"model": model, "text": prompt, "format": "mp3"}, 400)
        return self._audio_output(result)

    @staticmethod
    def _audio_output(result: dict) -> dict[str, str]:
        output = result.get("output")
        if not isinstance(output, dict) or output.get("mediaType") not in OUTPUT_TYPES:
            raise UpstreamError("speech upstream returned invalid audio")
        encoded = output.get("data")
        if not isinstance(encoded, str) or len(encoded) > 40_000_000:
            raise UpstreamError("speech upstream returned invalid audio")
        try:
            decoded = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise UpstreamError("speech upstream returned invalid audio") from exc
        if not decoded or len(decoded) > MAX_AUDIO_BYTES:
            raise UpstreamError("speech upstream returned empty audio")
        return {"audioBase64": encoded, "mediaType": output["mediaType"]}

    async def transcribe(self, request: TranscribeRequest) -> dict[str, str]:
        payload = {
            "model": self.stt_model, "audioBase64": request.audioBase64,
            "mediaType": request.mediaType,
        }
        if request.language != "auto":
            payload["language"] = request.language
        result = await self._post("audio/transcriptions", payload, 180)
        text = result.get("text")
        if not isinstance(text, str) or not text.strip():
            raise UpstreamError("speech upstream returned no text")
        return {"text": text}

