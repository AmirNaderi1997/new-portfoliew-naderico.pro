"""The soundtrack stage of a motion job: voice or song, quality gates, subtitles, translation.

Order for one job (every gate is repaired once, then the job fails on any hard check; soft
checks such as speech coverage and clipping in the provider's own TTS take are warnings):

1. Voice-over: TTS reads the director's script one line at a time, and each line is placed on
   its own scene (the composition's timed sections), so it is heard while that scene is on
   screen; silence fills the rest. A line that overruns its scene makes the director shorten
   the script once; only then may a scene be sped up, by at most 1.1x (atempo). The sync gate
   checks every line and cue against its scene and that speech covers most of the video. A
   script that is all exact quote cannot be lengthened: it may get one short line of its own
   in a scene the quote leaves silent, and otherwise its coverage is only a warning.
   Song: a real music model sings the lyrics (or, without one, a sung TTS take goes over an
   ffmpeg instrumental bed). A song that fails its gate falls back to a voice-over, and the
   result says so; a spoken track is never reported as a song.
2. Whisper transcribes the finished take in its own language. The transcript must match the
   script (character error rate), be in the right language and have no long silences
   mid-speech. Clipping is gated on the mastered mix the viewer hears. It also becomes the
   subtitle text.
3. Subtitle timing: the voiced lines' own times (a song over music uses the scene windows;
   a sung TTS take is snapped to its silencedetect pauses).
4. Opus translates the cues line for line, then back-translates and scores the meaning.
5. Files: SRT and VTT in both languages, and a plain-text transcript.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Awaitable, Callable

from .motion_audio import (
    AUDIBLE_CLIP_RATIO, CLIP_MIN_SAMPLES, SONG_FADE_OUT_S, AudioError, AudioStudio, Placement, arrange, ffmpeg,
    instrumental_bed, is_clipped, levels, master, media_duration, silences,
)
from .motion_config import MotionSettings
from .motion_audio_plan import ResolvedAudio
from .motion_director import DirectorError, MotionDirector, narration_problems, number_problems, script_locked
from .motion_models import MotionPlan
from .motion_prompt import SCENE_FILL, SPEECH_LEAD_IN_S, SPEECH_TAIL_S, WORDS_PER_SECOND, audio_window
from .motion_quality import (
    CER_LIMITS, MAX_MID_SILENCE_S, Check, QualityError, QualityReport, cer, language_ratio,
    normalize, word_count, quote_check,
)
from .motion_subtitles import (
    LINE_GAP_S, MIN_SPEECH_COVERAGE, SYNC_LATE_S, Cue, align_transcript, caption_line_problems,
    assign_scenes, build_cues, check_cues, caption_difference_details,
    composition_scenes, continuous_spans, coverage_of, cue_sync, display_text, enforce_timing, mid_silences,
    place_in_scenes, place_lines, scene_limits, scene_windows, speech_span, split_text, sync_of, to_srt, to_vtt,
)
from .motion_translate import MotionLinguist, deterministic_checks, review_checks
from .upstream import UpstreamError
from .speech import NoSpeechError

log = logging.getLogger("art-proxy.motion")

MAX_TEMPO = 1.1
# Coverage below the preferred 60% remains visible in QA. A naturally paced
# voice that fills at least half the film is acceptable without another paid
# TTS take; the pauses let the visuals breathe and preserve the speech quota.
MIN_COVERAGE_TO_AVOID_RETRY = 0.50
FITS_TAIL_S = 0.3  # the voice ends at least this long before the video does
# A take that lands a few hundredths of a second long is a finished take, not a bad script:
# the last line is nudged by at most FIT_TEMPO, which is inaudible, and whatever is still
# over is tolerated up to FITS_OVERRUN_S. Anything longer is a script problem and still fails.
FITS_OVERRUN_S = 0.1
FIT_TEMPO = 1.02
LANGUAGE_MIN_RATIO = 0.8
SONG_BPM = 96

ProgressFn = Callable[[str, float], None]


class SpeechLimitReached(Exception):
    """The speech daily limit (shared with the audio visualizer) is used up."""


@dataclass
class Take:
    """One finished soundtrack candidate, mastered to the video's length."""

    mode: str
    mixed: Path
    transcript: str
    script: list[str]
    line_times: list[tuple[float, float]]
    timing_method: str
    checks: list[Check]
    music_model: str = ""
    line_windows: list[tuple[float, float]] = field(default_factory=list)  # each line's scene on screen
    script_problems: list[str] = field(default_factory=list)  # for the director, when a script check fails
    timing_note: str = ""
    retry: set[str] = field(default_factory=set)  # soft checks that are still worth the one repair
    caption_lines: list[str] = field(default_factory=list)  # individually verified when joined ASR is ambiguous
    joined_transcript: str = ""  # raw whole-take ASR, retained for sample diagnostics

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    def needs_repair(self) -> list[str]:
        """Failed checks the repair should fix: every hard one, and a soft one only while a
        repair can still help it (a script that may grow, a TTS take with audible clipping)."""
        return [c.name for c in self.checks if not c.passed and (not c.soft or c.name in self.retry)]


@dataclass
class Soundtrack:
    audio: ResolvedAudio
    mixed: Path | None = None
    transcript: str = ""
    cues: dict[str, list[Cue]] = field(default_factory=dict)
    files: dict[str, Path] = field(default_factory=dict)


class SoundtrackBuilder:
    def __init__(self, studio: AudioStudio, director: MotionDirector, linguist: MotionLinguist,
                 settings: MotionSettings | None = None) -> None:
        self._settings = settings or MotionSettings.from_env()
        self._studio = studio
        self._director = director
        self._linguist = linguist

    async def build(
        self, plan: MotionPlan, *, duration: int, workdir: Path, out_dir: Path, report: QualityReport,
        quota: Callable[[str], Awaitable[None]], progress: ProgressFn, job_id: str = "",
    ) -> tuple[Soundtrack, MotionPlan]:
        audio = plan.audio
        assert audio is not None and audio.mode != "none" and plan.narration is not None
        studio = self._studio.with_quota(quota)
        work = workdir / "audio"
        work.mkdir(parents=True, exist_ok=True)

        take: Take | None = None
        if audio.mode == "song":
            progress("song", 0.36)
            try:
                take, plan = await self._gated("song", lambda p, n, fresh: self._song(studio, p, duration, work, n), plan, report, duration)
            except (QualityError, AudioError, UpstreamError, NoSpeechError, DirectorError) as exc:
                if any(c["name"] == "quote_verbatim" and not c["passed"]
                       for c in report.sections.get("song", {}).get("checks", [])):
                    # Quote fidelity has already had its one repair; changing audio mode
                    # must not silently bypass this content requirement.
                    raise
                log.info("motion song rejected (%s); falling back to a voice-over", type(exc).__name__)
                if "song" not in report.sections:
                    report.record("song", [Check("generator", False, "unavailable", "a sung take")])
                report.supersede("song", "rejected; the video uses a voice-over instead")
                audio = audio.model_copy(update={"note": "song_fell_back_to_speech"})
                plan = await self._as_voice_over(plan.model_copy(update={"audio": audio}), duration, job_id)
        if take is None:
            progress("voice", 0.4)
            take, plan = await self._gated("voice", lambda p, n, fresh: self._speech(studio, p, duration, work, n, job_id,
                                                                                     fresh=fresh),
                                           plan, report, duration)

        audio = audio.model_copy(update={
            "mode_used": take.mode, "timing_method": take.timing_method, "music_model": take.music_model,
        })
        plan = plan.model_copy(update={"audio": audio})

        progress("subtitles", 0.5)
        lang, other = audio.language, audio.other_language
        texts = _original_caption_lines(take, lang)
        original = build_cues([(s, e, display_text(t, lang)) for (s, e), t in zip(take.line_times, texts)], duration)
        sub_checks = check_cues(original, duration, f"subtitles_{lang}")
        # Check the final cues too: wrapping/timing must not remove a protected quote.
        sub_checks.append(quote_check(plan, burned_caption_text=(
            " ".join(cue.text for cue in original) if lang in audio.burn_languages else ""
        )))

        progress("translation", 0.54)
        translated = await self._translate(original, lang, other, duration, report)
        sub_checks += check_cues(translated, duration, f"subtitles_{other}")
        if take.line_windows:
            # The cues follow the voice, so they must sit in the same scenes.
            for code, cues in ((lang, original), (other, translated)):
                sub_checks += cue_sync(cues, take.line_times, take.line_windows).checks(f"subtitles_{code}_sync")
        note = f"timing: {take.timing_method}" + (f" ({take.timing_note})" if take.timing_note else "")
        if not report.record("subtitles", sub_checks, note=note):
            raise QualityError("subtitles failed their checks")

        out_dir.mkdir(parents=True, exist_ok=True)
        files: dict[str, Path] = {}
        for code, cues in ((lang, original), (other, translated)):
            for ext, render in (("srt", to_srt), ("vtt", to_vtt)):
                path = out_dir / f"subtitles.{code}.{ext}"
                path.write_text(render(cues), encoding="utf-8")
                files[f"{ext}_{code}"] = path
        transcript = out_dir / "transcript.txt"
        transcript.write_text(take.transcript.strip() + "\n", encoding="utf-8")
        files["transcript"] = transcript
        return Soundtrack(audio, take.mixed, take.transcript, {lang: original, other: translated}, files), plan

    async def _as_voice_over(self, plan: MotionPlan, duration: int, job_id: str) -> MotionPlan:
        """Lyrics are sized for singing (fewer, slower words). Read as they are, they leave much
        of the video silent, so a song that falls back is rewritten as a spoken script sized to
        its scenes first. If the rewrite fails, the lyrics are read and the gates decide."""
        lines = plan.narration.lines
        windows, _ = scene_timing(plan, duration)
        if windows:
            scenes = assign_scenes([(line.start, line.end) for line in lines], windows)
            seconds = [(windows[s][1] - windows[s][0]) / scenes.count(s) for s in scenes]
        else:
            seconds = [audio_window("speech", duration) / len(lines)] * len(lines)
        rate = WORDS_PER_SECOND[("speech", plan.audio.language)] * SCENE_FILL
        targets = ", ".join(f"line {i + 1} about {max(2, round(rate * s))} words" for i, s in enumerate(seconds))
        problem = ("These lines were written as song lyrics but will now be read aloud as a voice-over. Rewrite them as a "
                   f"natural spoken script with the same meaning, sized to the time each scene is on screen: {targets}.")
        try:
            return await self._director.revise_narration(plan, [problem], duration, kind="voice-over script")
        except (DirectorError, UpstreamError) as exc:
            log.info("motion %s could not rewrite the lyrics as a voice-over (%s); reading them as they are", job_id,
                     type(exc).__name__)
            return plan

    # --- gate + repair -------------------------------------------------------------------

    async def _gated(self, section: str, produce, plan: MotionPlan, report: QualityReport, duration: int):
        """Produce a take; if its checks fail, repair once (new script when the script was the
        problem, otherwise a new take), then give up. A take that failed on how it sounds is
        voiced afresh; otherwise only the lines the new script changed are voiced again."""
        take, plan = await produce(plan, 1, False)
        take.checks.append(_take_quote_check(plan, take))
        failed = take.needs_repair()
        report.record(section, take.checks, attempt=1)
        if not failed:
            _log_warnings(section, take)
            return take, plan
        log.info("motion %s gate failed (%s); repairing once", section, failed)
        problems = []
        if "caption_fidelity" in failed and plan.audio.language == "fa" and not script_locked(plan) and not plan.quote_only:
            # A fresh take of the same ambiguous Persian wording often repeats the
            # same failure. Give the editor evidence, not permission to copy ASR errors.
            differences = caption_difference_details(take.script, take.caption_lines, "fa")
            problems.append(
                "Persian speech verification found these intended-to-recognized differences: "
                + "; ".join(differences)
                + ". Repair ONLY the affected lines for unambiguous spoken Persian. Prefer pronunciation "
                "diacritics or a clearer natural phrase of similar length. Keep the original meaning, brand names, "
                "facts, call to action and every protected quote exactly. Never replace the intended word with "
                "the incorrect recognized word. Keep all unaffected lines unchanged; do not add narration."
            )
        if "quote_verbatim" in failed:
            problems.append("Read every protected on-screen quote exactly, word for word; restore any missing quote.")
        if "script_matches_screen" in failed:
            problems += narration_problems(plan, plan.audio, duration) or ["Use only numbers shown on screen."]
        if SCRIPT_SYNC_CHECKS.intersection(failed):
            # Lines that overrun their scene, or a voice that leaves most of the video silent.
            problems += take.script_problems
        if problems:
            previous = plan
            plan = await self._director.revise_narration(plan, problems, duration)
            if set(failed) == {"caption_fidelity"}:
                # Do not let a narrow pronunciation repair rewrite good narration.
                affected = set(caption_line_problems(take.script, take.caption_lines, plan.audio.language))
                lines = [line if f"line {i}" in affected else old
                         for i, (line, old) in enumerate(zip(plan.narration.lines, previous.narration.lines), 1)]
                plan = plan.model_copy(update={"narration": plan.narration.model_copy(update={"lines": lines})})
        take, plan = await produce(plan, 2, bool(TAKE_CHECKS.intersection(failed)))
        take.checks.append(_take_quote_check(plan, take))
        # After the repair only hard checks fail the video: a paid render is not thrown away
        # over a warning.
        if report.record(section, take.checks, attempt=2):
            _log_warnings(section, take)
            return take, plan
        log.info("motion %s gate failed after repair (%s)", section, [c.name for c in take.checks if not (c.passed or c.soft)])
        raise QualityError(f"{section} failed after repair")

    # --- voice-over ----------------------------------------------------------------------

    async def _speech(self, studio: AudioStudio, plan: MotionPlan, duration: int, work: Path, attempt: int,
                      job_id: str = "", *, fresh: bool = False) -> tuple[Take, MotionPlan]:
        """One TTS clip per script line, each started on its own scene while that scene is on
        screen, then padded with silence to the video's length. Without any scene timing the
        clips are laid down one after another (and the reason is logged)."""
        audio = plan.audio
        windows, source = scene_timing(plan, duration)
        if not windows:
            log.info("motion %s voice: scene placement fell back to continuous timing: %s", job_id, source)
        elif source != "composition":
            log.info("motion %s voice: scene windows taken from the %s", job_id, source)
        # Shortening before the gate happens once per job; the repair attempt gets the gate's own fix.
        revised = attempt > 1
        while True:
            script = [line.text for line in plan.narration.lines]
            raws = await studio.speak_lines(script, voice=audio.voice, language=audio.language, tone=audio.tone,
                                            stem=work / f"voice-{attempt}{'s' if revised else ''}", workdir=work,
                                            reuse=not fresh)
            fresh = False  # a shortened script in the same attempt keeps the lines it did not change
            clips = [await _trim_to_speech(raw, work) for raw in raws]
            lengths = [length for _, _, length in clips]
            layout = _layout(lengths, plan, windows, duration)
            locked = script_locked(plan) or plan.quote_only
            log.info("motion %s voice attempt %d script%s: %s", job_id, attempt, " (locked by its quote)" if locked else "",
                     " | ".join(f"{a:.2f}-{b:.2f} {t}" for (a, b), t in zip(layout.spans, script))[:800])
            if revised:
                break
            coverage = coverage_of(layout.spans, duration)
            if layout.overflow:
                log.info("motion %s voice-over does not fit its scenes (%s); shortening the script", job_id, layout.overflow)
                plan = await self._director.revise_narration(
                    plan, layout.fit_problems(script), duration, max_words=layout.word_target(script),
                )
            elif coverage < MIN_SPEECH_COVERAGE and locked:
                # Every line is an exact quote: a rewrite cannot make it longer. A scene the quote
                # leaves silent may get a short line only when the brief permits extra narration.
                free = _free_scene(layout, windows, duration)
                if plan.quote_only or free is None or len(plan.protected_quotes) != 1:
                    log.info("motion %s voice-over covers %.0f%% of the video; the quote remains the complete script "
                             "and coverage is a warning", job_id, coverage * 100)
                    break
                window, room = free
                rate = WORDS_PER_SECOND[("speech", audio.language)]
                words = max(2, min(int(rate * room * SCENE_FILL), round(rate * (MIN_SPEECH_COVERAGE * duration
                                                                                 - sum(b - a for a, b in layout.spans))) + 1))
                log.info("motion %s voice-over covers %.0f%% of the video; the script is a locked quote, adding one "
                         "line of at most %d words for the free scene at %.1f-%.1f s", job_id, coverage * 100, words, *window)
                try:
                    plan = await self._director.add_line(plan, window, max_words=words)
                except (DirectorError, UpstreamError) as exc:
                    log.info("motion %s could not add a line (%s); coverage is a warning", job_id, type(exc).__name__)
                    break
            elif coverage < MIN_COVERAGE_TO_AVOID_RETRY:
                log.info("motion %s voice-over covers %.0f%% of the video; lengthening the script", job_id, coverage * 100)
                plan = await self._director.revise_narration(plan, layout.script_problems(script, duration), duration)
            else:
                break
            revised = True

        placed = await arrange([clip for clip, _, _ in clips], [a for a, _ in layout.spans], layout.tempos,
                               work / f"voice-{attempt}-placed.wav", work)
        mixed = await master(placed, work / f"voice-{attempt}-mix.wav", duration=duration,
                             placement=Placement(offset_s=0.0), workdir=work)
        # Whisper hears the lines back to back: the long scene gaps add nothing but risk.
        joined = await arrange([clip for clip, _, _ in clips], [a for a, _ in continuous_spans(lengths, lead_in=0.0)],
                               [1.0] * len(clips), work / f"voice-{attempt}-joined.wav", work)
        joined_transcript = await _transcribe(studio, joined, audio.language, work)
        caption_lines = align_transcript(script, joined_transcript, audio.language)
        doubtful = [i for i, (written, caption) in enumerate(zip(script, caption_lines))
                    if normalize(written, audio.language) != normalize(caption, audio.language)]
        # Joined ASR can move words across boundaries or mishear short Persian words.
        # A mostly correct take deserves clip verification even when more than two
        # lines differ. Completely wrong takes still fail without many wasted STT calls.
        verify_lines = len(doubtful) <= 2 or cer(" ".join(script), joined_transcript, audio.language) < CER_LIMITS[audio.language]
        if verify_lines:
            for i in doubtful:
                heard_line = await _transcribe(studio, clips[i][0], audio.language, work)
                caption_lines[i] = align_transcript([script[i]], heard_line, audio.language)[0] if heard_line else ""
        # The delivered transcript and captions must agree after individual verification.
        transcript = " ".join(caption_lines) if doubtful and verify_lines else joined_transcript
        # Clipping is gated on what the viewer hears. Flat tops in the provider's own take are
        # reported apart: a warning, or one fresh take when there are enough to hear.
        measured = await levels(mixed, work)
        source_clipped, source_samples = studio.source_clipping(raws)
        source_ratio = source_clipped / max(source_samples, 1)
        # Pauses inside a line; the silence between scenes is intended.
        longest_gap = round(max((max((g / t for g in mid_silences(pauses, length)), default=0.0)
                                 for (_, pauses, length), t in zip(clips, layout.tempos)), default=0.0), 2)
        voice_end = max((b for _, b in layout.spans), default=0.0)
        limit = CER_LIMITS[audio.language]
        error = cer(" ".join(script), joined_transcript, audio.language)
        caption_problems = caption_line_problems(script, caption_lines, audio.language)
        numbers = number_problems(plan)
        speed = max(layout.tempos, default=1.0)
        checks = [
            Check("transcript_cer", error < limit, error, f"< {limit}"),
            Check("caption_fidelity", not caption_problems, len(caption_problems), "0 divergent lines",
                  "; ".join(caption_problems)),
            Check("language", language_ratio(joined_transcript, audio.language) >= LANGUAGE_MIN_RATIO,
                  language_ratio(joined_transcript, audio.language), f">= {LANGUAGE_MIN_RATIO} {audio.language}"),
            Check("mid_speech_silence_s", longest_gap <= MAX_MID_SILENCE_S, longest_gap, f"<= {MAX_MID_SILENCE_S}"),
            Check("clipping_samples", not is_clipped(measured), measured["clipped_samples"],
                  "< 3 in flat tops at full scale", "mastered mix"),
            Check("tts_clipping", source_clipped < CLIP_MIN_SAMPLES, source_clipped, "< 3 in flat tops in the TTS take",
                  f"{source_ratio:.3%} of samples" + (" (audible)" if source_ratio > AUDIBLE_CLIP_RATIO else ""),
                  soft=True),
            Check("fits_video", speed <= MAX_TEMPO and voice_end <= duration - FITS_TAIL_S + FITS_OVERRUN_S,
                  round(voice_end, 2), f"<= {duration - FITS_TAIL_S:.1f} s (+{FITS_OVERRUN_S:g} s tolerated)",
                  f"speed {speed}x" if speed > 1 else ""),
            Check("script_matches_screen", not numbers, len(numbers), "0 problems", "; ".join(numbers)),
            *layout.sync_checks(script, audio.language, duration),
        ]
        method = "scene" if windows else "continuous"
        locked = script_locked(plan) or plan.quote_only
        coverage = coverage_of(layout.spans, duration)
        retry = {"speech_coverage"} if not locked and coverage < MIN_COVERAGE_TO_AVOID_RETRY else set()
        if source_ratio > AUDIBLE_CLIP_RATIO:
            retry.add("tts_clipping")
        take = Take("speech", mixed, transcript, script, layout.spans, method, checks,
                    line_windows=layout.line_windows, script_problems=layout.script_problems(script, duration, locked=locked),
                    timing_note=f"scene windows from the {source}" if windows else f"fallback: {source}", retry=retry,
                    caption_lines=caption_lines, joined_transcript=joined_transcript)
        return take, plan

    # --- song ------------------------------------------------------------------------------

    async def _song(self, studio: AudioStudio, plan: MotionPlan, duration: int, work: Path, attempt: int) -> tuple[Take, MotionPlan]:
        audio = plan.audio
        lyrics = [line.text for line in plan.narration.lines]
        model = await studio.music_model()
        if model:
            raw = await studio.sing_with_model(
                "\n".join(lyrics), model=model, language=audio.language, gender=audio.voice_gender, tone=audio.tone,
                seconds=audio_window("song", duration), stem=work / f"song-{attempt}", workdir=work,
            )
            placement = Placement(offset_s=0.0, fade_s=SONG_FADE_OUT_S)
            mixed = await master(raw, work / f"song-{attempt}-mix.wav", duration=duration, placement=placement, workdir=work)
            heard_from = mixed
            # A music model's vocals sit over the music, so there are no pauses to detect:
            # the lyrics follow the storyboard's scene timing.
            end = duration - SONG_FADE_OUT_S / 2
            planned = [(line.start, line.end) for line in plan.narration.lines]
            windows, _ = scene_timing(plan, duration)
            if windows:
                planned = [windows[s] for s in assign_scenes(planned, windows)]
            times = [(min(a, end - 1.0), min(b, end)) for a, b in planned]
            method, fits, length = "scene_timing", True, duration
        else:
            raw = await studio.sing_with_voice(
                "\n".join(lyrics), voice=audio.voice, language=audio.language, tone=audio.tone, bpm=SONG_BPM,
                stem=work / f"song-{attempt}", workdir=work,
            )
            trimmed, pauses, sung = await _trim_to_speech(raw, work)
            window = audio_window("song", duration)
            tempo = min(MAX_TEMPO, sung / window) if sung > window else 1.0
            fits = sung / tempo <= window + 0.05
            bed = await instrumental_bed(work / f"bed-{attempt}.wav", duration, work, bpm=SONG_BPM)
            placement = Placement(offset_s=SPEECH_LEAD_IN_S, tempo=tempo, fade_s=SONG_FADE_OUT_S)
            mixed = await master(trimmed, work / f"song-{attempt}-mix.wav", duration=duration, placement=placement,
                                 workdir=work, bed=bed)
            heard_from = trimmed
            scaled = [(SPEECH_LEAD_IN_S + a / tempo, SPEECH_LEAD_IN_S + b / tempo) for a, b in pauses]
            start, end = SPEECH_LEAD_IN_S, min(duration, SPEECH_LEAD_IN_S + sung / tempo)
            times = place_lines(lyrics, speech_start=start, speech_end=end, pauses=scaled, language=audio.language)
            method = "silencedetect" if any(start < a and b < end for a, b in scaled) else "proportional"
            length = round(sung / tempo + SPEECH_LEAD_IN_S, 2)
        transcript = await _transcribe(studio, heard_from, audio.language, work)
        error = cer(" ".join(lyrics), transcript, audio.language, free_ends=True)
        ratio = language_ratio(transcript, audio.language)
        checks = [
            Check("transcript_cer", error < self._settings.song_max_cer, error, f"< {self._settings.song_max_cer}"),
            Check("language", ratio >= LANGUAGE_MIN_RATIO, ratio, f">= {LANGUAGE_MIN_RATIO} {audio.language}"),
            Check("fits_video", fits, length, f"<= {duration} s"),
            Check("generator", True, model or "tts_sung_over_ffmpeg_bed", "", "real music model" if model else "fallback: no music model"),
        ]
        return Take("song", mixed, transcript, lyrics, times, method, checks, music_model=model or ""), plan

    # --- translation ---------------------------------------------------------------------

    async def _translate(self, original: list[Cue], lang: str, other: str, duration: int, report: QualityReport) -> list[Cue]:
        source = [cue.text for cue in original]
        issues: list[str] | None = None
        for attempt in (1, 2):
            translation = await self._linguist.translate(source, lang, other, issues=issues)
            checks = deterministic_checks(source, translation.lines, translation.protected_terms)
            if checks[0].passed:
                review = await self._linguist.review(source, translation.lines, lang, other)
                checks += review_checks(review)
                issues = review.issues
            else:
                issues = [f"Return exactly {len(source)} lines."]
            issues = [*(issues or []), *(f"{c.name}: {c.detail or c.value}" for c in checks if not c.passed)]
            if report.record("translation", checks, attempt=attempt):
                return _translated_cues(original, translation.lines, other, duration)
        raise QualityError("translation failed after repair")


def _original_caption_lines(take: Take, language: str) -> list[str]:
    if take.mode == "song":
        # Sung ASR is too lossy to display; use the lyrics as the existing subtitle stage does.
        return take.script
    return take.caption_lines or align_transcript(take.script, take.transcript, language)


def _take_quote_check(plan: MotionPlan, take: Take) -> Check:
    audio = plan.audio
    caption_text = ""
    if audio is not None and audio.language in audio.burn_languages:
        # Count only lines with a positive on-screen duration; use the same text and
        # normalization as the subtitle stage, never an unverified intended quote.
        texts = _original_caption_lines(take, audio.language)
        caption_text = " ".join(display_text(text, audio.language)
                                for (start, end), text in zip(take.line_times, texts) if end > start)
    return quote_check(plan, burned_caption_text=caption_text)


def scene_timing(plan: MotionPlan, duration: int) -> tuple[list[tuple[float, float]], str]:
    """The scene windows the voice is placed in, and where they came from (or why there are none).

    Uses pre-injection windows when available so voice and subtitle timing stays on the
    original scene boundaries, unaffected by the overlap extension.
    """
    from .motion_transitions import pre_injection_windows as _pre_inj
    pre = _pre_inj(plan)
    if pre:
        windows = scene_windows(pre, duration)
        if windows:
            return windows, "composition (pre-injection)"
    windows = composition_scenes(plan.html, duration)
    if windows:
        return windows, "composition"
    windows = scene_windows([(scene.start, scene.duration) for scene in plan.scenes], duration)
    if windows:
        return windows, "storyboard (the composition has no timed scenes)"
    return [], "neither the composition nor the storyboard has timed scenes"


# Checks a better script can fix: the director rewrites the lines when one of them fails.
SCRIPT_SYNC_CHECKS = {"voice_sync_late_s", "subtitle_sync_late_s", "speech_coverage", "fits_video"}
# Checks on how the take sounds: the repair voices every line again instead of reusing clips.
TAKE_CHECKS = {"transcript_cer", "caption_fidelity", "language", "mid_speech_silence_s", "clipping_samples", "tts_clipping"}


def _log_warnings(section: str, take: Take) -> None:
    warnings = [f"{c.name}={c.value}" for c in take.checks if c.warning]
    if warnings:
        log.info("motion %s passed with warnings: %s", section, ", ".join(warnings))


def _free_scene(layout: "Layout", windows: list[tuple[float, float]], duration: int) -> tuple[tuple[float, float], float] | None:
    """A scene no line is voiced in, with room for a short line: its window and the seconds a
    line may take there. The last such scene is preferred (a call to action closes a video)."""
    used = set(layout.line_windows)
    free = []
    for i, window in enumerate(windows):
        if window in used:
            continue
        at, limit = scene_limits(i, windows, duration, lead_in=SPEECH_LEAD_IN_S, tail=SPEECH_TAIL_S)
        if limit - at >= MIN_ADDED_LINE_S:
            free.append((window, round(limit - at, 2)))
    return free[-1] if free else None


MIN_ADDED_LINE_S = 1.2  # a scene shorter than this has no room for a line of its own


@dataclass
class Layout:
    """Where every voiced line sits, and how well that matches the scenes."""

    lengths: list[float]
    spans: list[tuple[float, float]]
    tempos: list[float]
    rooms: list[float]  # seconds each line may take inside its scene
    line_windows: list[tuple[float, float]]  # each line's scene window ([] without scene timing)
    overflow: dict[int, float]  # line -> speed-up it would need (only above MAX_TEMPO)

    def fit_tail(self, duration: int) -> None:
        """Speed the last line up a touch when the voice ends just past its window.

        A take whose last line runs a few hundredths of a second long needs no new script:
        atempo up to FIT_TEMPO pulls it back inside, which no listener can hear. A longer
        overrun is left alone for the gate and the rewrite to deal with.
        """
        if not self.spans:
            return
        limit = duration - FITS_TAIL_S
        last = max(range(len(self.spans)), key=lambda i: self.spans[i][1])
        start, end = self.spans[last]
        overrun = round(end - limit, 4)
        if not 0 < overrun <= FITS_OVERRUN_S:
            return
        spoken = end - start
        nudge = spoken / max(spoken - overrun, 1e-3)
        if nudge > FIT_TEMPO or self.tempos[last] * nudge > MAX_TEMPO:
            return
        self.tempos[last] = round(self.tempos[last] * nudge, 4)
        self.spans[last] = (start, round(limit, 4))

    def _cap(self, i: int, words: int) -> int:
        return max(1, int(words * self.rooms[i] / max(self.lengths[i], 0.1) * 0.9))

    def fit_problems(self, script: list[str]) -> list[str]:
        return [
            f"Line {i + 1} is spoken for {self.lengths[i]:.1f} s but has only {self.rooms[i]:.1f} s while its scene "
            f"is on screen: use at most {self._cap(i, word_count(script[i]))} words in that line."
            for i in sorted(self.overflow)
        ]

    def word_target(self, script: list[str]) -> int:
        return max(3, sum(self._cap(i, word_count(t)) if i in self.overflow else word_count(t) for i, t in enumerate(script)))

    def sync_checks(self, script: list[str], language: str, duration: int) -> list[Check]:
        coverage = coverage_of(self.spans, duration)
        # A short voice is a weaker video, not a broken one: a warning once the repair is spent.
        checks = [Check("speech_coverage", coverage >= MIN_SPEECH_COVERAGE, coverage, f">= {MIN_SPEECH_COVERAGE}", soft=True)]
        if not self.line_windows:
            return checks
        cues = build_cues([(a, b, display_text(t, language)) for (a, b), t in zip(self.spans, script)], duration)
        return [
            *sync_of(self.spans, self.line_windows).checks("voice_sync"),
            *cue_sync(cues, self.spans, self.line_windows).checks("subtitle_sync"),
            *checks,
        ]

    def script_problems(self, script: list[str], duration: int, *, locked: bool = False) -> list[str]:
        """What the director should change when the sync or coverage checks fail. A script
        locked by its quote is never asked to grow."""
        problems = []
        last_end = max((b for _, b in self.spans), default=0.0)
        for i, (_, end) in enumerate(self.spans):
            scene_end = self.line_windows[i][1] if self.line_windows else duration
            # Late into the next scene, still too long at the top speed-up, or (the last line)
            # running past the end the voice must leave free.
            if (end > scene_end + SYNC_LATE_S or i in self.overflow
                    or (end == last_end and end > duration - FITS_TAIL_S + FITS_OVERRUN_S)):
                problems.append(f"Line {i + 1} is spoken for {self.lengths[i]:.1f} s but its scene leaves "
                                f"{self.rooms[i]:.1f} s: use at most {self._cap(i, word_count(script[i]))} words in that line.")
        coverage = coverage_of(self.spans, duration)
        if coverage < MIN_SPEECH_COVERAGE and not locked:
            targets = [max(word_count(t) + 1, round(word_count(t) * self.rooms[i] * 0.85 / max(self.lengths[i], 0.1)))
                       for i, t in enumerate(script)]
            problems.append(
                f"The voice covers only {coverage:.0%} of the {duration} s video; it must cover at least "
                f"{MIN_SPEECH_COVERAGE:.0%}. Make the lines longer so each fills most of its scene: "
                + ", ".join(f"line {i + 1} about {n} words" for i, n in enumerate(targets)) + "."
            )
        return problems


def _layout(lengths: list[float], plan: MotionPlan, windows: list[tuple[float, float]], duration: int) -> Layout:
    if windows:
        scenes = assign_scenes([(line.start, line.end) for line in plan.narration.lines], windows)
        spans, tempos, needed = place_in_scenes(lengths, scenes, windows, duration, max_tempo=MAX_TEMPO,
                                                lead_in=SPEECH_LEAD_IN_S, tail=SPEECH_TAIL_S)
        rooms = []
        for i, scene in enumerate(scenes):
            members = [j for j, s in enumerate(scenes) if s == scene]
            at, limit = scene_limits(scene, windows, duration, lead_in=SPEECH_LEAD_IN_S, tail=SPEECH_TAIL_S)
            room = max(0.1, limit - at - LINE_GAP_S * (len(members) - 1))
            rooms.append(round(room * lengths[i] / max(sum(lengths[j] for j in members), 1e-3), 2))
        overflow = {i: needed[s] for i, s in enumerate(scenes) if needed[s] > MAX_TEMPO}
        layout = Layout(lengths, spans, tempos, rooms, [windows[s] for s in scenes], overflow)
        layout.fit_tail(duration)
        return layout
    window = audio_window("speech", duration)
    total = sum(lengths) + 0.25 * (len(lengths) - 1)
    need = round(max(1.0, total / window), 4)
    tempo = min(need, MAX_TEMPO)
    spans = continuous_spans([n / tempo for n in lengths], lead_in=SPEECH_LEAD_IN_S)
    rooms = [round(window * n / max(total, 1e-3), 2) for n in lengths]
    overflow = {i: need for i in range(len(lengths))} if need > MAX_TEMPO else {}
    layout = Layout(lengths, spans, [tempo] * len(lengths), rooms, [], overflow)
    layout.fit_tail(duration)
    return layout


def _translated_cues(original: list[Cue], lines: list[str], language: str, duration: int) -> list[Cue]:
    """Same timing as the original, line for line. A translated line longer than one cue is
    split inside its own time window, so the overall timing never shifts."""
    cues: list[Cue] = []
    for cue, text in zip(original, lines):
        text = display_text(text, language)
        pieces = split_text(text)
        span = cue.end - cue.start
        if len(pieces) > 1 and span / len(pieces) < 1.0:
            pieces = [text]  # not enough time to split: the line check will report it
        total = sum(len(p) for p in pieces)
        t = cue.start
        for piece in pieces:
            share = span * len(piece) / total
            cues.append(Cue(round(t, 3), round(t + share, 3), piece))
            t += share
    return enforce_timing(cues, duration)


async def _trim_to_speech(raw: Path, work: Path) -> tuple[Path, list[tuple[float, float]], float]:
    """Cut leading and trailing silence. Returns the trimmed take, its pauses and its length."""
    length = await media_duration(raw, work)
    pauses = await silences(raw, work)
    start, end = speech_span(pauses, length)
    start, end = max(0.0, start - 0.05), min(length, end + 0.08)
    trimmed = raw.with_name(raw.stem + "-trim.wav")
    await ffmpeg(["-y", "-v", "error", "-i", str(raw), "-af", f"atrim={start:.3f}:{end:.3f},asetpts=PTS-STARTPTS",
                  "-c:a", "pcm_s16le", str(trimmed)], work)
    shifted = [(max(0.0, a - start), min(end - start, b - start)) for a, b in pauses if b > start and a < end]
    return trimmed, shifted, round(end - start, 3)


async def _transcribe(studio: AudioStudio, path: Path, language: str, work: Path) -> str:
    try:
        return await studio.transcribe(path, language=language, workdir=work)
    except NoSpeechError:
        return ""
