# Record a show as a video

Run it in the background; it takes about 2.5 seconds per second of video. On Windows with an NVIDIA card the wrapper keeps the machine usable:

```bash
python "<skill>/scripts/run_capped.py" --cpu 40 python "<skill>/scripts/video.py" "<page.html>"
```

- While a game is running, use `--cpu 20 --limit 80` instead. On a busy machine the recording slows down by itself and goes on.
- Everywhere else run `video.py` without the wrapper.

Done when the command prints the path of the MP4 beside the page. The video is silent, 1080p, one loop, and looks as the page does when it opens.
