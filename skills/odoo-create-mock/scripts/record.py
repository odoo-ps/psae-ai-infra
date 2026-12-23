#!/usr/bin/env python3
"""Play every step of the page that build.py made in headless Chrome, report problems, and write the copies to share: record.py mocks/<slug> [--all | --clean]

Each finished step is kept in <folder>/_work/recorded.json. A step that did not change is not played again, and a run that was stopped goes on where
it was. `--all` plays every step again. `--clean`, when the mock is finished: removes _work and what stopped runs left of Chrome, and records nothing.
Both hold recorded screens and only the styles those screens use, none of Odoo's JavaScript. The customer copy is one file (a folder when it is too big);
the developer copy is a folder whose small index.html holds the whole agreement as text, and the same as one file for a tool that publishes only one.
Screenshots land in <folder>/_work/shots. Chrome is driven over a pipe, so nothing has to be installed.
"""
import base64
import ctypes
import datetime
import fcntl
import glob
import hashlib
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import build

PROFILES = os.path.join(tempfile.gettempdir(), 'mock-chrome-')   # then the number of the recorder that owns it
LONGEST = 570   # seconds for a whole run: stop by ourselves, with everything closed, before Bash kills it after 600
CHROMES = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser')


# Odoo.sh allows few threads: Chrome then runs out of them ("pthread_create: Resource temporarily unavailable") and its page never answers.
# LEAN starts the fewest, PLAIN is what a second try uses. The pictures are the same.
PLAIN = ['--disable-software-rasterizer', '--disable-3d-apis', '--disable-background-networking', '--disable-component-update', '--disable-extensions', '--disable-sync']
LEAN = PLAIN + ['--no-zygote', '--in-process-gpu', '--disable-site-isolation-trials', '--renderer-process-limit=1']


class Stuck(RuntimeError):
    """Chrome gives no answer or is gone: worth another try with a new one, unlike an error in the page."""


def ours():
    """{profile: [process, ...]} of every Chrome that a recorder started. It has to be a Chrome program, of this user, on a profile folder that only we make:
    the consultant's own Chrome, or a command that merely mentions such a folder, is never in it."""
    found = {}
    for path in glob.glob('/proc/[0-9]*'):
        try:
            if os.stat(path).st_uid != os.getuid() or 'chrom' not in os.path.basename(os.readlink(path + '/exe')).lower():
                continue
            with open(path + '/cmdline', 'rb') as handle:
                profile = re.search(rb'(?:^|[\0 ])--(?:user-data-dir|database)=(%s[\w-]+)' % re.escape(PROFILES.encode()), handle.read())
        except OSError:
            continue
        if profile:
            found.setdefault(profile.group(1).decode(), []).append(int(path.split('/')[2]))
    return found


def end(profile):
    for pid in ours().get(profile, []):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def sweep():
    """Remove what recorders that are gone left behind: their Chrome and its profile. One that still runs is left alone, and so is any other Chrome."""
    using, gone = ours(), 0
    for profile in {*glob.glob(PROFILES + '*'), *using}:
        owner = re.match(r'(\d+)-', profile[len(PROFILES):])
        if os.path.exists('/proc/%s' % owner.group(1)) if owner else profile in using or time.time() - os.path.getmtime(profile) < 3600:   # no number: an older version
            continue
        end(profile)
        shutil.rmtree(profile, ignore_errors=True)
        gone += 1
    return gone


def with_us():
    """Chrome ends when the recorder does, even when that is killed."""
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)   # PR_SET_PDEATHSIG


class Chrome:
    patience = 180   # seconds for one answer

    def __init__(self, flags=LEAN):
        """In its own sandbox where the machine allows that; Odoo.sh never does. A start that fails or gets stuck is tried again. On a busy
        server Chrome can need a minute to start, so each try waits longer."""
        self.flags = flags
        no_box = ['--no-sandbox']
        tries = [(no_box + self.flags, 60), (no_box + (PLAIN if self.flags is LEAN else LEAN), 90), (no_box + LEAN, 150)]
        if not os.path.isdir('/home/odoo/src/user'):
            tries.insert(0, (PLAIN, 30))   # LEAN has no sandbox
        for number, (extra, patience) in enumerate(tries, 1):
            begin = time.time()
            try:
                return self.start(extra, patience)
            except (RuntimeError, OSError) as error:
                said = self.said()
                self.close()
                print('Chrome did not start (%s) after %.0f s: %s. %s' % (
                    'in its sandbox' if '--no-sandbox' not in extra else 'try %s of %s' % (number, len(tries)), time.time() - begin, build.one_line(error), said), flush=True)
                time.sleep(2 * number)
            except BaseException:   # stopped while Chrome was starting
                self.close()
                raise
        sys.exit('CHROME DOES NOT START on this machine now. The finished steps are kept: wait a few minutes and run this again. Do not look for the cause '
                 'yourself. If it fails again, show the consultant the lines above.')

    def said(self):
        """The end of what Chrome itself wrote, and how it ended."""
        try:
            with open(os.path.join(self.profile, 'said.txt'), errors='replace') as handle:
                lines = [line for line in handle.read().splitlines() if line.strip()]
        except OSError:
            lines = []
        if not self.process:
            return 'It never ran'
        code = self.process.poll()
        return '%s. Chrome wrote: %s' % ('still running' if code is None else 'ended with code %s' % code, build.one_line(' / '.join(lines[-4:])) or 'nothing')

    def start(self, extra, patience):
        self.process = self.profile = None
        self.pipes = []
        binary = next((p for p in map(shutil.which, CHROMES) if p), None)
        if not binary:
            sys.exit('Chrome is not installed here: the copies to share cannot be recorded.')
        self.profile = tempfile.mkdtemp(prefix='%s%s-' % (os.path.basename(PROFILES), os.getpid()))
        to_read, self.to = os.pipe()
        self.back, to_write = os.pipe()
        self.pipes = [self.to, self.back]

        def wire():
            with_us()
            a, b = os.dup(to_read), os.dup(to_write)
            os.dup2(a, 3)
            os.dup2(b, 4)
        self.buffer, self.count, self.session = b'', 0, None
        says = open(os.path.join(self.profile, 'said.txt'), 'w')
        self.process = subprocess.Popen(
            [binary, '--headless=new', '--remote-debugging-pipe', '--no-first-run', '--disable-gpu', '--hide-scrollbars', '--host-resolver-rules=MAP * ~NOTFOUND',
             '--disable-dev-shm-usage', '--window-size=1440,900', '--user-data-dir=' + self.profile, *extra, 'about:blank'],
            preexec_fn=wire, start_new_session=True, close_fds=False, stdout=subprocess.DEVNULL, stderr=says)
        says.close()
        os.close(to_read)
        os.close(to_write)
        os.set_blocking(self.back, False)
        os.set_blocking(self.to, False)
        target = self.send('Target.createTarget', wait=patience, url='about:blank')['targetId']
        self.session = self.send('Target.attachToTarget', wait=patience, targetId=target, flatten=True)['sessionId']
        self.send('Page.enable', wait=patience)
        self.send('Runtime.evaluate', wait=patience, expression='1')   # the page itself answers, not only the browser
        self.send('Network.enable')
        self.send('Network.emulateNetworkConditions', offline=True, latency=0, downloadThroughput=0, uploadThroughput=0)
        self.send('Emulation.setTimezoneOverride', timezoneId='UTC')   # times as mock.json has them, on every machine
        self.send('Emulation.setDeviceMetricsOverride', width=1440, height=900, deviceScaleFactor=1, mobile=False)

    def send(self, method, wait=None, **params):
        self.count += 1
        message = {'id': self.count, 'method': method, 'params': params, **({'sessionId': self.session} if self.session else {})}
        payload = json.dumps(message).encode() + b'\0'
        wait = wait or self.patience
        end = time.time() + wait
        while payload:
            try:
                payload = payload[os.write(self.to, payload):]
            except BlockingIOError:   # it does not read: stuck, or busy with what it got
                if time.time() > end or self.process.poll() is not None:
                    raise Stuck('Chrome does not take %s' % method)
                select.select([], [self.to], [], 0.5)
            except BrokenPipeError:
                raise Stuck('Chrome stopped')
        while time.time() < end:
            while b'\0' in self.buffer:
                raw, self.buffer = self.buffer.split(b'\0', 1)
                answer = json.loads(raw)
                if answer.get('id') == self.count:
                    if 'error' in answer:
                        raise RuntimeError('%s: %s' % (method, answer['error']['message']))
                    return answer['result']
            try:
                chunk = os.read(self.back, 1 << 20)
                if not chunk:
                    raise Stuck('Chrome stopped')
                self.buffer += chunk
            except BlockingIOError:
                if self.process.poll() is not None:   # a helper process can keep the pipe open after Chrome itself is gone
                    raise Stuck('Chrome stopped')
                time.sleep(0.01)
        raise Stuck('%s took more than %s s' % (method, wait))

    def run(self, code):
        result = self.send('Runtime.evaluate', expression='(async () => { %s })()' % code, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in result:
            details = result['exceptionDetails']
            raise RuntimeError(details.get('exception', {}).get('description') or details['text'])
        return result['result'].get('value')

    def open(self, path):
        self.send('Page.navigate', url='file://' + os.path.abspath(path).replace('%', '%25').replace(' ', '%20').replace('#', '%23'))
        end = time.time() + self.patience
        while time.time() < end:
            if self.run('return document.readyState === "complete" && !!window.MOCK_SHELL'):
                return
            time.sleep(0.1)
        raise Stuck('the page did not load in %s s' % self.patience)

    def used(self):
        """CPU seconds of Chrome and its helpers so far: little means that the server gave it none, or that it waits for something."""
        total = 0
        for path in glob.glob('/proc/[0-9]*/stat'):
            try:
                with open(path) as handle:
                    fields = handle.read().rsplit(')', 1)[1].split()
            except (OSError, IndexError):
                continue
            total += int(fields[11]) + int(fields[12]) if fields[2] == str(self.process.pid) else 0
        return total / os.sysconf('SC_CLK_TCK')

    def shot(self, path):
        image = self.send('Page.captureScreenshot', format='jpeg', quality=70)['data']
        with open(path, 'wb') as handle:
            handle.write(base64.b64decode(image))

    def close(self):
        if self.process:   # at once: nothing of it is kept
            if self.process.returncode is None:   # not read out yet, so this number is still our Chrome: it and its helpers share the group
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait()
            end(self.profile)   # helpers of a Chrome that ended before
        for pipe in self.pipes:
            os.close(pipe)
        self.pipes = []
        for _ in range(20):   # its helper processes write for a moment longer
            shutil.rmtree(self.profile or '', ignore_errors=True)
            if not os.path.exists(self.profile or ''):
                break
            time.sleep(0.1)


def sheets(shots, names):
    """The new screenshots four to an image, so that they are read in a few looks. Without Pillow: the screenshots themselves."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return names
    made = []
    for at in range(0, len(names), 4):
        some = names[at:at + 4]
        sheet = Image.new('RGB', (2000, 1300 if len(some) > 2 else 650), '#333')
        for place, name in enumerate(some):
            x, y = place % 2 * 1000, place // 2 * 650
            with Image.open(os.path.join(shots, name)) as shot:
                sheet.paste(shot.resize((996, 622), Image.LANCZOS), (x + 2, y + 26))
            ImageDraw.Draw(sheet).text((x + 8, y + 7), name, fill='white')
        made.append('sheet-%d.jpg' % (at // 4 + 1))
        sheet.save(os.path.join(shots, made[-1]), quality=85)
    return made


PIECES = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|url\([^)"\']*\)|/\*.*?\*/|[{};]', re.S)


def rules(css):
    """The top-level rules of a stylesheet: (what comes before the braces, what is inside or None)."""
    depth = start = inside = 0
    for piece in PIECES.finditer(css):
        mark = piece.group()
        if mark == '{':
            if not depth:
                before, inside = css[start:piece.start()].strip(), piece.end()
            depth += 1
        elif mark == '}' and depth:
            depth -= 1
            if not depth:
                yield before, css[inside:piece.start()]
                start = piece.end()
        elif mark == ';' and not depth:
            yield css[start:piece.end()].strip(), None
            start = piece.end()


def selectors(before):
    return [s.strip() for s in re.split(r',(?![^(\[]*[)\]])', before) if s.strip()]


def every_selector(css):
    for before, inside in rules(css):
        if inside is not None and before.startswith(('@media', '@supports', '@layer', '@container')):
            yield from every_selector(inside)
        elif inside is not None and not before.startswith('@'):
            yield from selectors(before)


def only_used(css, unused):
    out = []
    for before, inside in rules(css):
        if inside is None:
            out.append(before)
        elif before.startswith(('@media', '@supports', '@layer', '@container')):
            inner = only_used(inside, unused)
            out += ['%s{%s}' % (before, inner)] if inner else []
        elif before.startswith('@'):
            out.append('%s{%s}' % (before, inside))
        else:
            keep = [s for s in selectors(before) if s not in unused]
            out += ['%s{%s}' % (','.join(keep), inside)] if keep else []
    return '\n'.join(out)


# States such as :hover are left out of the test, and what Chrome cannot test is kept
UNUSED = '''const docs = FRAMES.flat().map((f) => { const d = new DOMParser().parseFromString(f.html, "text/html"); d.documentElement.className = f.root + " mock-pink"; d.body.className = f.body; return d; });
    return SELECTORS.filter((s) => { let t = s, old; do { old = t; t = t.replace(/::?[\\w-]+(\\([^()]*\\))?/g, "\\u0001"); } while (t !== old);
        t = t.replace(/(^|[\\s>+~,])\\u0001+/g, "$1*").replace(/\\u0001/g, ""); try { return !docs.some((d) => d.querySelector(t)); } catch { return false; } });'''


def styles_used(chrome, css, frames):
    css = PIECES.sub(lambda m: '' if m.group().startswith('/*') else m.group(), css)
    unused = chrome.run(UNUSED.replace('FRAMES', build.as_js(frames), 1).replace('SELECTORS', build.as_js(sorted(set(every_selector(css)))), 1))
    return only_used(css, set(unused))


# What the first page says, not what the screens show: a change here plays no step again
NOT_ON_SCREENS = {'title', 'summary', 'solution', 'type', 'kind', 'approved', 'revision', 'revisions', 'criteria', 'not_applicable', 'out_of_scope', 'decisions',
                  'technical', 'links', 'steps', 'design_review'}
# Let animations end instead of guessing how long they take; one that never ends, such as a spinner, is not waited for
SETTLE = '''await new Promise(r => setTimeout(r, 50));
    await Promise.race([new Promise(r => setTimeout(r, 2000)), Promise.allSettled(document.getAnimations().filter(a => a.effect?.getComputedTiming().endTime !== Infinity).map(a => a.finished))]);
    await new Promise(r => setTimeout(r, 50));'''


# Odoo lays out its top bar with flex or grid in every version; without its styles that is a plain block
BARE = '[...document.querySelectorAll(".o_main_navbar")].some((el) => getComputedStyle(el).display === "block")'


def fingerprint(*parts):
    return hashlib.sha256('\0'.join(p if isinstance(p, str) else json.dumps(p, sort_keys=True) for p in parts).encode()).hexdigest()


def without_guide(step):
    """The step without the words of the panel beside the screen: changing those plays nothing again."""
    return {**{k: v for k, v in step.items() if k not in build.GUIDE}, 'do': [{k: v for k, v in act.items() if k != 'say'} for act in step.get('do', [])]}


def surroundings(mock, data, work):
    """Everything besides the step itself that its screens depend on. Odoo gives the proposed actions, views and menus a new number in every export: left out."""
    ours = {(f['model'], f['name']) for f in mock.get('fields', [])}
    data = {**{k: v for k, v in data.items() if k not in ('views', 'custom', 'made_from')},   # views and labels: per step, in `same_screens`
            'fields': {m: {n: {k: v for k, v in f.items() if k not in WORDS} if (m, n) in ours else f for n, f in fields.items()} for m, fields in data['fields'].items()},
            'actions': {k: {**{n: v for n, v in a.items() if n not in ('id', 'app_id')}, 'views': [v[1] for v in a['views']]} for k, a in data['actions'].items()},
            'menus': [{n: v for n, v in m.items() if n in ('name', 'xmlid')} for m in data['menus'].values()]}
    scripts = [build.read(build.HERE, n) for n in ('expression.js', 'client.js', 'client_service.js', 'shell.js', 'shell.css', 'build.py', 'record.py')]
    return fingerprint({k: v for k, v in mock.items() if k not in NOT_ON_SCREENS and k not in ('views', 'fields')}, build.without_words(mock.get('fields')), data, build.read(work, 'app.js'), build.read(work, 'app.css'),
                       datetime.date.today().isoformat(), *scripts)   # the date: Odoo colours what is late


WORDS = ('string', 'help', 'selection')
HIDDEN = re.compile(r'(?:<field name="\w+" (?:column_)?invisible="True"(?: readonly="True")?/>\s*){2,}')   # added by Odoo itself, each time in another order


def labels(mock):
    return {'%s.%s' % (f['model'], f['name']): [f['label'], f.get('help'), f.get('selection')] for f in mock.get('fields', [])}


def views_of(data, opened):
    """The views that a step can show: those of every action on a model it opened, or on a table inside such a model."""
    models = {data['actions'][key]['res_model'] for key in opened if key in data['actions']}
    models |= {f['relation'] for m in models for f in data['fields'].get(m, {}).values() if str(f.get('type')).endswith('2many') and f.get('relation')}
    return {k: fingerprint({n: v if n != 'arch' else HIDDEN.sub(lambda run: ''.join(sorted(re.findall('<[^>]*>', run.group()))), v) for n, v in view.items() if n != 'id'}) for k, view in data['views'].items() if data['actions'][k.rsplit('/', 1)[0]]['res_model'] in models}


def same_screens(kept, mock, data):
    """Does this recorded step look the same with the views and labels of now? A changed label counts where its field, or the old words, are on a screen."""
    if not kept or kept['views'] != views_of(data, kept['opened']):
        return False
    now, screens = labels(mock), ' '.join(f['html'] for f in kept['frames'])
    for key, old in kept['labels'].items():
        words = [old[0], *(option[1] for option in old[2] or [])]
        if now.get(key) != old and (re.search(r'"%s(?:_\d+)?"' % re.escape(key.rsplit('.', 1)[1]), screens) or any(build.markup.escape(w, quote=False) in screens for w in words)):
            return False
    return True


def play(chrome, live, steps, todo, shots, keep, problems):
    """Play the steps in `todo` in the page and hand each to `keep`. Adds to `problems`."""
    chrome.open(live)
    end = time.time() + chrome.patience
    while not chrome.run('return Promise.race([MOCK_CLIENT.ready.then(() => true), new Promise(r => setTimeout(r, 1000, false))])'):
        log = chrome.run('return MOCK_CLIENT.log')
        if any(line.startswith('ERROR') for line in log):
            sys.exit('Odoo did not start in the page:\n- ' + '\n- '.join(map(build.one_line, log)))
        if time.time() > end:
            raise Stuck('Odoo did not start in the page in %s s' % chrome.patience)
    at_start = chrome.run('return MOCK_CLIENT.log.splice(0)')
    problems += at_start
    chrome.patience = min(chrome.patience, 40) if chrome.flags is LEAN else chrome.patience   # it is loaded: a step takes seconds, so one that hangs goes to a new Chrome soon
    for count, index in enumerate(todo, 1):
        start, step = time.time(), steps[index]
        chrome.run('await MOCK_SHELL.go(%d); %s' % (index, SETTLE))
        missing, taken = set(chrome.run('return MOCK_SHELL.missing()')), []
        for sub in range(len(step.get('do', [])) + 1):
            if sub:
                chrome.run('await MOCK_SHELL.next(); ' + SETTLE)
                missing &= set(chrome.run('return MOCK_SHELL.missing()'))
            taken.append(chrome.run('return MOCK_SHELL.capture()'))
            chrome.shot(os.path.join(shots, '%02d-%d.jpg' % (index + 1, sub)))
        found = ['step %s: nothing on the screen for the note at %s' % (index + 1, m) for m in sorted(missing)] + chrome.run('return MOCK_CLIENT.log.splice(0)')
        problems += found
        keep(index, taken, not found and not at_start, chrome.run('return MOCK_CLIENT.opened()'))
        print('step %s recorded in %.0f s (%s of %s)' % (index + 1, time.time() - start, count, len(todo)), flush=True)


def unshared(folder):
    """No copy to share is left from before, or from a run that did not get to its end: only the draft."""
    for old in build.outputs(folder):
        shutil.rmtree(old) if os.path.isdir(old) else os.remove(old)
    build.write_draft(folder)


def clean(folder):
    """The mock is finished: keep what is handed over, remove what only the making needed."""
    build.in_mocks(folder)
    work = os.path.join(folder, '_work')
    if not os.path.isfile(os.path.join(folder, 'mock.json')) or os.path.islink(work):
        sys.exit('No mock in %s: nothing removed' % folder)
    if os.path.isdir(work):
        with open(os.path.join(work, 'record.lock'), 'w') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                sys.exit('STILL RECORDING this mock: nothing removed, wait for that run')
            shutil.rmtree(work)
    if os.path.isfile(build.to_record(folder)):   # it cannot be recorded any more without a new export
        os.remove(build.to_record(folder))
    for old in build.outputs(folder):   # Odoo's code, from an older version of this skill
        if old.endswith(' - live.html'):
            os.remove(old)
    print('CLEAN: _work is gone, %s leftover(s) of Chrome removed. Kept: %s' % (
        sweep(), ', '.join(['mock.json', 'criteria.md'] + [os.path.basename(p) for p in build.outputs(folder)])))


def main(folder, everything=False):
    build.in_mocks(folder)
    work = os.path.join(folder, '_work')
    if not all(os.path.isfile(p) for p in (build.names(folder)[0], os.path.join(work, 'data.json'))):
        sys.exit('Nothing to record: run export.py and build.py first')
    lock = open(os.path.join(work, 'record.lock'), 'w')   # held until this run ends, however it ends
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit('ALREADY RECORDING this mock: wait for that run, a second one only makes both slower')
    sweep()
    unshared(folder)
    mock = json.loads(build.read(folder, 'mock.json'))
    live, customer, developer = build.names(folder)
    if 'window.MOCK=%s;' % build.as_js(mock) not in build.read(live):
        sys.exit('mock.json was changed after the build: run build.py first, and export.py before it when models, fields, views, menus, actions or modules changed')
    shots, memory = os.path.join(work, 'shots'), os.path.join(work, 'recorded.json')
    os.makedirs(shots, exist_ok=True)
    private, data = json.loads(build.read(work, 'private.json')), json.loads(build.read(work, 'data.json'))
    steps, around = mock['steps'], surroundings(mock, data, work)
    keys = [fingerprint(around, str(i), without_guide(step)) for i, step in enumerate(steps)]
    pictures = [['%02d-%d.jpg' % (i + 1, sub) for sub in range(len(step.get('do', [])) + 1)] for i, step in enumerate(steps)]
    try:
        kept = {} if everything else json.loads(build.read(memory))
    except (OSError, ValueError):
        kept = {}
    known = kept.get('steps', {})
    frames = [known[key]['frames'] if same_screens(known.get(key), mock, data) and all(os.path.exists(os.path.join(shots, p)) for p in names) else None for key, names in zip(keys, pictures)]
    todo = [i for i, taken in enumerate(frames) if not taken]
    for old in glob.glob(os.path.join(shots, '*.jpg')):
        if os.path.basename(old) not in {p for i, names in enumerate(pictures) if i not in todo for p in names}:
            os.remove(old)
    kept = {'steps': {k: {**known[k], 'labels': labels(mock)} for k, f in zip(keys, frames) if f}, 'css': kept.get('css'),
            'unseen': [p for p in kept.get('unseen', []) if os.path.exists(os.path.join(shots, p))]}

    def save():
        build.write(memory + '.new', json.dumps(kept))
        os.replace(memory + '.new', memory)   # never half a file when this run is stopped

    def keep(index, taken, clean, opened):
        frames[index] = taken
        kept['unseen'] = sorted({*kept['unseen'], *pictures[index]})
        if clean:   # a step with a problem is played again next time
            kept['steps'][keys[index]] = {'frames': taken, 'opened': opened, 'labels': labels(mock), 'views': views_of(data, opened)}
        save()

    save()
    print('%s of %s steps to play%s' % (len(todo), len(steps), ', the others did not change' if len(todo) < len(steps) else ''), flush=True)
    problems = []

    def work_with(chrome):
        left = [i for i in todo if not frames[i]]
        if left:
            patience = chrome.patience
            play(chrome, live, steps, left, shots, keep, problems)
            chrome.patience = patience
        page, full = build.page_data(mock, False), build.page_data(mock, True)
        same = fingerprint(around, frames)
        if (kept['css'] or [None])[0] != same:
            kept['css'] = [same, styles_used(chrome, build.read(work, 'app.css'), frames)]
            save()
        css = kept['css'][1]
        found = build.leaks([page, full, frames, css], private) + build.leaks(build.visible(frames), private, written=True)
        if found:
            sys.exit('STOPPED: real names from this database are on the screens: ' + ', '.join(sorted(set(found))[:10]))
        single = customer + '.html'
        build.write(single, build.html(mock['title'], css, [
            build.script('window.MOCK_PAGE=%s;window.MOCK_FRAMES=%s;' % (build.as_js(page), build.as_js(frames))),
            build.script(build.read(build.HERE, 'shell.js')), build.script(build.read(build.HERE, 'review.js')),
            build.script(build.read(build.HERE, 'sticky.js'))], build.RECORDED_CSP, recorded=True))
        if os.path.getsize(single) > build.TOO_BIG:
            os.remove(single)
            build.write_folder(customer, mock, page, frames, css, False)
            shutil.make_archive(customer, 'zip', os.path.dirname(customer), os.path.basename(customer))
            single = os.path.join(customer, 'index.html')
        first = build.write_folder(developer, mock, full, frames, css, True)
        shutil.make_archive(developer, 'zip', os.path.dirname(developer), os.path.basename(developer))
        build.write_page(build.one_page(folder), mock, full, frames, css)
        wrapped = os.path.join(work, 'as-published.html')   # claude.ai puts the page inside a page of its own
        build.write(wrapped, '<!doctype html><html><head><meta charset=utf8><style>body{margin:0}</style></head><body>\n%s\n</body></html>' % build.read(build.one_page(folder)))
        for name, path in (('customer', single), ('developer', os.path.join(developer, 'index.html')), ('developer-page', wrapped)):   # play each to its end
            chrome.open(path)
            for index, step in enumerate(mock['steps']):
                for sub in range(len(step.get('do', [])) + 1):
                    chrome.run('await MOCK_SHELL.%s' % ('next()' if sub else 'go(%d)' % index))
            chrome.run('await new Promise(r => setTimeout(r, 200))')
            chrome.shot(os.path.join(shots, '99-%s-last.jpg' % name))
            state = chrome.run('return {...MOCK_SHELL.state(), empty: document.body.innerText.trim().length < 50, bare: %s}' % BARE)
            if state['at'] != len(mock['steps']) - 1 or state['sub'] != state['acts'] or state['empty']:
                problems.append('the %s copy stops at step %s' % (name, state['at'] + 1))
            if state['bare']:
                problems.append('the %s copy lost the Odoo styles: its screens are unreadable, do not share or publish it' % name)
            chrome.run('await MOCK_SHELL.go(-1)')
            chrome.shot(os.path.join(shots, '98-%s-first.jpg' % name))
        return single, first

    try:
        for patience, flags in ((90, LEAN), (240, PLAIN)):
            chrome, begin = Chrome(flags), time.time()
            chrome.patience = patience
            try:
                single, first = work_with(chrome)
                break
            except Stuck as error:
                print('Chrome got stuck: %s. It used %.1f s of CPU in %.0f s. %s' % (build.one_line(error), chrome.used(), time.time() - begin, chrome.said()), flush=True)
            finally:
                chrome.close()
        else:
            sys.exit('CHROME GETS STUCK on this machine now. The finished steps are kept: wait a few minutes and run this again. Do not look for the cause '
                     'yourself. If it fails again, show the consultant the lines above.')
    except BaseException:
        unshared(folder)
        raise
    if os.path.exists(build.to_record(folder)):   # both copies are there
        os.remove(build.to_record(folder))
    problems = list(dict.fromkeys(problems))
    if kept['unseen']:   # also those of a run that was stopped
        print('LOOK AT the new screens: %s' % ' '.join(sheets(shots, kept['unseen'])))
        kept['unseen'] = []
        save()
    print('customer:  %s\ndeveloper: %s (first page %d KB) and %s.zip\nto publish when only one file can be: %s\n%s screens, screenshots in %s' % (
        single, os.path.join(developer, 'index.html'), first / 1000, developer, build.one_page(folder), sum(map(len, frames)), shots))
    on_screen = {n for taken in frames for f in taken for n in re.findall(r'\b(?:data-)?name="(\w+)"', f['html'])}
    text = build.plain(build.visible(frames))
    custom = [build.one_line('%s (%s)' % (label, name.split(':')[0])) for name, label in sorted(data.get('custom', {}).items())
              if name in on_screen or name.startswith('menu:') and label in text]
    if custom:
        print('CUSTOM PARTS of this database are on the screens, ask if the customer may see them: %s' % ', '.join(custom))
    print('PROBLEMS\n- ' + '\n- '.join(map(build.one_line, problems)) if problems else 'OK: no problems')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a not in ('--all', '--clean')]
    if len(args) != 1:
        sys.exit(__doc__)
    if '--clean' in sys.argv:
        clean(args[0])
        sys.exit()
    stops = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGALRM)

    def stop(number, _frame):   # closes Chrome and removes its profile on the way out
        for other in stops:
            signal.signal(other, signal.SIG_IGN)
        sys.exit('STOPPED%s: run it again, it goes on where it was' % (' after %s s' % LONGEST if number == signal.SIGALRM else ''))
    for each in stops:
        signal.signal(each, stop)
    signal.alarm(LONGEST)
    main(args[0], '--all' in sys.argv)
