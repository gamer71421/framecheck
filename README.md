# FrameCheck

A local command-line checker for numbered Blender or other render frames copied between machines. A folder can appear complete and still have a missing frame, a zero-byte placeholder, or a different render under the same filename. FrameCheck captures the expected filenames and SHA-256 fingerprints on the render machine, then checks the copy before it goes into an edit.

## Use it

Python 3.8+; no dependencies. For a folder with `shot_0001.exr` through `shot_0240.exr`:

    python3 framecheck.py capture renders --prefix shot_ --extension exr --start 1 --end 240 > frames.json

Only copy the manifest if capture succeeded (exit 0). The shell may leave an empty file if capture fails. Copy the frames and the manifest to the destination, then run:

    python3 framecheck.py verify copied-renders frames.json

Use `--step` for stepped renders and `--digits` for different zero-padding. Windows users can use `py -3` in place of `python3`; when redirecting capture output, use Command Prompt or a shell that writes UTF-8 (classic PowerShell 5 redirection defaults to UTF-16).

Exit 0 means the expected files match; 1 means missing, blank, or changed files; 2 means bad input. No uploads, project edits, or automatic cleanup. Use after the renderer or transfer has stopped writing. Extra files are ignored, so encode only the declared frame range. The manifest identifies bytes, not whether a frame looks right, and isn't signed; keep the original manifest from the source you trust.

## Verified handoff example

Rendered four 64×64 PNGs in Blender 4.3.2, verified the clean copy, then removed only frame 3. An FFmpeg 7.1.5 image2 encode of that copy exited successfully and produced a two-frame video. FrameCheck rejected the same copy and named the missing PNG. This is one test of a numbered sequence, not a claim about every encoder, version, or option.

## Test

    python3 -m unittest -v

Tests use synthetic bytes; no Blender install or private assets required.

## License

[MIT](LICENSE).
