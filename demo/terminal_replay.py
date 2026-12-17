#!/usr/bin/env python3
"""Presentation-only replay of recorded V3 commands. Never executes those commands."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import textwrap

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = '/home/investigator/take-home-demo-v3-fbde61e/'
SOURCE = ROOT / 'evidence/CombinedDemo/fbde61e/demo-proof/combined-commands.json'
FPS, WIDTH, HEIGHT = 10, 1600, 1000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def display_arg(arg):
    if arg == '/usr/bin/python3':
        return 'python3'
    if arg.startswith(ORIGINAL):
        return arg[len(ORIGINAL):]
    prefix = '/home/investigator/'
    if arg.startswith(prefix):
        return '../' + arg[len(prefix):]
    return arg


def caption(chapter, line):
    if chapter == 0:
        if line.startswith('BUILD') or line.startswith('1 Independent'):
            return 'Five independent EROFS builds support six logical pairs. Only selected pairs are executed.'
        if line.startswith(('PYTHON', 'HARNESS', 'DEPENDENCY', '.', '1 passed', '2 On-demand')) or not line:
            return 'The recorded container runs real Python dependencies from the mounted harness.'
        if line.startswith(('3 Concurrent', 'REFS', '5 A cleaned')):
            return 'Private writes stay isolated. Cleaning runtime A preserves the shared lowers needed by B.'
        if line.startswith(('H1 ', '4 Independent')):
            return 'Publish harness v2 independently. Existing runtime B stays pinned to harness v1.'
        return 'Historical benchmark: three samples per method; local inputs ready; host page cache uncontrolled. No compelling overall speedup.'
    if chapter == 1:
        return 'Analytical projection, not a large-scale run. Build counts and break-even depend on the configured cost assumptions.'
    return 'All filesystem phase costs are assumptions. Shared pre-unpacked and lazy baselines are included; validation reuse is not implemented.'


def build_timeline(records):
    if len(records) != 3 or any(r['exit_code'] != 0 for r in records):
        raise ValueError('Expected exactly three successful recorded commands')
    chapters = []
    start = 6.0
    for index, record in enumerate(records):
        args = [display_arg(x) for x in record['argv']]
        # Same argv, shortened source-root paths only. Continuations are shell syntax.
        command = args[0]
        for arg in args[1:]:
            command += (' \\\n  ' if arg.startswith('--') else ' ') + arg
        typing_end = start + max(5.0, len(command) / 35)
        at = typing_end + 1.0
        lines = []
        for number, line in enumerate(record['merged_output'].splitlines()):
            lines.append({'at': round(at, 3), 'text': line, 'source_line': number,
                          'caption': caption(index, line)})
            hold = 0.65
            if 'PASS' in line or line.startswith(('REFS', 'H1 ')):
                hold = 3.8
            if line.startswith(('dynamic:', 'proposed:', 'Tiny samples:', '  1000x10', '    proposed non-worse')):
                hold = 5.5
            if index == 2 and 'assumed partial budget' in line:
                hold = 4.0
            at += hold
        end = at + 7.0
        chapters.append({'index': index, 'start': start, 'typing_end': typing_end,
                         'end': end, 'display_command': command, 'actual_argv': record['argv'],
                         'recorded_exit_code': record['exit_code'],
                         'recorded_execution_seconds': record['seconds'], 'lines': lines})
        start = end
    return {'kind': 'RECORDED_COMMAND_REPLAY_NOT_A_NEW_EXECUTION', 'fps': FPS,
            'duration_seconds': math.ceil(start + 6), 'chapters': chapters}


def subtitle_at(timeline, at):
    if at < 6:
        return 'Recorded command replay with animated typing. Original commands and outputs are preserved; presentation timing is edited.'
    for chapter in timeline['chapters']:
        if chapter['start'] <= at < chapter['end']:
            if at < chapter['typing_end'] + 1:
                return ['Run the recorded small prototype: builds, dependency execution, isolation, version pinning and safe cleanup.',
                        'Run the offline scale simulator. This creates no containers, mounts or image artifacts.',
                        'Run the offline filesystem cost model. A 1 GB harness here is an input assumption, not an allocated artifact.'][chapter['index']]
            shown = [line for line in chapter['lines'] if line['at'] <= at]
            return shown[-1]['caption'] if shown else ''
    return 'Replay complete. Core execution is real; benchmark values are historical; simulator outputs are conditional projections.'


def srt_time(seconds):
    ms = round(seconds * 1000)
    return f'{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}'


def subtitles(timeline):
    boundaries = {0.0, float(timeline['duration_seconds'])}
    for c in timeline['chapters']:
        boundaries.update([c['start'], c['typing_end'] + 1, c['end']])
        boundaries.update(x['at'] for x in c['lines'])
    points = sorted(boundaries)
    cues = []
    for a, b in zip(points, points[1:]):
        text = subtitle_at(timeline, a + .001)
        if cues and cues[-1]['text'] == text and abs(cues[-1]['end'] - a) < .001:
            cues[-1]['end'] = b
        else:
            cues.append({'start': a, 'end': b, 'text': text})
    return cues


def render_frame(timeline, at, fonts):
    from PIL import Image, ImageDraw
    mono, small, subtitle, title = fonts
    frame = Image.new('RGB', (WIDTH, HEIGHT), '#09101b')
    d = ImageDraw.Draw(frame)
    d.text((44, 22), 'RUNTIME COMPOSITION', font=title, fill='#ecf4ff')
    d.text((44, 65), 'RECORDED COMMAND REPLAY  |  source fbde61e  |  no new experiment', font=small, fill='#94a9c4')
    d.rounded_rectangle((32, 112, 1568, 822), radius=16, fill='#101c2b', outline='#2b4058', width=2)
    for x, color in [(61, '#ff6469'), (88, '#f8bf50'), (115, '#43ce8a')]:
        d.ellipse((x, 132, x + 14, 146), fill=color)
    active = next((c for c in timeline['chapters'] if c['start'] <= at < c['end']), None)
    names = ['1 / REAL PROTOTYPE', '2 / SCALE SIMULATION', '3 / FILESYSTEM MODEL']
    d.text((166, 129), names[active['index']] if active else 'TERMINAL DEMONSTRATION', font=small, fill='#9db5d2')
    d.line((34, 163, 1566, 163), fill='#2b4058', width=1)
    terminal = []
    if active:
        count = max(0, min(len(active['display_command']), int((at-active['start']) / (active['typing_end']-active['start']) * len(active['display_command']))))
        command = active['display_command'][:count]
        terminal.append(('root@arm64:/home/investigator/take-home-demo-v3-fbde61e# ', '#66dfb3'))
        terminal.extend((line, '#f3d894') for raw in command.split('\n') for line in textwrap.wrap(raw, 103, replace_whitespace=False, drop_whitespace=False) or [''])
        if at < active['typing_end']:
            terminal[-1] = (terminal[-1][0] + ('_' if int(at*2)%2 == 0 else ''), terminal[-1][1])
        else:
            for line in active['lines']:
                if line['at'] <= at:
                    text = line['text']
                    color = '#6ce0b4' if 'PASS' in text else '#d8e4f2'
                    terminal.extend((part, color) for part in textwrap.wrap(text, 103, replace_whitespace=False, drop_whitespace=False) or [''])
            if at >= active['lines'][-1]['at'] + 2:
                terminal.append(('', '#d8e4f2'))
                terminal.append(('[recorded exit status: 0]', '#6ce0b4'))
                terminal.append(('root@arm64:/home/investigator/take-home-demo-v3-fbde61e# _', '#66dfb3'))
    else:
        terminal = [('Recorded session: real commands, original outputs.', '#d8e4f2'),
                    ('Typing and reading pauses are presentation edits.', '#d8e4f2'),
                    ('Paths are shortened relative to the recorded working directory.', '#94a9c4'),
                    ('No command is executed by this video renderer.', '#94a9c4')]
    for n, (text, color) in enumerate(terminal[-22:]):
        d.text((57, 181 + n * 28), text, font=mono, fill=color)
    d.text((45, 842), 'ENGLISH SUBTITLES', font=small, fill='#64c5ff')
    for i, line in enumerate(textwrap.wrap(subtitle_at(timeline, at), 90)):
        d.text((45, 876 + i * 34), line, font=subtitle, fill='#f5f8ff')
    fraction = min(1, at / timeline['duration_seconds'])
    d.rectangle((44, 980, 1556, 985), fill='#26364b')
    d.rectangle((44, 980, 44 + 1512*fraction, 985), fill='#64c5ff')
    return frame


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--plan-only', action='store_true')
    a = p.parse_args()
    records = json.loads(SOURCE.read_text())
    timeline = build_timeline(records)
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out/'timeline.json').write_text(json.dumps(timeline, indent=2)+'\n')
    cues = subtitles(timeline)
    (out/'captions.en.srt').write_text('\n\n'.join(f"{n}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n" + '\n'.join(textwrap.wrap(c['text'], 76)) for n,c in enumerate(cues,1))+'\n')
    if a.plan_only:
        return
    from PIL import ImageFont
    import imageio_ffmpeg
    fonts = [ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', size) for size in (23,20,27,32)]
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    argv = [ffmpeg,'-y','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','rgb24','-s',f'{WIDTH}x{HEIGHT}',
            '-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','22','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'live.mp4')]
    with (out/'encoder.log').open('w') as log:
        encoder = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=log, stderr=log)
        for n in range(timeline['duration_seconds']*FPS):
            frame = render_frame(timeline, n/FPS, fonts)
            if n in (0, 200, 550, 900, 1200):
                frame.save(out/f'frame-{n:04}.png')
            encoder.stdin.write(frame.tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError('Video encoder failed; see encoder.log')
    original_video = ROOT/'output/demo/v3-fbde61e/live.mp4'
    provenance = {'kind':timeline['kind'], 'recorded_execution_source':'fbde61e953788b68c640972d9ea59f35315d09ce',
                  'render_source':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                  'inputs':{str(path.relative_to(ROOT)):digest(path) for path in (SOURCE, original_video, ROOT/'output/demo/v3-fbde61e/events.json')},
                  'video_sha256':digest(out/'live.mp4'), 'captions_sha256':digest(out/'captions.en.srt'),
                  'duration_seconds':timeline['duration_seconds'], 'frames':timeline['duration_seconds']*FPS,
                  'encoder_exit_code':0, 'actual_commands_executed_by_renderer':False,
                  'editing':'Animated typing, line pacing, scrolling, shortened paths and English explanatory subtitles. All recorded command output lines retained.',
                  'scope':'No VM access, benchmark rerun, runtime change or validation-reuse implementation.'}
    (out/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    print(json.dumps(provenance,indent=2))


if __name__ == '__main__':
    main()
