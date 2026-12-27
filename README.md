# music-videos

Code that writes original instrumentals and turns them into animated music videos.

- `catalog.json`: each track's title, description, music style and look
- `make_track.py`: writes the music: `python make_track.py "Slow Tide" "Slow Tide.wav"`
- `make_music_video.py`: makes the video, thumbnail and YouTube details: `python make_music_video.py "Slow Tide.wav"`

It also works with your own songs: `python make_music_video.py song.mp3 --title "My Song" --artist "My Name"`

Setup: `pip install numpy scipy opencv-python pillow imageio-ffmpeg`

Finished videos are on the `media` branch.
