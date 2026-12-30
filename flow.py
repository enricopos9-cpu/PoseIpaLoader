"""Interactive engine bridge. Only structured state is exposed to the UI."""
import os, re, subprocess, threading
import pywintypes, win32cred

def account():
    try:
        blob = win32cred.CredRead("apple_id.isidecli", win32cred.CRED_TYPE_GENERIC)["CredentialBlob"]
        return blob.decode("utf-16-le").rstrip("\0")
    except pywintypes.error as exc:
        if exc.winerror == 1168:
            return ""
        raise

STAGES = {
    "matching certificate":"Certificato trovato",
    "requesting new certificate":"Richiesta del certificato",
    "registered app ids":"Preparazione degli identificativi",
    "app ids configured":"Configurazione dei profili",
    "acquired provisioning profile":"Firma dell’app",
    "app signed!":"Firma completata",
    "transferring app":"Trasferimento sul dispositivo",
}

class Flow:
    account = staticmethod(account)
    def __init__(self):
        self.lock = threading.Lock()
        self.process = None
        self.reset("")

    def reset(self, label):
        self.state = dict(label=label, percent=None, prompt="", options=[])
        self.failure = ""
        self.cancelled = False

    def stage(self, label, percent=None):
        self.state = dict(label=label, percent=percent, prompt="", options=[])

    def line(self, raw):
        line = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
        low = line.lower()
        if "2fa code sent" in low or "2fa method failed" in low:
            self.stage("Inserisci il codice ricevuto da Apple")
            self.state["prompt"] = "code"
        elif "please select a team" in low:
            self.stage("Seleziona il team di sviluppo")
            self.state["prompt"] = "team"
        elif self.state["prompt"] == "team" and re.match(r"^\d+: ",line):
            self.state["options"].append(line[:150])
        elif "certificates to revoke" in low:
            self.failure = "Limite certificati raggiunto. Nessun certificato è stato revocato."
            if self.process:
                self.process.kill()
        elif m := re.search(r"installing:\s*(\d+)%",low):
            self.stage("Installazione sul dispositivo",min(100,int(m[1])))
        elif any(s in low for s in ("no apple id","session expired","session has expired","no valid session")):
            self.failure = "Sessione scaduta. Rinnova l’accesso nella sezione Account."
        elif any(s in low for s in ("devicelocked","device locked","pairingdialog","passwordprotected")):
            self.failure = "Sblocca e autorizza il dispositivo per continuare."
        elif "maximum number of installed apps" in low:
            self.failure = "Limite app raggiunto. Controlla gli slot in Le mie app."
        elif "valid provisioning profile" in low:
            self.failure = "Profilo non valido. Verifica la firma e il dispositivo."
        elif "no space left" in low or "insufficient storage" in low:
            self.failure = "Spazio insufficiente sul dispositivo."
        elif "incorrect" in low or "invalid password" in low:
            self.failure = "Apple non ha accettato i dati inseriti. Riprova."
        else:
            for marker,label in STAGES.items():
                if marker in low:
                    self.stage(label)
                    break

    def reply(self, answer):
        with self.lock:
            kind = self.state["prompt"]
            if not self.process or not kind:
                raise ValueError("Richiesta scaduta.")
            if answer == "cancel":
                self.cancelled = True
                self.process.kill()
                return
            if kind=="code" and not re.fullmatch(r"[0-9]{6}|r|d",answer):
                raise ValueError("Inserisci le sei cifre del codice.")
            if kind=="team" and not any(opt.startswith(answer+": ") for opt in self.state["options"]):
                raise ValueError("Seleziona un team.")
            self.stage("Verifica in corso…")
            self.process.stdin.write(answer+"\n")
            self.process.stdin.flush()

    def run(self, args, data=None):
        env = {k:v for k,v in os.environ.items() if k not in ("APPLE_ID","APPLE_PASSWORD")}
        if data is not None:
            email = data.pop("email","").strip()
            pwd = data.pop("password","")
            if not email or not pwd:
                raise ValueError("Inserisci ID Apple e password.")
            env.update(APPLE_ID=email,APPLE_PASSWORD=pwd)
        with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,encoding="utf-8",errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,env=env) as proc:
            env.clear()
            self.process = proc
            timer = threading.Timer(900,proc.kill)
            timer.start()
            try:
                for line in proc.stdout:
                    with self.lock:
                        self.line(line)
                if proc.wait():
                    if self.cancelled:
                        raise ValueError("Operazione annullata.")
                    raise ValueError(self.failure or "Operazione fallita. Controlla l’account, la connessione e le autorizzazioni.")
            finally:
                timer.cancel()
                self.process = None
                self.stage("")
