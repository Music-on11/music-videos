# Nightly run

Make **one** new song with a full video **and a Short**, check both, and send them to YouTube as **private**. The owner listens and decides what goes public.

1. Work in a clone of this repository. Everything needed (numpy, scipy, opencv, pillow, ffmpeg) is already installed.
2. Read `catalog.json`. Add one new entry with a new title, a seed nobody has used, and a combination of genre, key, chords, place, sky and vehicle that isn't already there. Rotate genres; the last three entries should not repeat.
   - Options for music are in `make_track.py`: `BEATS` plus `four`, `tropical`, `broken`, `chill` for drums; `lines` for bass; `keys`; `lead`; `plan` for sections. Chords are scale degrees 0 to 6 (0=I, 5=vi).
   - Options for looks are in `make_music_video.py`: `SKIES`, `CARS`, `LANDS`, `makers` (roadside), `scene` drive or sail, `viz` rays, ring or none. Keep the first `sun` number at 240 or less so it stays clear of the title, unless `moon` is set or the place is a city.
   - Keep songs between 2:15 and 2:50. Titles and descriptions are original: no artist names, no song names, no lyrics.
   - Give the entry a `youtube_title`: `<moment people search for> | <Genre> (<Song Title>)`, under 80 characters. Follow the ones already there. The song title must match the one drawn on screen.
   - Add the song to `shorts.json`: a `hook` of two to six words and the `genre`. The hook has to be true of what is on screen (there is other traffic on every road, so nothing like "nobody else on the road"). Don't reuse a hook.
3. `python3 make_track.py "Title" "Title.wav"`, then `python3 make_music_video.py "Title.wav" --preview`. Look at the preview before the full render. Fix anything that looks wrong.
4. `python3 make_music_video.py "Title.wav" --quality 21` takes about 10 minutes. Run it in the background and wait in steps of under 10 minutes. Check a few frames of the result.
   Then make the Short: `python3 make_short.py "Title.wav" --preview`, look at it, and run it again without `--preview` (about 3 minutes). It starts on the drop, so `plan` needs a `drop` of at least 12 bars.
5. The file must be under 99 MB. Push it and its thumbnail to the `media` branch as `<slug>/<slug>.mp4` and `.jpg`, and the Short as `shorts/<slug>.mp4`. Push the new `catalog.json` and `shorts.json` entries to `main`.
6. In Metricool (brand 9332293), look at the scheduled posts first. The channel stopped at 8 uploads in 24 hours, so never have more than 6 in any 24 hours, counting Shorts. If there is only room for one tonight, the full video goes first and the Short takes the next free time, even if that is days later. Schedule the video for YouTube at the next free time: category MUSIC, madeForKids false, **privacy private**, title, description and tags from `youtube.json`, media (and thumbnail, for the full video) from `https://raw.githubusercontent.com/Music-on11/music-videos/media/...`.
   The Short is a separate YouTube post with type `short`, using the title, description and tags in `shorts/<Title>.json`, and must upload after its full video.
7. Check yesterday's posts. If one failed because of the upload limit, reschedule it once for a day later. Don't try any other way round the limit.
8. On Sundays, also build a mix of three or four videos already on the `media` branch with `make_mix.py` (under 15 minutes) and schedule it the same way.
9. Never make anything public, never delete or edit videos that are already on the channel, and never force-push.
