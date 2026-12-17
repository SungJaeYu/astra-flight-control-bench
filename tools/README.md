# Rebuild the figures and film

For the Astra and PID comparison, follow the [replay and media instructions](../reasoning/README.md#offline-verification). The commands below build the original Low study.

Run from the project root after unpacking the logs and running `python -m analysis.analyze`. These optional tools do not call an AI model. The movie uses a programmatically drawn aircraft and scene. The heading, pitch, bank, position and command timing come from the re-simulated flights.

~~~sh
python -m pip install -r tools/requirements.txt
python tools/report.py --data results/low/viewer-data.json --out demo/low
python tools/render.py --root . --out demo/low --repeats 10
~~~

The video renderer uses FFmpeg with libx264 and fontconfig to locate Inter and DejaVu Sans Mono. Pass `--fonts` with a folder containing Inter_400Regular.ttf, Inter_700Bold.ttf and DejaVuSansMono.ttf to select the fonts explicitly. Fonts and encoder versions may change the binary output. The PDF uses Vera from ReportLab. The prompts, raw measurements and scores are independent of these presentation dependencies.

Use `sh tools/preview.sh` after rendering to create the looping 15-second approach excerpt used in the [original Low study](../docs/low.md).
