"""One phone call at a time, placed by baresip (an open-source calling engine) under our control."""
import array, contextlib, json, math, os, queue, re, shutil, socket, subprocess, tempfile, threading, time, wave
from pathlib import Path

RATE = 8000


class CallError(Exception):
    """The call could not be placed (network, login, missing program)."""


class NoRoute(CallError):
    """It failed before ringing, usually because the network-discovery (STUN) server didn't reply."""


class NoAnswer(Exception):
    """It rang and nobody picked up, or the call was declined."""


class HungUp(Exception):
    """You hung up."""


def modules_dir(binary):
    exe = shutil.which(binary)
    if not exe:
        raise CallError("baresip is not installed (run: brew install baresip)")
    for base in (Path(exe).resolve().parent.parent, Path(exe).parent.parent):
        d = base / "lib" / "baresip" / "modules"
        if d.is_dir():
            return exe, d
    raise CallError("baresip is installed but its modules folder was not found")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _quote_ok(value, what):
    if not value or any(c in value for c in '"<>;\r\n \\'):
        raise CallError("%s contains a character that can't be used here: \" < > ; \\ or a space" % what)
    return value


class Phone:
    def __init__(self, cfg, password, log=lambda m: None):
        self.cfg, self.password, self.log = cfg, password, log
        self.proc = self.sock = None
        self.events = queue.Queue()
        self.digits = queue.Queue()
        self.closed = threading.Event()
        self.up = threading.Event()
        self.close_reason = ""
        self.rang = False
        self.dir = None
        self.in_wav = None
        self.reginfo = ""

    # ---- lifecycle ----
    def __enter__(self):
        try:
            self._start()
            return self
        except BaseException:
            self.stop()
            raise

    def __exit__(self, *exc):
        self.stop()

    def _start(self):
        cfg = self.cfg
        exe, mods = modules_dir(cfg["baresip"])
        # /tmp keeps the path short: baresip limits audio file names to about 120 characters.
        self.dir = Path(tempfile.mkdtemp(prefix="ringme-", dir="/tmp"))
        self.in_wav = self.dir / "in.wav"
        self.silence = self.dir / "silence.wav"
        write_wav(self.silence, bytes(2 * RATE * 300))
        port = _free_port()
        lines = [
            "sip_transports udp,tcp,tls",
            "sip_verify_server " + ("yes" if cfg.get("verify_server", True) else "no"),
            "call_local_timeout %d" % (cfg["ring_seconds"] + 15), "call_max_calls 1",
            "audio_player aufile," + str(self.in_wav),
            "audio_source aufile," + str(self.silence),
            "audio_alert aufile," + str(self.dir / "alert.wav"),
            "ausrc_srate %d" % RATE, "auplay_srate %d" % RATE,
            "ausrc_channels 1", "auplay_channels 1", "ringback_disabled yes",
            "rtp_timeout 30", "ctrl_tcp_listen 127.0.0.1:%d" % port,
            "module_path " + str(mods),
        ]
        ca = cfg.get("ca_file") or next((p for p in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt")
                                         if os.path.exists(p)), None)
        if ca:
            lines.append("sip_cafile " + ca)
        lines += ["module %s.so" % m for m in ("g711", "auresamp", "aufile", "stun", "turn", "ice", "srtp")
                  if (mods / (m + ".so")).exists()]
        lines += ["module_app %s.so" % m for m in ("account", "menu", "ctrl_tcp")]
        _private(self.dir / "config", "\n".join(lines) + "\n")
        _private(self.dir / "contacts", "")
        user = _quote_ok(cfg["claude_user"], "Claude's Linphone username")
        acc = '<sip:%s@%s>;auth_user=%s;auth_pass="%s";outbound="%s";regint=300;answermode=manual;audio_codecs=pcmu,pcma' % (
            user, cfg["domain"], user, _quote_ok(self.password, "Claude's Linphone password"), cfg["server"])
        if cfg["stun_server"]:
            acc += ';medianat=ice;stunserver="%s"' % cfg["stun_server"]
        if cfg["media_encryption"]:
            acc += ";mediaenc=" + cfg["media_encryption"]
        _private(self.dir / "accounts", acc + "\n")
        self.out = open(str(self.dir / "baresip.log"), "wb")
        self.proc = subprocess.Popen([exe, "-f", str(self.dir)], cwd=str(self.dir), stdin=subprocess.DEVNULL,
                                     stdout=self.out, stderr=self.out)
        end = time.time() + 10
        while self.sock is None:
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), 1)
                self.sock.settimeout(None)
            except OSError:
                if self.proc.poll() is not None or time.time() > end:
                    raise CallError("the calling engine did not start: " + self.tail())
                time.sleep(0.05)
        (self.dir / "accounts").unlink()  # it holds the password and has been read by now
        threading.Thread(target=self._reader, daemon=True).start()

    def tail(self):
        try:
            text = (self.dir / "baresip.log").read_text(errors="replace")
        except (OSError, AttributeError):
            return ""
        return " | ".join(l.strip() for l in text.splitlines()[-4:] if l.strip()).replace(self.password, "***")

    def stop(self):
        try:
            if self.sock:
                if self.up.is_set() and not self.closed.is_set():
                    self._cmd("hangup")
                    self.closed.wait(2)
                self._cmd("quit")
        except OSError:
            pass
        if self.proc:
            try:
                self.proc.wait(4)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if self.sock:
            self.sock.close()
        if self.dir:
            self.out.close() if getattr(self, "out", None) else None
            keep = os.environ.get("RINGME_KEEP")
            if keep:
                shutil.copytree(str(self.dir), os.path.join(keep, self.dir.name), dirs_exist_ok=True)
            shutil.rmtree(str(self.dir), ignore_errors=True)
            self.dir = None

    # ---- control channel (JSON inside netstrings) ----
    def _cmd(self, command, params=""):
        body = json.dumps({"command": command, "params": params, "token": command}).encode()
        self.sock.sendall(str(len(body)).encode() + b":" + body + b",")

    def _reader(self):
        buf = b""
        try:
            while True:
                data = self.sock.recv(65536)
                if not data:
                    break
                buf += data
                while b":" in buf:
                    head, rest = buf.split(b":", 1)
                    n = int(head)
                    if len(rest) < n + 1:
                        break
                    self._event(json.loads(rest[:n].decode("utf-8", "replace")))
                    buf = rest[n + 1:]
        except (OSError, ValueError):
            pass
        self.closed.set()
        self.events.put({"type": "ENGINE_GONE"})

    def _event(self, e):
        if e.get("response"):
            if e.get("token") == "reginfo":
                self.reginfo = str(e.get("data", ""))
            return
        t = e.get("type", "")
        if t == "CALL_DTMF_START":
            self.digits.put(e.get("param", ""))
            return
        if t == "CALL_INCOMING":     # this line only calls out
            self._cmd("hangup")
            return
        if t in ("CALL_RINGING", "CALL_PROGRESS"):
            self.rang = True
        if t == "CALL_ESTABLISHED":
            self.up.set()
        if t == "CALL_CLOSED":
            self.close_reason = e.get("param", "")
            self.closed.set()
        if t:
            self.log("engine: %s %s" % (t, e.get("param", "") if "SDP" not in t else ""))
            self.events.put(e)

    def _wait(self, wanted, timeout, cancelled=lambda: False):
        end = time.time() + timeout
        while time.time() < end:
            if cancelled():
                return None
            try:
                e = self.events.get(timeout=0.25)
            except queue.Empty:
                continue
            if e["type"] in wanted:
                return e
        return None

    # ---- the call ----
    def sign_in(self, timeout=20):
        """Wait until the account is signed in. It may already be: that can happen before we were listening for events."""
        end, why = time.time() + timeout, "no reply from " + self.cfg["domain"]
        while time.time() < end:
            self._cmd("reginfo")
            e = self._wait({"REGISTER_OK", "REGISTER_FAIL", "ENGINE_GONE"}, 0.5)
            if e and e["type"] == "REGISTER_OK" or re.search(r"\bOK\b", _plain(self.reginfo)):
                return
            if e and e["type"] == "ENGINE_GONE":
                why = self.tail()
                break
            seen = re.search(r"\b(4\d\d) \w.*", _plain(self.reginfo + "\n" + self.tail()).replace(" | ", "\n"))
            if e or seen:
                why = (e or {}).get("param") or (seen.group(0) if seen else why)
                if why.startswith(("401", "403", "404", "407")):
                    why += " (check the username and password with: ringme setup)"
                    break
        raise CallError("could not sign in to Claude's Linphone account: " + why)

    def dial(self, cancelled=lambda: False):
        self.sign_in()
        self._cmd("dial", "sip:%s@%s" % (_quote_ok(self.cfg["my_user"], "your Linphone username"), self.cfg["domain"]))
        e = self._wait({"CALL_ESTABLISHED", "CALL_CLOSED", "ENGINE_GONE"}, self.cfg["ring_seconds"], cancelled)
        code = re.match(r"([45]\d\d)\b", self.close_reason)
        if e and e["type"] == "CALL_CLOSED" and code and code.group(1) not in ("408", "480", "486", "487"):
            raise CallError("the server refused the call: " + self.close_reason +
                            (" (check your iPhone's Linphone username)" if code.group(1) == "404" else ""))
        if e and e["type"] == "CALL_ESTABLISHED":
            time.sleep(0.8)          # let the audio path settle, or the first word is lost
            return
        if e and e["type"] == "ENGINE_GONE":
            raise CallError("the calling engine stopped: " + self.tail())
        if not e:
            self._cmd("hangup")
        if e and "timed out" in self.close_reason and not self.rang:
            raise NoRoute("the network didn't respond (%s)" % self.close_reason)
        raise NoAnswer(self.close_reason or "no answer")

    def check(self):
        if self.closed.is_set():
            raise HungUp()

    def flush_digits(self):
        while not self.digits.empty():
            self.digits.get_nowait()

    def play(self, wav, interruptible=True):
        """Play a file. A key press cuts it short. Returns the key, or None."""
        self.check()
        with wave.open(str(wav)) as w:
            seconds = w.getnframes() / w.getframerate()
        self._cmd("ausrc", "aufile," + str(wav))
        end = time.time() + seconds + 0.25
        key = None
        while time.time() < end:
            self.check()
            try:
                key = self.digits.get(timeout=0.05)
                if interruptible:
                    break
                key = None
            except queue.Empty:
                pass
        # Keep sending silence so home routers and the phone don't drop the line.
        self._cmd("ausrc", "aufile," + str(self.silence))
        return key

    def listen(self, out_wav, wait=8.0, longest=40.0, pause=1.1):
        """Record until you stop talking. Returns ('key', digit), ('speech', path) or ('nothing', None)."""
        frame = RATE // 50 * 2       # 20 ms
        pos = _audio_size(self.in_wav)
        started = time.time()
        floor, loud, quiet, talking = 60.0, 0, 0, False
        chunks, before = [], []
        while True:
            self.check()
            try:
                return "key", self.digits.get(timeout=0.04)
            except queue.Empty:
                pass
            size = _audio_size(self.in_wav)
            with open(str(self.in_wav), "rb") as f:
                f.seek(44 + pos)
                data = f.read((size - pos) // frame * frame)
            pos += len(data)
            for i in range(0, len(data), frame):
                piece = data[i:i + frame]
                level = rms(piece)
                hot = level > max(220.0, floor * 3)
                if not talking:
                    if not hot:
                        floor = 0.95 * floor + 0.05 * level
                    loud = loud + 1 if hot else max(0, loud - 1)
                    before = (before + [piece])[-20:]    # 0.4 s from before you started
                    if loud >= 6:
                        talking, chunks, quiet = True, list(before), 0
                else:
                    chunks.append(piece)
                    quiet = 0 if hot else quiet + 1
                    if quiet >= pause * 50 or len(chunks) >= longest * 50:
                        write_wav(out_wav, b"".join(chunks))
                        return "speech", out_wav
            if not talking and time.time() - started > wait:
                return "nothing", None
            if time.time() - started > wait + longest + 5:
                return "nothing", None


def _plain(text):
    return re.sub(r"\x1b\[[0-9;]*m", " ", text)


@contextlib.contextmanager
def answered_call(cfg, password, log=lambda m: None, cancelled=lambda: False):
    """Ring, and hand over the phone once you pick up. Tries again without network discovery if that is what failed."""
    for attempt in ([cfg, dict(cfg, stun_server="")] if cfg["stun_server"] else [cfg]):
        with Phone(attempt, password, log) as phone:
            try:
                phone.dial(cancelled)
            except NoRoute as e:
                log("%s; trying without network discovery" % e)
                failure = e
                continue
            yield phone
            return
    raise failure


def _private(path, text):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)


def _audio_size(path):
    try:
        return max(0, (os.path.getsize(str(path)) - 44) // 2 * 2)
    except OSError:
        return 0


def rms(pcm):
    a = array.array("h", pcm)
    return math.sqrt(sum(x * x for x in a) / len(a)) if a else 0.0


def write_wav(path, pcm, rate=RATE):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
