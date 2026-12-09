"""Unit tests for the soundtrack's pure parts: text normalisation and CER, the audio plan,
subtitle timing and layout, SRT/VTT files, the caption layer, translation checks and music
model discovery. No network, no ffmpeg."""
from __future__ import annotations

import asyncio
import json
import re

import httpx
import pytest

from app.motion_audio import MusicCatalog, clipped_samples
from app.motion_audio_plan import AudioChoice, apply_prompt_audio_intent, resolve_audio, voice_matches
from app.motion_categories import AudioPlan, Classification
from app.motion_models import FORMATS, MotionRequest
from app.motion_prompt import EXAMPLE_HTML, build_narration_input, word_budget
from app.motion_quality import QualityReport, Check, cer, language_ratio, normalize, numbers_in, to_persian_digits
from app.motion_sanitize import persian_split_problems, sanitize_composition
from app.motion_subtitles import (
    MAX_LINE_CHARS, MIN_SPEECH_COVERAGE, Cue, align_transcript, caption_difference_details, caption_fidelity_problems,
    caption_line_problems, assign_scenes, balanced_lines, build_cues,
    caption_band, caption_layer, check_cues, composition_scenes, continuous_spans, coverage_of, cue_sync,
    enforce_timing, inject_captions, mid_silences, parse_srt, place_in_scenes, place_lines, scene_windows,
    speech_span, sync_of, to_srt, to_vtt,
)
from app.motion_translate import deterministic_checks
from app.speech import VOICES

REEL = FORMATS["reel"]


# --- normalisation and CER ------------------------------------------------------------------


def test_number_words_digits_and_percent_compare_equal():
    assert normalize("Twenty five percent off, one hundred and five cups!", "en") == "25 percent off 105 cups"
    assert normalize("25% off, 105 cups", "en") == "25 percent off 105 cups"
    assert normalize("بیست و پنج درصد تخفیف", "fa") == normalize("۲۵٪ تخفیف", "fa")
    # Arabic letter variants, ZWNJ and diacritics do not count as errors.
    assert normalize("كتاب مي‌خواهم", "fa") == normalize("کتاب میخواهم", "fa")


def test_cer_and_free_ends_for_songs():
    assert cer("Fresh coffee, twenty percent off.", "Fresh coffee 20% off", "en") == 0.0
    assert 0 < cer("Fresh coffee every morning", "Fresh toffee every mourning", "en") < 0.15
    assert cer("hello", "", "en") == 1.0
    lyrics = "Fresh coffee in the morning light"
    sung = "Oh yeah! Fresh coffee in the morning light, yeah yeah"
    assert cer(lyrics, sung, "en") > 0.3
    assert cer(lyrics, sung, "en", free_ends=True) == 0.0


def test_language_ratio_and_numbers():
    assert language_ratio("سلام دنیا", "fa") == 1.0 and language_ratio("hello world", "fa") == 0.0
    assert numbers_in("۲۰٪ off 1,000 and 3.5") == numbers_in("20% off 1000 and 3.5")
    assert to_persian_digits("SALE20 gives 20% off") == "SALE20 gives ۲۰٪ off"


def test_quality_report_superseded_section_does_not_gate():
    report = QualityReport()
    report.record("song", [Check("transcript_cer", False, 0.6, "< 0.3")], attempt=2)
    assert not report.passed
    report.supersede("song", "fell back")
    report.record("voice", [Check("transcript_cer", True, 0.02, "< 0.1")])
    assert report.passed and report.as_dict()["sections"]["song"]["gating"] is False


# --- the audio plan -------------------------------------------------------------------------


def test_classifier_answer_with_and_without_audio_block():
    old = Classification.model_validate({"category": "quote", "confidence": 0.9, "reason": "A quote"})
    assert old.audio is None
    new = Classification.model_validate({
        "category": "quote", "confidence": 0.9, "reason": "نقل‌قول",
        "audio": {"audio_mode": "speech", "language": "fa", "voice_gender": "male", "tone": "calm",
                  "subtitle_languages": ["fa", "en", "fa"], "reason": "نقل‌قول فارسی"},
    })
    assert new.audio.audio_mode == "speech" and new.audio.subtitle_languages == ["fa", "en"]
    with pytest.raises(ValueError):
        Classification.model_validate({"category": "quote", "confidence": 1, "reason": "x", "audio": {"audio_mode": "opera"}})


def test_resolve_audio_follows_the_plan_and_user_overrides_each_field():
    plan = AudioPlan(audio_mode="speech", language="fa", voice_gender="male", tone="calm", subtitle_languages=["fa", "en"], reason="r")
    auto = resolve_audio(AudioChoice(), plan, available=True)
    assert (auto.mode, auto.language, auto.voice, auto.subtitles, auto.user_set) == ("speech", "fa", "Charon", "both", [])
    assert auto.burn_languages == ["fa", "en"]

    forced = resolve_audio(AudioChoice(audio_mode="song", voice="Achernar", subtitles="translation"), plan, available=True)
    assert (forced.mode, forced.language, forced.voice, forced.voice_gender) == ("song", "en", "Achernar", "female")
    assert forced.subtitles == "translation" and forced.burn_languages == ["fa"]
    assert set(forced.user_set) == {"audio_mode", "voice", "subtitles"}

    silent = resolve_audio(AudioChoice(audio_mode="none", subtitles="both"), plan, available=True)
    assert silent.mode == "none" and silent.subtitles == "none" and silent.voice == ""

    nothing = resolve_audio(AudioChoice(), AudioPlan(audio_mode="none"), available=True)
    assert nothing.mode == "none"

    unavailable = resolve_audio(AudioChoice(audio_mode="speech"), plan, available=False)
    assert unavailable.mode == "none" and unavailable.note == "audio_unavailable"

    requested = apply_prompt_audio_intent(
        AudioChoice(language="en"),
        "Add a calm English female voice-over and synchronized English subtitles.",
    )
    explicit = resolve_audio(requested, AudioPlan(audio_mode="none", language="en"), available=True)
    assert explicit.mode == "speech" and explicit.subtitles == "original"
    assert set(explicit.user_set) == {"audio_mode", "language", "subtitles"}

    silent_request = apply_prompt_audio_intent(AudioChoice(), "No voice-over and no subtitles; keep it silent.")
    assert silent_request.audio_mode == "none"

    ui_voice = apply_prompt_audio_intent(AudioChoice(audio_mode="speech"), "Silent film.")
    assert ui_voice.audio_mode == "speech"

    ui_silent = apply_prompt_audio_intent(AudioChoice(audio_mode="none"), "Add a voice-over")
    assert ui_silent.audio_mode == "none"


def test_voice_language_compatibility_and_request_defaults():
    assert voice_matches("Sulafat", "fa") and not voice_matches("Sulafat", "en") and voice_matches("auto", "en")
    request = MotionRequest(prompt="hello there")
    assert (request.audio_mode, request.voice, request.language, request.subtitles) == ("auto",) * 4
    # The request's voice list is exactly the audio visualizer's voices.
    allowed = set(MotionRequest.model_fields["voice"].annotation.__args__) - {"auto"}
    assert allowed == set(VOICES)


def test_word_budget_fits_the_video_length():
    assert word_budget("speech", "en", 10) == 23  # 2.5 w/s over 9.2 s
    assert word_budget("speech", "fa", 10) == 20  # 2.2 w/s
    assert word_budget("song", "en", 8) < word_budget("speech", "en", 8)
    brief = build_narration_input(mode="speech", language="fa", tone="calm", gender="male", duration=10, caption_band_px=180)
    assert "at most 20 words" in brief and "Persian digits" in brief and "180" in brief
    assert build_narration_input(mode="none", language="en", tone="", gender="female", duration=10) == ""


# --- timing ---------------------------------------------------------------------------------


def test_lines_snap_to_pauses():
    lines = ["Fresh coffee.", "Roasted this morning.", "Twenty percent off your first bag."]
    pauses = [(1.2, 1.5), (2.6, 3.2)]
    times = place_lines(lines, speech_start=0.3, speech_end=5.1, pauses=pauses)
    assert len(times) == 3 and times[0][0] == 0.3 and times[-1][1] == 5.1
    assert times[0][1] == pytest.approx(1.35) and times[1][1] == pytest.approx(2.9)


def test_speech_span_and_mid_silences():
    pauses = [(0.0, 0.3), (1.2, 1.5), (2.6, 4.4), (5.0, 5.4)]
    assert speech_span(pauses, 5.4) == (0.3, 5.0)
    assert mid_silences(pauses, 5.4) == [0.3, 1.8]


# --- cues and files -------------------------------------------------------------------------


def test_cues_respect_line_length_count_duration_and_order():
    long = "This is a much longer subtitle line that certainly will not fit within two lines of forty two characters each"
    cues = build_cues([(0.0, 0.4, "Hi"), (0.4, 6.0, long), (6.0, 6.3, "End")], 7)
    checks = {c.name: c for c in check_cues(cues, 7, "en")}
    assert all(c.passed for c in checks.values()), checks
    assert all(len(line) <= MAX_LINE_CHARS for cue in cues for line in balanced_lines(cue.text))
    assert all(b.start >= a.end for a, b in zip(cues, cues[1:]))


def test_cue_gate_catches_each_rule():
    bad = [Cue(0, 0.5, "x" * 60), Cue(0.4, 2, "y " * 50), Cue(2, 12, "late")]
    failed = {c.name for c in check_cues(bad, 10, "en") if not c.passed}
    assert failed == {"en_line_chars", "en_lines_per_cue", "en_min_on_screen_s", "en_overlaps", "en_within_video"}


def test_enforce_timing_extends_short_cues_and_clips_to_the_video():
    fixed = enforce_timing([Cue(0, 0.3, "a"), Cue(0.3, 0.6, "b"), Cue(9.5, 11, "c")], 10)
    assert all(c.end - c.start >= 1.0 - 1e-9 for c in fixed) and fixed[-1].end == 10


def test_srt_and_vtt_format_round_trip():
    cues = [Cue(0.3, 2.5, "Fresh coffee, roasted this morning."), Cue(2.5, 3661.042, "۲۰٪ تخفیف خرید اول")]
    srt = to_srt(cues)
    assert srt == ("1\n00:00:00,300 --> 00:00:02,500\nFresh coffee, roasted this morning.\n\n"
                   "2\n00:00:02,500 --> 01:01:01,042\n۲۰٪ تخفیف خرید اول\n")
    assert parse_srt(srt) == cues
    vtt = to_vtt(cues)
    assert vtt.startswith("WEBVTT\n\n00:00:00.300 --> 00:00:02.500\n") and "01:01:01.042" in vtt
    assert re.search(r"\d\d:\d\d:\d\d,\d{3}", vtt) is None


# --- scene placement and the sync gate -------------------------------------------------------

EXAMPLE_WINDOWS = [(0.0, 3.4), (3.4, 6.8), (6.8, 10.0)]


def test_scene_windows_come_from_the_composition_root_children():
    assert composition_scenes(EXAMPLE_HTML, 10) == EXAMPLE_WINDOWS
    # Nested timed elements and the root itself are not scenes; a gap before a scene leaves
    # the previous window open until that scene starts.
    html = ("<html><head></head><body><div id='root' data-composition-id='main' data-start='0' data-duration='8'>"
            "<img class='layer' src='background.png'><section class='clip' data-start='0' data-duration='2'>"
            "<span class='clip' data-start='0.5' data-duration='1'>x</span></section>"
            "<section class='clip' data-start='4.5' data-duration='3.5'></section></div>"
            "<div data-start='1' data-duration='1'></div></body></html>")
    assert composition_scenes(html, 8) == [(0.0, 4.5), (4.5, 8.0)]
    assert composition_scenes("<html><body><div data-composition-id='main'></div></body></html>", 8) == []
    assert scene_windows([(6.8, 3.2), (0, 3.4), (3.4, 3.4)], 10) == EXAMPLE_WINDOWS
    # A captioned composition still has the same scenes.
    css, clips = caption_layer([("en", [Cue(0.3, 1.5, "One."), Cue(2.0, 3.0, "Two.")])], REEL)
    assert composition_scenes(inject_captions(EXAMPLE_HTML, css, clips), 10) == EXAMPLE_WINDOWS


def test_lines_are_assigned_one_per_scene_or_by_their_planned_time():
    assert assign_scenes([(0, 1), (1, 2), (2, 3)], EXAMPLE_WINDOWS) == [0, 1, 2]
    # Two lines over three scenes: each goes to the scene under its planned midpoint.
    assert assign_scenes([(0, 5), (5, 10)], EXAMPLE_WINDOWS) == [0, 2]
    # Four lines: two share a scene, never going backwards.
    assert assign_scenes([(0, 2), (2, 3.3), (3.5, 6), (5, 4)], EXAMPLE_WINDOWS) == [0, 0, 1, 1]


def test_each_line_starts_on_its_scene_and_ends_before_the_next():
    spans, tempos, needed = place_in_scenes([1.2, 3.0, 2.4], [0, 1, 2], EXAMPLE_WINDOWS, 10, max_tempo=1.1)
    # Scene 1 after the 0.3 s lead-in, the others 0.15 s after they appear.
    assert spans == [(0.3, 1.5), (3.55, 6.55), (6.95, 9.35)] and tempos == [1.0, 1.0, 1.0]
    assert needed == {0: 1.0, 1: 1.0, 2: 1.0}
    sync = sync_of(spans, EXAMPLE_WINDOWS)
    assert sync.passed and sync.early_s == -0.15 and sync.late_s < 0
    assert coverage_of(spans, 10) == pytest.approx(0.66)


def test_two_lines_in_one_scene_follow_each_other():
    spans, _, _ = place_in_scenes([1.0, 1.0], [1, 1], EXAMPLE_WINDOWS, 10, max_tempo=1.1)
    assert spans == [(3.55, 4.55), (4.75, 5.75)]


def test_a_crowded_scene_is_sped_up_at_most_max_tempo_and_reports_what_it_needed():
    # Scene 2 leaves 6.75 - 3.55 = 3.2 s.
    spans, tempos, needed = place_in_scenes([1.0, 3.4, 1.0], [0, 1, 2], EXAMPLE_WINDOWS, 10, max_tempo=1.1)
    assert tempos[1] == needed[1] == pytest.approx(3.4 / 3.2, abs=1e-3) and spans[1][1] == pytest.approx(6.75, abs=0.01)
    spans, tempos, needed = place_in_scenes([1.0, 5.0, 1.0], [0, 1, 2], EXAMPLE_WINDOWS, 10, max_tempo=1.1)
    assert tempos[1] == 1.1 and needed[1] > 1.5
    late = sync_of(spans, EXAMPLE_WINDOWS)
    assert not late.passed and late.late_s == pytest.approx(3.55 + 5 / 1.1 - 6.8, abs=0.01)
    assert {c.name: c.passed for c in late.checks("voice_sync")} == {"voice_sync_early_s": True, "voice_sync_late_s": False}


def test_sync_gate_bounds_are_inclusive_of_the_tolerances():
    assert sync_of([(3.2, 6.0)], [(3.4, 6.8)]).passed  # 0.2 s early is allowed
    assert not sync_of([(3.19, 6.0)], [(3.4, 6.8)]).passed
    assert sync_of([(3.5, 7.1)], [(3.4, 6.8)]).passed  # 0.3 s into the next scene is allowed
    assert not sync_of([(3.5, 7.11)], [(3.4, 6.8)]).passed


def test_subtitle_sync_matches_each_cue_to_its_voiced_line():
    spans = [(0.3, 1.5), (3.55, 6.55), (6.95, 9.35)]
    cues = build_cues([(a, b, t) for (a, b), t in zip(spans, ["One.", "Two words here.", "Three."])], 10)
    assert cue_sync(cues, spans, EXAMPLE_WINDOWS).passed
    # The bug this gate exists for: cues laid continuously run ahead of their scenes.
    drifted = [Cue(0.3, 1.64, "One."), Cue(1.64, 3.74, "Two words here."), Cue(3.74, 5.86, "Three.")]
    sync = cue_sync(drifted, [(c.start, c.end) for c in drifted], EXAMPLE_WINDOWS)
    assert not sync.passed and sync.early_s == pytest.approx(3.06, abs=0.01)


def test_sample_one_drift_fails_the_gate():
    """The reviewed sample: voice and subtitles laid continuously from 0.3 s, ending at 5.86 s,
    while the composition's scenes start at 0, 2.9 and 6.4 s."""
    windows = [(0.0, 2.9), (2.9, 6.4), (6.4, 10.0)]
    spans = [(0.3, 1.64), (1.64, 3.74), (3.74, 5.86)]
    sync = sync_of(spans, windows)
    assert not sync.passed and sync.early_s > 2
    assert coverage_of(spans, 10) < MIN_SPEECH_COVERAGE


def test_continuous_fallback_lays_lines_back_to_back():
    assert continuous_spans([1.0, 2.0], lead_in=0.3) == [(0.3, 1.3), (1.55, 3.55)]


# --- clipping -------------------------------------------------------------------------------


def test_only_flat_tops_at_full_scale_count_as_clipping():
    from array import array

    # A take normalised to 0 dBFS: single samples touch the ceiling (what AvalAI's TTS returns).
    touching = array("h", [0, 32767, 1000, -32768, 0, 32767, 32767, 0] * 10)
    assert clipped_samples(touching) == 0
    # A waveform cut off at full scale: runs of three or more samples.
    assert clipped_samples(array("h", [0, 32767, 32767, 32767, 0, -32768, -32768, -32768, -32768])) == 7
    assert clipped_samples(array("h", [32767] * 5)) == 5


# --- Persian letter joining -----------------------------------------------------------------


@pytest.mark.parametrize("markup", [
    "<h1><span>ش</span><span>ل</span><span>و</span></h1>",  # per character
    "<p><span class='w'>شلوغی</span><span class='w'>‌ها</span></p>",  # split at the ZWNJ
    "<p><b>شلوغ</b><i>ی‌ها</i></p>",
])
def test_persian_word_split_across_elements_is_a_lint_problem(markup):
    problems = persian_split_problems(f"<html lang='fa'><body>{markup}</body></html>")
    assert len(problems) == 1 and problems[0].startswith("persian_split_word")


@pytest.mark.parametrize("script", [
    "el.textContent.split('').forEach(c => {});",
    "const chars = Array.from(el.textContent);",
    "const chars = [...title.innerText];",
    "new SplitText('#t', { type: 'chars' });",
])
def test_persian_character_animation_in_the_script_is_a_lint_problem(script):
    problems = persian_split_problems(f"<html lang='fa'><body><h1 id='t'>آرامش</h1><script>{script}</script></body></html>")
    assert [p.split(":")[0] for p in problems] == ["persian_split_chars"]


def test_whole_persian_words_and_lines_are_fine():
    ok = ("<html lang='fa'><body><h1><span class='w'>در</span> <span class='w'>میان</span> "
          "<span class='w'>شلوغی‌ها</span></h1><p>آرامش</p><p>یعنی پیدا کردن خودت</p>"
          "<script>tl.from('.w', {opacity: 0, stagger: 0.1}); const parts = 'a,b'.split(',');</script></body></html>")
    assert persian_split_problems(ok) == []
    # Block elements written back to back are separate lines, not one split word.
    assert persian_split_problems("<html><body><h1>آرامش</h1><p>یعنی</p></body></html>") == []
    # English is not affected, even split per character.
    assert persian_split_problems("<html><body><span>S</span><span>top</span><script>x.split('')</script></body></html>") == []
    assert persian_split_problems(EXAMPLE_HTML) == []


def test_subtitles_use_the_script_spelling_for_words_whisper_misspelled():
    lines = ["آرامش یعنی", "پیدا کردن خودت", "در میان شلوغی‌ها."]
    heard = "آرامش یعنی پیدا کردن خودت در میان شلوقی ها."
    assert align_transcript(lines, heard, "fa") == lines
    # A genuinely different word is still shown as heard.
    assert align_transcript(["Fresh coffee today."], "Fresh tea today.", "en") == ["Fresh tea today."]


def test_caption_fidelity_catches_a_single_changed_content_word_below_cer_limit():
    lines = ["هر وب‌سایت، از یه ایده شروع می‌شه.", "ایده‌ات رو شکل بده، مسیرش رو پیدا کن.",
             "حالا وقتشه ایده‌ات، به وب‌سایت تبدیل بشه."]
    transcript = "هر وب‌سایت، از یه ایده شروع می‌شه. ایده‌ات رو شکل بده، مسیرش رو پیدا کن. " \
                 "حالا وقتشه شهیدت؟ به وب‌سایت تبدیل بشه."
    assert cer(" ".join(lines), transcript, "fa") < 0.15
    assert caption_fidelity_problems(lines, transcript, "fa") == ["line 3"]
    assert caption_fidelity_problems(["در میان شلوغی‌ها."], "در میان شلوقی ها.", "fa") == []


def test_caption_fidelity_reports_the_actual_word_difference():
    script = ["ایده‌ات رو به تصویر بکش", "از ایده، تا یه وب‌سایت"]
    captions = ["ایده‌ات رو به تصویر بکش", "از شهیدت تا یه وب‌سایت"]
    assert caption_line_problems(script, captions, "fa") == ["line 2"]
    assert caption_difference_details(script, captions, "fa") == ["line 2: ایده→شهیدت"]


def test_transcript_alignment_keeps_the_line_count():
    lines = ["Fresh coffee.", "Roasted this morning.", "20% off your first bag."]
    heard = "Fresh coffee roasted this morning 20% off your first bag yeah"
    out = align_transcript(lines, heard, "en")
    # Heard words, in the script's spelling; the extra "yeah" is kept as heard.
    assert out == ["Fresh coffee.", "Roasted this morning.", "20% off your first bag. yeah"]
    assert align_transcript(lines, "", "en") == lines


def test_transcript_alignment_does_not_invent_an_omitted_line():
    lines = ["Stop scrolling.", "Win the first three seconds.", "Make every second count."]
    captions = align_transcript(lines, "Stop scrolling. Make every second count.", "en")
    assert captions[1] == ""
    assert caption_line_problems(lines, captions, "en") == ["line 2"]


# --- caption layer --------------------------------------------------------------------------


def test_caption_layer_is_safe_rtl_aware_and_inside_the_safe_area():
    fa = [Cue(0.3, 2.0, "قهوه تازه <b>&</b> ۲۰٪ تخفیف"), Cue(2.0, 4.0, "همین امروز")]
    en = [Cue(0.3, 2.0, "Fresh coffee & 20% off"), Cue(2.0, 4.0, "Today only")]
    css, clips = caption_layer([("fa", fa), ("en", en)], REEL)
    html = sanitize_composition(inject_captions(EXAMPLE_HTML, css, clips), REEL, 10)
    assert "<b>" not in clips and "&lt;b&gt;" in clips
    assert "lang='fa' dir='rtl'" in html and "lang='en' dir='ltr'" in html
    assert html.count("class='clip mv-cap") == 4 and "id='mv-captions'" in html
    # Captions are children of the root, just before it closes, and above the bottom UI band.
    root_close = html.rfind("</div>\n<script>")
    assert html.rfind("mv-cap-1-2") < root_close
    bottoms = [int(b) for b in re.findall(r"bottom:(\d+)px", css)]
    assert min(bottoms) >= REEL.safe_bottom
    assert "letter-spacing" not in css
    assert caption_band(["fa", "en"]) > caption_band(["en"]) > 0


def test_inject_captions_without_tracks_is_a_no_op():
    assert inject_captions(EXAMPLE_HTML, "", "") == EXAMPLE_HTML


# --- translation checks ---------------------------------------------------------------------


def test_translation_checks_line_count_numbers_and_names():
    source = ["Brew Lab: 20% off today.", "Code SALE20 at checkout."]
    good = ["برو لب: ۲۰٪ تخفیف امروز.", "کد SALE20 هنگام پرداخت."]
    assert all(c.passed for c in deterministic_checks(source, good, ["SALE20"]))
    bad_number = ["برو لب: ۳۰٪ تخفیف امروز.", "کد SALE20 هنگام پرداخت."]
    assert {c.name for c in deterministic_checks(source, bad_number, []) if not c.passed} == {"translation_numbers"}
    lost_code = ["برو لب: ۲۰٪ تخفیف امروز.", "کد سیل هنگام پرداخت."]
    assert {c.name for c in deterministic_checks(source, lost_code, ["SALE20"]) if not c.passed} >= {"translation_names"}
    assert not deterministic_checks(source, good[:1], [])[0].passed


def test_offer_phrases_are_translated_but_names_stay_verbatim():
    # Seen in a real run: Opus listed "20% off" as a protected term. It must be translated;
    # its number is held by the numbers check, while a brand name stays letter for letter.
    source = ["Brew Lab beans, 20% off your first bag."]
    target = ["دانه‌های Brew Lab، ۲۰٪ تخفیف برای اولین بسته."]
    assert all(c.passed for c in deterministic_checks(source, target, ["Brew Lab", "20% off", "first bag"]))
    renamed = ["دانه‌های برو لب، ۲۰٪ تخفیف برای اولین بسته."]
    assert {c.name for c in deterministic_checks(source, renamed, ["Brew Lab", "20% off"]) if not c.passed} == {"translation_names"}


# --- music model discovery ------------------------------------------------------------------


def _catalogue(models):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/models") and request.headers["authorization"].startswith("Bearer ")
        return httpx.Response(200, json={"data": models})
    return httpx.MockTransport(handler)


MUSIC = {"id": "google/lyria-3-clip-preview", "available": True, "capabilities": ["audio", "music"],
         "supported_endpoints": ["/v1/studio/audio"], "studio_settings": {"music": True}}
TTS = {"id": "google/gemini-3.8-flash-tts", "available": True, "capabilities": ["audio", "speech"],
       "supported_endpoints": ["/v1/studio/audio"], "studio_settings": {"music": False}}


def test_music_catalogue_finds_a_real_music_model_or_none():
    found = MusicCatalog(api_key="k", base_url="https://s.test/v1", transport=_catalogue([TTS, MUSIC]))
    assert asyncio.run(found.model()) == "google/lyria-3-clip-preview"
    missing = MusicCatalog(api_key="k", base_url="https://s.test/v1", transport=_catalogue([TTS]))
    assert asyncio.run(missing.model()) is None
    disabled = MusicCatalog(api_key="k", base_url="https://s.test/v1", configured="none", transport=_catalogue([MUSIC]))
    assert asyncio.run(disabled.model()) is None
    pinned = MusicCatalog(api_key="k", base_url="https://s.test/v1", configured="other/model", transport=_catalogue([MUSIC]))
    assert asyncio.run(pinned.model()) is None

    def broken(request):
        return httpx.Response(500, json={"error": {"code": "X"}})
    assert asyncio.run(MusicCatalog(api_key="k", base_url="https://s.test/v1", transport=httpx.MockTransport(broken)).model()) is None


def test_classifier_prompt_documents_the_audio_schema():
    from app.motion_categories import CLASSIFIER_PROMPT
    for word in ("audio_mode", "song", "subtitle_languages", "voice_gender", "jingle"):
        assert word in CLASSIFIER_PROMPT
    json.dumps(CLASSIFIER_PROMPT)
