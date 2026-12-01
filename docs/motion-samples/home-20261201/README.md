# Home motion samples: real VPS attempts

The owner requested several real five-second films from the existing motion tool on
naderico.pro, and explicitly prohibited Sarovi. Both initial UI submissions used
Jarvis, square1080x1080,5seconds, minimal style, general category, no audio/subtitles.
Both failed at planning; no video was generated. These are failure receipts, not
portfolio samples or passing acceptance evidence. Paid attempts were stopped.

First job: `abc4bfdd29c74415b1b6ecca66546285`. Opus returned an invalid `concept.beats`
shape; fallback omitted scenes/palette. Second job:
`cd3de2176d0748188f65f8634e09f0d3`. A simplified three-beat brief hit the same Opus
field-type rejection; fallback omitted scene duration/archetype fields. The precise
invalid input type was not retained, so no null-only root cause is asserted.

The prepared fix enables one bounded schema-correction call for Jarvis, reusing the
existing correction mechanism while retaining full validation and sanitizer gates.
It does not coerce invalid beats or fabricate required scene fields. The runtime has
not been updated. Home gallery code remains a local draft pending actual films.
