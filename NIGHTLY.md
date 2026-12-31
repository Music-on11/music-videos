# Twice-weekly run (Tuesday and Friday)

Make **one** new song with a full video **and a Short**, check both, and send them to YouTube as **private**. The owner listens and decides what goes public.

The goal is a channel YouTube will accept for monetization. Its policy excludes AI content that is templated, repetitive or looks mass-produced, so each video needs its own idea. Before starting, write one sentence saying what happens in this one that has not happened in any other (a place, an event, a change along the way). If the code can't show it yet, add it to the code. If nothing new can be made, skip the run and say so: no upload is better than a repeat.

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
6. In Metricool (brand 9332293), look at the scheduled posts first. The channel stopped at 8 uploads in 24 hours, so never have more than 6 in any 24 hours, counting Shorts. If there is only room for one tonight, the full video goes first and the Short takes the next free time, even if that is days later. Schedule the video for YouTube at the next free time: category MUSIC, madeForKids false, **isAiGeneratedContent true** (YouTube asks for AI-generated music to be disclosed; this applies to videos, Shorts and mixes), **privacy private**, title, description and tags from `youtube.json`, media (and thumbnail, for the full video) from `https://raw.githubusercontent.com/Music-on11/music-videos/media/...`.
   The Short is a separate YouTube post with type `short`, using the title, description and tags in `shorts/<Title>.json`, and must upload after its full video.
7. Check yesterday's posts. If one failed because of the upload limit, reschedule it once for a day later. Don't try any other way round the limit.
8. On the first Friday of the month, also build a mix of three or four videos already on the `media` branch with `make_mix.py` (under 15 minutes) and schedule it the same way.
9. Never make anything public, never delete or edit videos that are already on the channel, and never force-push.

## Real-footage videos

`make_calm.py` (no drums: water, snow, shore), `make_set.py island`, `make_scenery.py --small --fit 94 --open <clip>` and `make_scenery_short.py` were used for Falling Water, Thin Air, Clear Water and Last Sun. The clips are not in this repository, so a scheduled run can't use them; it makes drawn videos as above.
`suno_songs.json` lists sung songs drafted on Suno's free plan. They must not be used until they have been made again on a paid plan and downloaded through Suno.

## The sound (set by the channel owner, 29 Dec 2026)

Music to dance to: hypnotic and repetitive, a steady catchy beat, a deep groovy bassline, warm, sexy and uplifting, soulful with a gospel feel. This replaces "all genres". Vary the tempo, chords, instruments and scene from one song to the next so no two sound alike. Titles are about a feeling (love, night, moving, rising), never about an object or a little story.

## Real footage cut (30 Dec 2026)

- `suno_video/night.py` cuts real clips to a song's bars (`an.json` is Suno's beat analysis); `flash.py` checks for harsh flashing (keep at or under 6 swings a second).
- Mixkit: check each clip's page. Restricted Licence clips are personal use only, never on the channel.
- Do not use the two Pixabay club clips 1257 and 1258: they show a named DJ and a club logo.

**Owner rule, 30 Dec 2026: no AI-made pictures or video in any video from now on. Real clips only.** The music is still Suno, so keep the AI label on where YouTube asks for it.
- Metricool Free currently allows only 4 YouTube posts a month (all used), so uploads are by hand until that changes.
- `suno_video/club/night.py`: nightlife-only cut (clubs and dancing; owner asked for no mountains or fire in Take Me Higher Still). Picks the longest-unseen moment for each shot and softens strobes.
- Never show the DJ face (owner, 30 Dec): only hands on decks or back of head.
- `suno_video/club/shorts.py`: three upright Shorts with the sung words on screen.
- `suno_video/gold/`: "Into the Gold" (real clips, gold look in verses, full colour in drops) and its Shorts.
- Lyrics rule (owner, 31 Dec): never write songs about the title or an object; real feelings between people; not generic.
